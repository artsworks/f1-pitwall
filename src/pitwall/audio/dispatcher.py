"""Dispatcher: priority queue with suppression layers, deadlines, preemption
and speak-time revalidation (docs/04). Sinks implement speak()/cancel()."""

from __future__ import annotations

import collections
import heapq
import itertools
import logging
import math
import random
import time
from collections.abc import Callable, Container
from dataclasses import dataclass, field
from typing import Any, Protocol

from pitwall.audio.decision_log import DecisionLog
from pitwall.clock import Clock
from pitwall.config.models import InputSettings, PolicySettings, RuleDefModel
from pitwall.input.press import Press
from pitwall.metrics import Metrics
from pitwall.rules.engine import Candidate, Rule
from pitwall.state.session import Snapshot, snapshot_scalars

log = logging.getLogger(__name__)

_LET_BY = "battle_let_by"

_VERBOSITY_PRIORITIES = {
    "silent": set(),
    "critical": {1},
    "normal": {1, 2, 3},
    "coach": {1, 2, 3},
}

# P2/P3 calls per lap under each verbosity preset (P1 never counts).
_VERBOSITY_BUDGET = {
    "silent": 0,
    "critical": 0,
    "normal": 4,
    "coach": 8,
}

# Rough speech estimate for the ack/neg response window (~15 chars/s).
_CHARS_PER_SECOND = 15.0
_URGENCY_RANK = {
    "safety": 0,
    "execution": 1,
    "reply": 2,
    "tactical": 3,
    "info": 4,
    "coaching": 5,
}
_COUNT_WORDS = {
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
}


class CallSink(Protocol):
    speaks_audio: bool  # True: sink plays audio -> skip screen-only calls

    def speak(self, call: Call) -> None: ...

    def cancel(self, call_id: str) -> None: ...


@dataclass(slots=True)
class Call:
    id: str
    rule_id: str
    priority: int
    text: str
    tags: list[str]
    deadline_ms: int
    lap: int
    t: float
    trigger_t: float
    handoff_age_s: float = 0.0
    max_age_s: float | None = None
    still_true: Any = None
    current: Any = None
    rival_idx: int = -1
    conflict_group: str = ""
    screen_only: bool = False
    inputs: dict[str, Any] = field(default_factory=dict)
    not_before: float = 0.0  # held in the queue until this time (min-gap spacing)
    ready_t: float = 0.0
    urgency: str = "info"
    rank: int = 4
    decision_point: str = ""
    decision_m: float | None = None
    decision_s: float | None = None
    promoted: bool = False
    outcome_score: float | None = None
    location_ref: bool = False
    resolved_by: list[str] = field(default_factory=list)
    rotate_with: list[str] = field(default_factory=list)
    flushes_queue: bool = False
    related_rules: list[str] = field(default_factory=list)
    merged_ids: list[str] = field(default_factory=list)
    count: int = 1
    brief: str = ""
    requeued: bool = False
    unchanged: dict[str, Any] = field(default_factory=dict)


@dataclass(order=True)
class _Queued:
    sort_key: tuple[int, int, float, int, float] = field(compare=True)
    call: Call = field(compare=False)


class LogSink:
    """Prints calls to stdout."""

    speaks_audio = False

    def speak(self, call: Call) -> None:
        print(f"[radio] {call.text}")

    def cancel(self, call_id: str) -> None:
        pass


class Dispatcher:
    def __init__(
        self,
        policy: PolicySettings,
        clock: Clock,
        decision_log: DecisionLog | None = None,
        sinks: list[CallSink] | None = None,
        metrics: Metrics | None = None,
        budget_override: float | None = None,
        input: InputSettings | None = None,
    ) -> None:
        self.policy = policy
        self.input = input or InputSettings()
        self.clock = clock
        self.log = decision_log or DecisionLog()
        self.sinks = [LogSink()] if sinks is None else sinks
        self.metrics = metrics or Metrics()
        self.metrics.queue_source = self.queue_status
        self.budget_override = budget_override  # inf = no cap, 0 = P1 only
        self._queue: list[_Queued] = []
        self._noted_predicate_errors: set[tuple[str, str]] = set()
        self._dropped: collections.deque[str] = collections.deque()
        self._counter = itertools.count()
        self._last_fired: dict[str, float] = {}  # rule_id -> t
        self._fires_this_stint: dict[str, int] = {}
        self._recent_texts: list[tuple[str, float]] = []
        self._last_call_t: float | None = None
        self._booking_undo: dict[
            str, tuple[str, float | None, float | None, tuple[int, int, int]]
        ] = {}
        self._calls_this_lap = 0
        self._calls_lap: tuple[int, int, int] = (0, 0, 0)
        self._run = 0
        self._run_phase = ""
        self._current: Call | None = None
        self.latest_snapshot: Snapshot | None = None
        # Driver input: presses and their effects (docs/12).
        self.quiet_until: float | None = None
        self.silent = False  # radio silent: calls go to the screen, not the headset
        self.on_press_event: Any = None  # callable(payload dict) -> hub broadcast
        self.on_response: Callable[[str, str, Snapshot], None] | None = None
        self._spoken_calls: list[tuple[Call, float]] = []  # (call, est. speech end t)
        self._spoken_rules_by_lap: dict[int, set[str]] = {}
        self._awaiting_responses: dict[str, tuple[Call, float]] = {}
        self._negatives: dict[str, int] = {}
        self._neg_mute_until: dict[str, int] = {}  # rule_id -> lap
        self._cooldown_mult: dict[str, float] = {}
        # Persisted per-rule cooldown multipliers from graded review (pitwall tune).
        self.tuned_cooldown: dict[str, float] = {}
        self._acked: dict[str, int] = {}  # rule_id -> lap acknowledged on
        self._defs: dict[str, RuleDefModel] = {}
        self._retry_rules: dict[str, Rule] = {}
        self._reply_n: dict[str, int] = {}
        self._focus_until = 0.0
        self._tactical_focus_until = 0.0
        self._rng = random.Random(0)
        self._rng_uid: int | None = None
        self._digest_prefix_index = 0

    @property
    def last_call_t(self) -> float | None:
        return self._last_call_t

    def spoken_this_lap(self, lap: int, rule_ids: Container[str]) -> bool:
        """True when a call from `rule_ids` already spoke on `lap`. The pit
        planner uses it for cancel-before-commit: a reversal only earns a
        cancel line when the driver actually heard the stop (docs/27)."""
        return any(rule_id in rule_ids for rule_id in self._spoken_rules_by_lap.get(lap, ()))

    def _note_predicate_error(self, rule_id: str, site: str, exc: Exception) -> None:
        key = (rule_id, site)
        if key in self._noted_predicate_errors:
            return
        self._noted_predicate_errors.add(key)
        log.warning("call %s predicate failed at %s: %s", rule_id, site, exc)

    # -- submission ----------------------------------------------------------

    def submit(self, candidates: list[Candidate], snapshot: Snapshot) -> None:
        if self._rng_uid is None:
            self._rng = random.Random(snapshot.session_uid)
            self._rng_uid = snapshot.session_uid
        self.latest_snapshot = snapshot
        self._refresh_queue(snapshot)
        # Suppression windows run on snapshot time so a max-speed replay
        # decides identically to 1x (docs/07 determinism).
        now = snapshot.now
        allowed_p = _VERBOSITY_PRIORITIES[self.policy.verbosity]
        for cand in candidates:
            definition = cand.rule.defn
            self._defs[cand.rule.id] = definition
            if definition.retry_on_suppression:
                self._retry_rules[cand.rule.id] = cand.rule
            else:
                self._retry_rules.pop(cand.rule.id, None)
            urgency = definition.urgency_class(cand.priority)
            rank = _URGENCY_RANK[urgency]
            decision_m, decision_s, promoted = self._decision_distance(
                urgency, definition.decision_point, snapshot
            )
            cand.inputs = {
                **cand.inputs,
                "decision_m": decision_m,
                "decision_s": decision_s,
                "promoted": promoted,
            }
            call = Call(
                screen_only=cand.screen_only or self.policy.verbosity == "silent",
                id=f"c-{next(self._counter)}",
                rule_id=cand.rule.id,
                priority=cand.priority,
                text=cand.text,
                tags=list(cand.tags),
                deadline_ms=int(self.policy.deadlines_s.get(cand.priority, 1.5) * 1000),
                lap=snapshot.lap_num,
                t=now,
                trigger_t=cand.trigger_t,
                still_true=cand.still_true,
                current=cand.current,
                conflict_group=definition.conflict_group,
                inputs=dict(cand.inputs),
                urgency=urgency,
                rank=rank,
                decision_point=definition.decision_point,
                decision_m=decision_m,
                decision_s=decision_s,
                promoted=promoted,
                outcome_score=cand.outcome_score,
                location_ref=definition.location_ref,
                resolved_by=list(definition.resolved_by),
                rotate_with=list(definition.rotate_with),
                flushes_queue=definition.flushes_queue,
                brief=cand.brief,
                unchanged=dict(cand.unchanged),
            )
            if call.rule_id == _LET_BY:
                call.rival_idx = snapshot.rival_behind_idx
            if cand.obvious:
                self._log(cand, snapshot, now, "suppressed", "obvious", call.id)
                continue
            if cand.provisional_silent:
                self._log(cand, snapshot, now, "suppressed", "provisional", call.id)
                continue
            if self._resolved_before_queue(call, now, snapshot):
                self._log(cand, snapshot, now, "suppressed", "resolved", call.id)
                continue
            planned_drops: list[tuple[Call, str]] = []
            planned_ids: set[str] = set()

            def _plan_drop(
                target: Call,
                reason: str,
                ids: set[str] = planned_ids,
                drops: list[tuple[Call, str]] = planned_drops,
            ) -> None:
                if target.id not in ids:
                    ids.add(target.id)
                    drops.append((target, reason))

            if call.rule_id == _LET_BY:
                for queued in self._queue:
                    if queued.call.rule_id == _LET_BY and queued.call.rival_idx != call.rival_idx:
                        _plan_drop(queued.call, "rebound")
            stale_coalesce = self._stale_queued_for_coalesce(call, snapshot)
            if stale_coalesce is not None:
                _plan_drop(stale_coalesce, "revalidation")
            elif self._coalesce(call, cand, snapshot, now):
                continue
            for dropped_call in self._escalated_drops(call, planned_ids):
                _plan_drop(dropped_call, "superseded_escalation")
            conflict, conflict_drops = self._plan_conflict(call, snapshot, now, planned_ids)
            if conflict is not None:
                self._log(cand, snapshot, now, "suppressed", conflict, call.id)
                continue
            for rival, reason in conflict_drops:
                _plan_drop(rival, reason)
            for dropped_call in self._resolved_by_drops(call, planned_ids):
                _plan_drop(dropped_call, "resolved")
            suppressed, not_before, next_state = self._eval_suppression(
                cand, snapshot, now, allowed_p, planned_drops
            )
            if suppressed is not None:
                self._retry_suppressed(call.rule_id, suppressed)
                self._log(cand, snapshot, now, "suppressed", suppressed, call.id)
                continue
            if self._focus_drops(call, now, snapshot):
                self._retry_suppressed(call.rule_id, "focus")
                self._log(cand, snapshot, now, "suppressed", "focus", call.id)
                continue
            if call.urgency == "reply" and self._apply_reply_absorption(call, planned_ids):
                self._log(cand, snapshot, now, "suppressed", "absorbed", call.id)
                continue
            (
                self._recent_texts,
                self._run,
                self._run_phase,
                self._calls_lap,
                self._calls_this_lap,
            ) = next_state
            for dropped, reason in planned_drops:
                self._drop_queued(dropped.id, reason)
            call.not_before = not_before
            self._book_call(call, cand, not_before)
            if call.urgency == "safety" and "systems" not in call.tags:
                self._focus_until = now + self.policy.focus_window_s
            elif call.urgency == "tactical" and "systems" not in call.tags:
                self._tactical_focus_until = now + self.policy.focus_window_s
            for queued in list(self._queue):
                if self._focus_drops(queued.call, now, snapshot):
                    self._drop_queued(queued.call.id, "focus")
            if call.urgency != "reply":
                self._apply_reply_absorption(call)
            self._queue_call(call)
            self._log(cand, snapshot, now, "queued", None, call_id=call.id)
            if call.flushes_queue:
                self._flush_for(call)

    def _retry_suppressed(self, rule_id: str, reason: str) -> None:
        rule = self._retry_rules.get(rule_id)
        if rule is not None and reason in {"budget", "focus"}:
            rule.armed = True

    def _focus_drops(self, call: Call, now: float, snapshot: Snapshot) -> bool:
        """Focus after a hazard drops coaching and P3 info. A tactical call drops
        coaching, and in a battle it drops every info call."""
        safety_focus = now < self._focus_until
        tactical_focus = now < self._tactical_focus_until
        if call.urgency == "coaching":
            return safety_focus or tactical_focus
        if call.urgency != "info":
            return False
        if safety_focus and call.priority == 3:
            return True
        return tactical_focus and self._battle_active(snapshot)

    def _eval_suppression(
        self,
        cand: Candidate,
        snapshot: Snapshot,
        now: float,
        allowed_p: set[int],
        planned_drops: list[tuple[Call, str]],
    ) -> tuple[
        str | None,
        float,
        tuple[list[tuple[str, float]], int, str, tuple[int, int, int], int],
    ]:
        d = cand.rule.defn
        last_fired = dict(self._last_fired)
        fires_this_stint = dict(self._fires_this_stint)
        recent_texts = [
            (t, when) for t, when in self._recent_texts if now - when < self.policy.dedupe_window_s
        ]
        last_call_t = self._last_call_t
        run, run_phase = self._run, self._run_phase
        calls_lap, calls_this_lap = self._calls_lap, self._calls_this_lap
        for dropped, _ in sorted(planned_drops, key=lambda item: item[0].not_before, reverse=True):
            booking = self._booking_undo.get(dropped.id)
            if booking is None:
                continue
            cd_key, prev_last_fired, prev_last_call_t, b_lap = booking
            if last_fired.get(cd_key) == dropped.not_before:
                if prev_last_fired is None:
                    last_fired.pop(cd_key, None)
                else:
                    last_fired[cd_key] = prev_last_fired
            fires_this_stint[dropped.rule_id] = max(0, fires_this_stint.get(dropped.rule_id, 0) - 1)
            if dropped.priority != 1 and calls_lap == b_lap:
                calls_this_lap = max(0, calls_this_lap - 1)
            for i, recent in enumerate(recent_texts):
                if recent == (dropped.text, dropped.not_before):
                    del recent_texts[i]
                    break
            if last_call_t == dropped.not_before:
                last_call_t = prev_last_call_t

        next_state = (recent_texts, run, run_phase, calls_lap, calls_this_lap)
        # Quiet (and quiet_until) suppress everything except P1 — guard-rail.
        if self.policy.quiet and cand.priority != 1:
            return "quiet_mode", now, next_state
        if self.quiet_until is not None and now < self.quiet_until and cand.priority != 1:
            return "quiet_until", now, next_state
        if cand.priority not in allowed_p and not (
            cand.screen_only or self.policy.verbosity == "silent"
        ):
            return "verbosity", now, next_state
        if snapshot.lap_num < self.policy.mute_until_lap:
            return "mute_until_lap", now, next_state
        if self._acked.get(cand.rule.id) == snapshot.lap_num:
            return "acknowledged", now, next_state
        mute_until = self._neg_mute_until.get(cand.rule.id)
        if cand.priority != 1 and mute_until is not None and snapshot.lap_num < mute_until:
            return "negative_backoff", now, next_state
        cd_key = d.cooldown_group or cand.rule.id
        last = last_fired.get(cd_key)
        cooldown = (
            d.cooldown_s
            * self._cooldown_mult.get(cd_key, 1.0)
            * self.tuned_cooldown.get(cand.rule.id, 1.0)
        )
        if cooldown and last is not None and now - last < cooldown:
            return "cooldown", now, next_state
        if d.max_per_stint is not None:
            if fires_this_stint.get(cand.rule.id, 0) >= d.max_per_stint:
                return "max_per_stint", now, next_state
        if any(t == cand.text for t, _ in recent_texts):
            return "dedupe", now, next_state
        if cand.priority != 1:
            # Qualifying runs sit on one lap number across garage stays; each
            # garage visit and out-lap starts a fresh budget.
            if snapshot.phase != run_phase:
                if snapshot.phase in ("garage", "out_lap"):
                    run += 1
                run_phase = snapshot.phase
            lap_key = (snapshot.lap_num, run, snapshot.line_crossings)
            if calls_lap != lap_key:
                calls_lap = lap_key
                calls_this_lap = 0
            next_state = (recent_texts, run, run_phase, calls_lap, calls_this_lap)
            budget = (
                self.budget_override
                if self.budget_override is not None
                else self.policy.calls_per_lap
                if self.policy.calls_per_lap is not None
                else _VERBOSITY_BUDGET[self.policy.verbosity]
            )
            if calls_this_lap >= budget:
                return "budget", now, next_state
            if last_call_t is not None and now - last_call_t < self.policy.min_gap_s:
                not_before = last_call_t + self.policy.min_gap_s
                if not_before - now <= self.policy.min_gap_defer_s:
                    return None, not_before, next_state
                return "budget", now, next_state
        return None, now, next_state

    def _book_call(self, call: Call, cand: Candidate, now: float) -> None:
        cd_key = cand.rule.defn.cooldown_group or cand.rule.id
        self._booking_undo[call.id] = (
            cd_key,
            self._last_fired.get(cd_key),
            self._last_call_t,
            self._calls_lap,
        )
        self._last_fired[cd_key] = now
        self._fires_this_stint[cand.rule.id] = self._fires_this_stint.get(cand.rule.id, 0) + 1
        self._recent_texts.append((cand.text, now))
        self._last_call_t = now
        if call.priority != 1:
            self._calls_this_lap += 1

    def _undo_booking(self, call: Call) -> None:
        booking = self._booking_undo.pop(call.id, None)
        if booking is None:
            return
        cd_key, prev_last_fired, prev_last_call_t, calls_lap = booking
        if self._last_fired.get(cd_key) == call.not_before:
            if prev_last_fired is None:
                self._last_fired.pop(cd_key, None)
            else:
                self._last_fired[cd_key] = prev_last_fired
        self._fires_this_stint[call.rule_id] = max(
            0, self._fires_this_stint.get(call.rule_id, 0) - 1
        )
        if call.priority != 1 and self._calls_lap == calls_lap:
            self._calls_this_lap = max(0, self._calls_this_lap - 1)
        for i, recent in enumerate(self._recent_texts):
            if recent == (call.text, call.not_before):
                del self._recent_texts[i]
                break
        if self._last_call_t == call.not_before:
            self._last_call_t = prev_last_call_t

    def _decision_distance(
        self, urgency: str, point: str, snapshot: Snapshot
    ) -> tuple[float | None, float | None, bool]:
        if urgency != "execution" or not point or snapshot.track_length_m <= 0:
            return None, None, False
        if point == "pit_entry" and snapshot.pit_entry_m > 0:
            distance = (snapshot.pit_entry_m - snapshot.lap_distance) % snapshot.track_length_m
        else:
            distance = snapshot.track_length_m - snapshot.lap_distance
        speed = max(snapshot.speed_kmh / 3.6, 10.0)
        seconds = distance / speed
        return distance, seconds, seconds <= self.policy.decision_near_s

    def _queue_key(self, call: Call) -> tuple[int, int, float, int, float]:
        promoted = call.urgency == "execution" and call.promoted
        decision_s = call.decision_s if promoted and call.decision_s is not None else 0.0
        # A call that flushed the queue is the headline: it speaks before the replies it spared.
        rank = min(call.rank, _URGENCY_RANK["execution"]) if call.flushes_queue else call.rank
        return (rank, 0 if promoted else 1, decision_s, call.priority, call.t)

    def _queue_call(self, call: Call) -> None:
        heapq.heappush(self._queue, _Queued(self._queue_key(call), call))

    def _refresh_queue(self, snapshot: Snapshot) -> None:
        for queued in self._queue:
            call = queued.call
            call.decision_m, call.decision_s, call.promoted = self._decision_distance(
                call.urgency, call.decision_point, snapshot
            )
            call.inputs.update(
                {
                    "decision_m": call.decision_m,
                    "decision_s": call.decision_s,
                    "promoted": call.promoted,
                }
            )
            queued.sort_key = self._queue_key(call)
        heapq.heapify(self._queue)

    def _resolved_before_queue(
        self, call: Call, now: float, snapshot: Snapshot | None = None
    ) -> bool:
        if not call.resolved_by:
            return False
        resolver_ids = set(call.resolved_by)
        for queued in self._queue:
            if queued.call.rule_id not in resolver_ids:
                continue
            if snapshot is not None:
                if self._unchanged_stale(queued.call, snapshot):
                    continue
                if queued.call.still_true is not None:
                    try:
                        if not queued.call.still_true(snapshot):
                            continue
                    except Exception as exc:  # noqa: BLE001 - failed checks keep the resolver active
                        self._note_predicate_error(queued.call.rule_id, "resolved.still_true", exc)
            return True
        for spoken, end_t in reversed(self._spoken_calls):
            spoken_t = end_t - len(spoken.text) / _CHARS_PER_SECOND
            if now - spoken_t > self.policy.resolved_window_s:
                break
            if now >= spoken_t and spoken.rule_id in resolver_ids:
                return True
        return False

    def _stale_queued_for_coalesce(self, call: Call, snapshot: Snapshot) -> Call | None:
        queued = next(
            (
                item.call
                for item in self._queue
                if item.call.rule_id == call.rule_id
                and (call.rule_id != _LET_BY or item.call.rival_idx == call.rival_idx)
            ),
            None,
        )
        if queued is not None and self._unchanged_stale(queued, snapshot):
            return queued
        return None

    @staticmethod
    def _unchanged_stale(call: Call, snapshot: Snapshot) -> bool:
        return any(getattr(snapshot, name, None) != was for name, was in call.unchanged.items())

    def _coalesce(self, call: Call, cand: Candidate, snapshot: Snapshot, now: float) -> bool:
        queued = next(
            (
                item.call
                for item in self._queue
                if item.call.rule_id == call.rule_id
                and (call.rule_id != _LET_BY or item.call.rival_idx == call.rival_idx)
            ),
            None,
        )
        if queued is not None and self._unchanged_stale(queued, snapshot):
            # The queued call spoke values that no longer hold (e.g. a revised
            # Plan C compound): drop it instead of merging into stale text.
            self._drop_queued(queued.id, "revalidation")
            return False
        if queued is None:
            on_air = self._current
            if (
                on_air is None
                or on_air.rule_id != call.rule_id
                or (call.rule_id == _LET_BY and on_air.rival_idx != call.rival_idx)
                or not self._mid_sentence(on_air, now)
            ):
                return False
            # A duplicate of the line on air folds into it: nothing new to say.
            on_air.count += 1
            on_air.merged_ids.append(call.id)
            cand.inputs = {**cand.inputs, "merged_into": on_air.id}
            self._log(cand, snapshot, now, "merged", None, call.id)
            return True
        queued.count += 1
        queued.merged_ids.append(call.id)
        definition = self._defs.get(call.rule_id)
        if definition is not None and definition.say_many:
            template = definition.say_many[(queued.count - 2) % len(definition.say_many)]
            try:
                queued.text = template.format(
                    count=queued.count,
                    count_word=_COUNT_WORDS.get(queued.count, str(queued.count)),
                )
            except (IndexError, KeyError, ValueError):
                queued.text = template
        queued.inputs["count"] = queued.count
        queued.inputs["merged_ids"] = list(queued.merged_ids)
        for index, recent in enumerate(self._recent_texts):
            if recent[0] == call.text and recent[1] == queued.not_before:
                self._recent_texts[index] = (queued.text, queued.not_before)
                break
        cand.inputs = {**cand.inputs, "merged_into": queued.id}
        self._log(cand, snapshot, now, "merged", None, call.id)
        return True

    def drop_budgeted(self) -> None:
        """Budget 0: drop queued P2/P3 rule calls; P1 and replies stay."""
        for q in list(self._queue):
            if q.call.priority != 1 and "reply" not in q.call.tags and q.call.urgency != "reply":
                self._drop_queued(q.call.id, "budget")

    def _drop_queued(self, call_id: str, reason: str) -> Call | None:
        kept: list[_Queued] = []
        dropped: Call | None = None
        for queued in self._queue:
            if queued.call.id == call_id and dropped is None:
                dropped = queued.call
                self._undo_booking(dropped)
                self._retry_suppressed(dropped.rule_id, reason)
                self._log_call(dropped, "suppressed", reason)
            else:
                kept.append(queued)
        if dropped is not None:
            self._queue = kept
            heapq.heapify(self._queue)
        return dropped

    def _resolved_by_drops(self, call: Call, skip_ids: set[str]) -> list[Call]:
        return [
            queued.call
            for queued in self._queue
            if queued.call.id not in skip_ids and call.rule_id in queued.call.resolved_by
        ]

    def _escalated_drops(self, call: Call, skip_ids: set[str]) -> list[Call]:
        definition = self._defs[call.rule_id]
        escalated = set(definition.escalates)
        return [
            queued.call
            for queued in self._queue
            if queued.call.id not in skip_ids and queued.call.rule_id in escalated
        ]

    def _apply_reply_absorption(self, call: Call, skip_ids: set[str] | None = None) -> bool:
        ignored = skip_ids or set()
        if call.urgency == "reply":
            if any(
                queued.call.id not in ignored
                and queued.call.urgency != "reply"
                and queued.call.rule_id in call.related_rules
                for queued in self._queue
            ):
                return True
            return False
        for queued in list(self._queue):
            reply = queued.call
            if reply.urgency == "reply" and call.rule_id in reply.related_rules:
                self._drop_queued(reply.id, "absorbed")
                if call.rank > _URGENCY_RANK["reply"]:
                    call.rank = _URGENCY_RANK["reply"]
        return False

    def _flush_for(self, call: Call) -> None:
        for queued in list(self._queue):
            if (
                queued.call.id != call.id
                and queued.call.urgency not in ("safety", "reply")
                and not queued.call.flushes_queue
            ):
                self._drop_queued(queued.call.id, "flushed")

    def _plan_conflict(
        self, call: Call, snapshot: Snapshot, now: float, skip_ids: set[str]
    ) -> tuple[str | None, list[tuple[Call, str]]]:
        definition = self._defs[call.rule_id]
        drops: list[tuple[Call, str]] = []
        for queued in self._queue:
            rival = queued.call
            if rival.id in skip_ids or rival.rule_id == call.rule_id:
                continue
            same_group = bool(call.conflict_group) and call.conflict_group == rival.conflict_group
            rotates = rival.rule_id in call.rotate_with or call.rule_id in rival.rotate_with
            supersedes = rival.rule_id in definition.supersedes
            rival_definition = self._defs.get(rival.rule_id)
            reverse_supersedes = (
                rival_definition is not None and call.rule_id in rival_definition.supersedes
            )
            contradicts = rival.rule_id in definition.contradicts or (
                rival_definition is not None and call.rule_id in rival_definition.contradicts
            )
            if not (same_group or rotates or supersedes or reverse_supersedes or contradicts):
                continue
            holds = True
            if rival.current is not None:
                try:
                    holds = bool(rival.current(snapshot))
                except Exception as exc:  # noqa: BLE001 - failed rival checks keep the call
                    self._note_predicate_error(rival.rule_id, "rival.current", exc)
            if supersedes or not holds:
                drops.append((rival, "superseded"))
                continue
            if reverse_supersedes:
                return "conflict", []
            if contradicts:
                # Two lines that contradict each other: the higher priority speaks, then the
                # higher urgency class, then the newest call.
                if (call.priority, call.rank) <= (rival.priority, rival.rank):
                    drops.append((rival, "contradicted"))
                    continue
                return "contradicted", []
            if rotates:
                if self._rng.choice((True, False)):
                    drops.append((rival, "rotated"))
                    continue
                return "rotated", []
            if call.outcome_score is not None and rival.outcome_score is not None:
                difference = call.outcome_score - rival.outcome_score
                if abs(difference) > self.policy.outcome_tie_eps:
                    if difference > 0:
                        drops.append((rival, "conflict_loser"))
                        continue
                    return "conflict_loser", []
            # No score separates them: the newest decision reflects the newest data.
            drops.append((rival, "conflict"))
        return None, drops

    # -- output --------------------------------------------------------------

    def _stale(self, call: Call, now: float) -> bool:
        return (
            "reply" not in call.tags
            and "menu" not in call.tags
            and now - call.trigger_t >= self.policy.max_call_age_s
        )

    def note_dropped(self, call_id: str) -> None:
        self._dropped.append(call_id)

    def queue_status(self, now: float | None = None) -> tuple[int, float]:
        if now is None:
            now = self.latest_snapshot.now if self.latest_snapshot is not None else self.clock.now()
        queued = [item.call for item in self._queue if "menu" not in item.call.tags]
        oldest = max((now - call.trigger_t for call in queued), default=0.0)
        return len(queued), oldest

    def drain(self, now: float | None = None) -> list[Call]:
        """Pop due calls in urgency order and return calls emitted."""
        if now is None:
            now = self.latest_snapshot.now if self.latest_snapshot is not None else self.clock.now()
        while self._dropped:
            call_id = self._dropped.popleft()
            for index, (call, _) in enumerate(self._spoken_calls):
                if call.id == call_id:
                    del self._spoken_calls[index]
                    if self._current is call:
                        self._current = None
                    self._log_call(call, "suppressed", "stale")
                    break
            self.metrics.forget_handoff(call_id)
        emitted: list[Call] = []
        held: list[_Queued] = []
        speaking = self._current
        snap = self.latest_snapshot
        on_straight = bool(snap.on_straight) if snap is not None else False
        if snap is not None:
            for call, expiry in list(self._awaiting_responses.values()):
                if now > expiry:
                    self._resolve_no_response(call, now, snap)
        if snap is not None:
            self._refresh_queue(snap)
        while self._queue:
            q = heapq.heappop(self._queue)
            call = q.call
            prompt = "menu" in call.tags
            if self._stale(call, now):
                self._log_call(call, "suppressed", "stale")
                if snap is not None:
                    self._resolve_no_response(call, now, snap)
                self._booking_undo.pop(call.id, None)
                continue
            waits_for_straight = call.priority == 3 and self.policy.p3_straight_only
            deadline_ms = call.deadline_ms
            if waits_for_straight:
                deadline_ms += int(self.policy.p3_straight_wait_s * 1000)
            deadline_start = max(call.t, call.not_before, call.ready_t)
            if (now - deadline_start) * 1000 >= deadline_ms:
                if not prompt:
                    self._log_call(call, "suppressed", "deadline")
                if snap is not None:
                    self._resolve_no_response(call, now, snap)
                self._booking_undo.pop(call.id, None)
                continue
            if now < call.not_before or (waits_for_straight and not on_straight):
                held.append(q)
                continue
            if (
                call.rule_id == _LET_BY
                and self.latest_snapshot is not None
                and call.rival_idx != self.latest_snapshot.rival_behind_idx
            ):
                self._undo_booking(call)
                self._log_call(call, "suppressed", "rebound")
                continue
            if call.still_true is not None and self.latest_snapshot is not None:
                try:
                    if not call.still_true(self.latest_snapshot):
                        self._log_call(call, "suppressed", "revalidation")
                        self._booking_undo.pop(call.id, None)
                        continue
                except Exception as exc:  # noqa: BLE001 - failed checks keep the queued call
                    self._note_predicate_error(call.rule_id, "drain.still_true", exc)
            if call.location_ref and self._coherence_conflict(call, now):
                self._log_call(call, "suppressed", "coherence")
                self._booking_undo.pop(call.id, None)
                continue
            if (
                speaking is not None
                and self._current is speaking
                and not call.screen_only
                and self._mid_sentence(speaking, now)
                and not self._preempts(call, speaking)
            ):
                speech_end = next(
                    (end_t for spoken, end_t in self._spoken_calls if spoken.id == speaking.id),
                    None,
                )
                if speech_end is not None:
                    q.call.ready_t = max(q.call.ready_t, speech_end)
                held.append(q)
                continue
            if self._digest_member(call) and self._digest_allowed(call, now, on_straight):
                due_info = [call]
                due_info.extend(
                    item.call
                    for item in self._queue
                    if item.call.id != call.id
                    and self._digest_member(item.call)
                    and self._digest_call_ready(item.call, now, on_straight)
                )
                if len(due_info) >= 2:
                    call = self._make_digest(due_info, now, snap)
                    prompt = False
            if (
                self._current is not None
                and self._preempts(call, self._current)
                and self._mid_sentence(self._current, now)
            ):
                interrupted = self._current
                for sink in self.sinks:
                    sink.cancel(interrupted.id)
                keeps_place = ("reply" in interrupted.tags and "menu" not in interrupted.tags) or (
                    interrupted.urgency == "execution" and interrupted.promoted
                )
                if (
                    keeps_place
                    and self._effective_class(call) == "safety"
                    and not call.flushes_queue
                ):
                    if not interrupted.requeued:
                        interrupted.requeued = True
                        interrupted.t = now
                        interrupted.not_before = now
                        held.append(_Queued(self._queue_key(interrupted), interrupted))
                        self._log_call(interrupted, "requeued", "preempted")
                    else:
                        self._log_call(interrupted, "suppressed", "preempted")
                else:
                    self._log_call(interrupted, "suppressed", "preempted")
                self._current = None
                speaking = call
            spoken_t = self.clock.now()
            muted = call.screen_only or self._silenced(call)
            call.handoff_age_s = now - call.trigger_t
            call.max_age_s = (
                None if "reply" in call.tags or "menu" in call.tags else self.policy.max_call_age_s
            )
            audio_handed_off = False
            for sink in self.sinks:
                if prompt and not sink.speaks_audio:
                    continue
                if muted and sink.speaks_audio:
                    continue
                sink.speak(call)
                if sink.speaks_audio:
                    audio_handed_off = True
            if audio_handed_off:
                self.metrics.note_handoff(call.id, time.time())
            self._current = call
            if prompt:
                self._booking_undo.pop(call.id, None)
                continue  # menu item names: audio only, not logged or repeatable
            self.metrics.note_queue_wait(call.trigger_t, spoken_t)
            end_t = now + len(call.text) / _CHARS_PER_SECOND
            self._spoken_calls.append((call, end_t))
            self._spoken_calls = self._spoken_calls[-16:]
            self._spoken_rules_by_lap.setdefault(call.lap, set()).add(call.rule_id)
            for old_lap in [k for k in self._spoken_rules_by_lap if k < call.lap - 4]:
                del self._spoken_rules_by_lap[old_lap]
            definition = self._defs.get(call.rule_id)
            if definition is not None and definition.no_response:
                window = (
                    definition.response_window_s
                    if definition.response_window_s is not None
                    else self.input.response_window_s
                )
                self._awaiting_responses[call.id] = (call, end_t + window)
            self._log_call(call, "fired", None)
            self._booking_undo.pop(call.id, None)
            emitted.append(call)
        for q in held:
            heapq.heappush(self._queue, q)
        return emitted

    def _resolve_no_response(self, call: Call, now: float, snapshot: Snapshot) -> None:
        definition = self._defs.get(call.rule_id)
        if definition is None or not definition.no_response:
            return
        self._awaiting_responses.pop(call.id, None)
        answer = definition.no_response
        self._log_press(
            now,
            snapshot,
            "no_response",
            call,
            answer,
            extra={"assumed_answer": answer},
        )
        if self.on_response is not None:
            self.on_response(call.rule_id, answer, snapshot)

    def _effective_class(self, call: Call) -> str:
        if call.rank == _URGENCY_RANK["reply"] and call.urgency != "reply":
            return "reply"
        return call.urgency

    def _preempts(self, incoming: Call, current: Call) -> bool:
        if "menu" in current.tags:
            return False
        new_class = self._effective_class(incoming)
        current_class = self._effective_class(current)
        if new_class == "safety":
            return True
        if new_class == "execution":
            if incoming.promoted:
                return current_class in ("reply", "tactical", "info", "coaching")
            return current_class in ("info", "coaching") and incoming.priority < current.priority
        if new_class == "reply":
            return False
        if new_class == "tactical":
            return current_class in ("info", "coaching")
        return False

    def _mid_sentence(self, call: Call, now: float) -> bool:
        return any(spoken.id == call.id and now < end_t for spoken, end_t in self._spoken_calls)

    def _coherence_conflict(self, call: Call, now: float) -> bool:
        for spoken, end_t in reversed(self._spoken_calls):
            spoken_t = end_t - len(spoken.text) / _CHARS_PER_SECOND
            if now - spoken_t > self.policy.coherence_window_s:
                break
            if now >= spoken_t and (spoken.urgency == "safety" or "traffic" in spoken.tags):
                return True
        return False

    def _battle_active(self, snapshot: Snapshot | None) -> bool:
        if snapshot is None:
            return False
        return any(
            0 < gap <= self.policy.digest_battle_gap_s
            for gap in (snapshot.gap_ahead_s, snapshot.gap_behind_s)
        )

    def _digest_call_ready(self, call: Call, now: float, on_straight: bool) -> bool:
        if self._stale(call, now):
            return False
        if call.flushes_queue:
            return False
        deadline_ms = call.deadline_ms
        if call.priority == 3 and self.policy.p3_straight_only:
            deadline_ms += int(self.policy.p3_straight_wait_s * 1000)
        deadline_start = max(call.t, call.not_before, call.ready_t)
        if (now - deadline_start) * 1000 >= deadline_ms:
            return False
        if now < call.not_before:
            return False
        if call.priority == 3 and self.policy.p3_straight_only and not on_straight:
            return False
        if (
            call.rule_id == _LET_BY
            and self.latest_snapshot is not None
            and call.rival_idx != self.latest_snapshot.rival_behind_idx
        ):
            return False
        if call.still_true is not None and self.latest_snapshot is not None:
            try:
                if not call.still_true(self.latest_snapshot):
                    return False
            except Exception as exc:  # noqa: BLE001 - failed checks keep the digest call
                self._note_predicate_error(call.rule_id, "digest.still_true", exc)
        return not (call.location_ref and self._coherence_conflict(call, now))

    def _quiet_stretch(self, snapshot: Snapshot | None) -> bool:
        if snapshot is None:
            return False
        return all(
            math.isfinite(gap) and gap > self.policy.digest_tactical_gap_s
            for gap in (snapshot.gap_ahead_s, snapshot.gap_behind_s)
        )

    def _digest_member(self, call: Call) -> bool:
        """Info always joins a digest. A tactical line joins on a quiet stretch."""
        if call.urgency == "info":
            return True
        return call.urgency == "tactical" and self._quiet_stretch(self.latest_snapshot)

    def _digest_allowed(self, call: Call, now: float, on_straight: bool) -> bool:
        if self._battle_active(self.latest_snapshot):
            return False
        if any(item.call.rank <= 3 and not self._digest_member(item.call) for item in self._queue):
            return False
        return self._digest_call_ready(call, now, on_straight)

    def _make_digest(self, calls: list[Call], now: float, snapshot: Snapshot | None) -> Call:
        all_calls = sorted(calls, key=lambda item: item.t, reverse=True)
        # The cap counts info briefs. Tactical lines carry an action and always stay in.
        info_calls = [item for item in all_calls if item.urgency == "info"]
        kept_info = set(id(item) for item in info_calls[: self.policy.digest_max_items])
        selected = [item for item in all_calls if item.urgency != "info" or id(item) in kept_info]
        selected_ids = {call.id for call in selected}
        grouped_ids = {call.id for call in all_calls}
        self._queue = [item for item in self._queue if item.call.id not in grouped_ids]
        heapq.heapify(self._queue)
        prefix = ""
        prefixes = self.policy.digest_prefixes
        if prefixes:
            prefix = prefixes[self._digest_prefix_index % len(prefixes)]
            self._digest_prefix_index += 1
        briefs = [call.brief or call.text for call in selected]
        non_p1_count = sum(call.priority != 1 for call in all_calls)
        if non_p1_count:
            self._calls_this_lap = max(0, self._calls_this_lap - non_p1_count + 1)
        digest = Call(
            id=f"c-{next(self._counter)}",
            rule_id="digest",
            priority=3 if non_p1_count else 1,
            text=prefix + ". ".join(briefs),
            tags=[],
            deadline_ms=3000,
            lap=snapshot.lap_num if snapshot is not None else selected[0].lap,
            t=now,
            trigger_t=min(call.trigger_t for call in selected),
            urgency="info",
            rank=_URGENCY_RANK["info"],
            inputs={"digest_ids": [call.id for call in selected]},
            merged_ids=[call.id for call in selected],
            count=len(selected),
            brief=prefix + ". ".join(briefs),
        )
        for source in all_calls:
            source.inputs["digest_id"] = digest.id
            self._booking_undo.pop(source.id, None)
            if source.id in selected_ids:
                self._log_call(source, "digested", "digest")
            else:
                self._log_call(source, "digest_overflow", "digest")
        return digest

    def _silenced(self, call: Call) -> bool:
        if not self.silent or "reply" in call.tags:
            return False
        return not (call.priority == 1 and self.input.silent_keeps_p1)

    def toggle_silent(self, snapshot: Snapshot) -> None:
        """Radio silent on/off: leave the driver alone; the screen keeps the radio."""
        self.silent = not self.silent
        now = snapshot.now
        self._log_press(now, snapshot, "silent_on" if self.silent else "silent_off", None, None)
        pool = self.input.silent_on_replies if self.silent else self.input.silent_off_replies
        self._reply(list(pool), snapshot)
        self._broadcast_press(
            {"kind": "silent" if self.silent else "unsilent", "lap": snapshot.lap_num, "text": ""}
        )

    def announce_mindset(self, name: str, snapshot: Snapshot) -> None:
        """Log + voice-confirm a live mindset switch (docs/12)."""
        self.log.mindset = name
        self._log_press(snapshot.now, snapshot, f"mindset_{name}", None, None)
        reply = self.input.mindset_replies.get(name)
        self._reply([reply] if reply else [f"Copy, {name}."], snapshot)
        self._broadcast_press({"kind": "mindset", "lap": snapshot.lap_num, "text": name})

    # -- driver menu (docs/12) -------------------------------------------------

    def menu_prompt(self, text: str, snapshot: Snapshot) -> None:
        """Speak a highlighted menu item: short, replaces any earlier prompt."""
        self.cancel_menu_prompt()
        self._push_reply(text, "menu", ["reply", "menu"], 1500, snapshot)

    def menu_reply(
        self, text: str, rule_id: str, snapshot: Snapshot, related_rules: list[str] | None = None
    ) -> None:
        """Pit-wall answer to a menu pick: P1 reply, bypasses budget and silence."""
        self._push_reply(
            text,
            rule_id,
            ["reply", "menu_answer"],
            4000,
            snapshot,
            related_rules=related_rules or [],
        )

    def set_volume(self, percent: int) -> None:
        for sink in self.sinks:
            setter = getattr(sink, "set_volume", None)
            if callable(setter):
                setter(percent)

    def cancel_menu_prompt(self) -> None:
        kept = [q for q in self._queue if "menu" not in q.call.tags]
        if len(kept) != len(self._queue):
            for queued in self._queue:
                if "menu" in queued.call.tags:
                    self._booking_undo.pop(queued.call.id, None)
            self._queue = kept
            heapq.heapify(self._queue)
        if self._current is not None and "menu" in self._current.tags:
            for sink in self.sinks:
                sink.cancel(self._current.id)
            self._current = None

    def _push_reply(
        self,
        text: str,
        rule_id: str,
        tags: list[str],
        deadline_ms: int,
        snapshot: Snapshot,
        related_rules: list[str] | None = None,
    ) -> None:
        now = snapshot.now
        call = Call(
            id=f"c-{next(self._counter)}",
            rule_id=rule_id,
            priority=1,
            text=text,
            tags=tags,
            deadline_ms=deadline_ms,
            lap=snapshot.lap_num,
            t=now,
            trigger_t=now,
            urgency="reply",
            rank=_URGENCY_RANK["reply"],
            related_rules=list(related_rules or []),
        )
        if self._apply_reply_absorption(call):
            self._log_call(call, "suppressed", "absorbed")
            return
        self._queue_call(call)

    def purge(self, reason: str, now: float | None = None) -> int:
        """Drop every queued (not yet spoken) call, logging each as suppressed."""
        purged = 0
        while self._queue:
            call = heapq.heappop(self._queue).call
            self._booking_undo.pop(call.id, None)
            self._log_call(call, "suppressed", reason)
            purged += 1
        return purged

    def reset_session(self, session_uid: int = 0) -> None:
        """New session: clear the queue and per-stint/per-lap budgets."""
        self._queue.clear()
        self._retry_rules.clear()
        self._booking_undo.clear()
        self._fires_this_stint.clear()
        self._calls_this_lap = 0
        self._calls_lap = (0, 0, 0)
        self._run = 0
        self._run_phase = ""
        self._current = None
        self.quiet_until = None
        self._focus_until = 0.0
        self._tactical_focus_until = 0.0
        self._rng = random.Random(session_uid)
        self._rng_uid = session_uid
        self._digest_prefix_index = 0
        self._spoken_calls.clear()
        self._spoken_rules_by_lap.clear()
        self._awaiting_responses.clear()
        self._negatives.clear()
        self._neg_mute_until.clear()
        self._cooldown_mult.clear()
        self._acked.clear()
        snap = self.latest_snapshot
        self.log.write(
            {
                "t": snap.now if snap else self.clock.now(),
                "session_time": snap.session_time if snap else None,
                "lap": snap.lap_num if snap else None,
                "lap_distance": snap.lap_distance if snap else None,
                "rule_id": None,
                "outcome": "session_reset",
                "suppressed_by": None,
                "inputs": {},
                "text": "",
            }
        )

    async def run(self) -> None:
        """Live loop: drain the queue periodically."""
        while True:
            self.drain()
            await self.clock.sleep(0.05)

    # -- driver input ------------------------------------------------------

    def on_press(self, press: Press, snapshot: Snapshot) -> None:
        """Route an ack/neg/bookmark to the most recent spoken call (docs/12)."""
        now = snapshot.now
        if press.kind == "silent" or (
            press.kind == "bookmark" and self.input.long_press == "silent"
        ):
            self.toggle_silent(snapshot)
            return
        target: Call | None = None
        for call, end_t in reversed(self._spoken_calls):
            if "reply" in call.tags:
                continue
            d = self._defs.get(call.rule_id)
            window = self.input.response_window_s
            if d is not None and d.response_window_s is not None:
                window = d.response_window_s
            if now - end_t <= window:
                target = call
                break
        payload: dict[str, Any] = {
            "kind": press.kind,
            "lap": snapshot.lap_num,
            "rule_id": target.rule_id if target else None,
            "text": target.text if target else "",
        }
        if press.kind == "bookmark":
            self._log_press(
                now,
                snapshot,
                "bookmark",
                None,
                None,
                extra={"kind": "hold", "context": snapshot_scalars(snapshot)},
            )
            self._broadcast_press(payload)
            return
        if target is None:
            if press.kind == "ack" and self.quiet_until is not None and now < self.quiet_until:
                self.quiet_until = None
                self._log_press(now, snapshot, "quiet_off", None, None)
                self._reply(["Radio's back on.", "Back with you."], snapshot)
            elif press.kind == "ack":
                # Say again: re-speak the last spoken call without booking it.
                said = [(c, t) for c, t in self._spoken_calls if "reply" not in c.tags]
                if (
                    self.input.say_again
                    and said
                    and now - said[-1][1] <= self.input.say_again_window_s
                ):
                    last, _ = said[-1]
                    self._log_press(now, snapshot, "say_again", last, None)
                    replay = Call(
                        id=f"c-{next(self._counter)}",
                        rule_id=last.rule_id,
                        priority=last.priority,
                        text=last.text,
                        tags=[*last.tags, "say_again"],
                        deadline_ms=last.deadline_ms,
                        lap=snapshot.lap_num,
                        t=now,
                        trigger_t=now,
                        still_true=None,
                        screen_only=last.screen_only,
                        inputs={**last.inputs, "repeat_of": last.id},
                        urgency=last.urgency,
                        rank=last.rank,
                        decision_point=last.decision_point,
                        decision_m=last.decision_m,
                        decision_s=last.decision_s,
                        promoted=last.promoted,
                        outcome_score=last.outcome_score,
                        location_ref=last.location_ref,
                        resolved_by=list(last.resolved_by),
                        rotate_with=list(last.rotate_with),
                        flushes_queue=last.flushes_queue,
                        related_rules=list(last.related_rules),
                        brief=last.brief,
                    )
                    self._queue_call(replay)
                else:
                    payload["kind"] = "bookmark"
                    self._log_press(
                        now,
                        snapshot,
                        "bookmark",
                        None,
                        None,
                        extra={"kind": "tap", "context": snapshot_scalars(snapshot)},
                    )
                    self._reply(self.input.bookmark_replies, snapshot)
            else:  # neg with no target: quiet for quiet_minutes
                self.quiet_until = now + self.input.quiet_minutes * 60
                self._log_press(now, snapshot, "quiet_until", None, None)
                mins = f"{self.input.quiet_minutes:g}"
                self._reply(
                    [f"Copy, going quiet for {mins} minutes. Click to undo."],
                    snapshot,
                )
            self._broadcast_press(payload)
            return
        grade = "good" if press.kind == "ack" else "noise"
        self._log_press(
            now,
            snapshot,
            press.kind,
            target,
            press.kind,
            extra={
                "grade": grade,
                "grade_source": "press",
                "grade_call_id": target.inputs.get("repeat_of") or target.id,
            },
        )
        d = self._defs.get(target.rule_id)
        own = (d.on_ack if press.kind == "ack" else d.on_neg) if d is not None else ""
        pool = [own] if isinstance(own, str) and own else list(own) if own else []
        generic = self.input.ack_replies if press.kind == "ack" else self.input.neg_replies
        self._reply(pool or generic, snapshot)
        self._awaiting_responses.pop(target.id, None)
        if self.on_response is not None:
            self.on_response(target.rule_id, press.kind, snapshot)
        if press.kind == "ack":
            self._acked[target.rule_id] = snapshot.lap_num
        else:
            n = self._negatives.get(target.rule_id, 0) + 1
            self._negatives[target.rule_id] = n
            if target.priority != 1:  # a negative never mutes P1
                if n == 1:
                    self._neg_mute_until[target.rule_id] = (
                        snapshot.lap_num + self.input.negative_mute_laps
                    )
                else:
                    key = target.rule_id
                    self._cooldown_mult[key] = self._cooldown_mult.get(key, 1.0) * 2
        self._broadcast_press(payload)

    def _reply(self, pool: list[str], snapshot: Snapshot) -> None:
        """Queue a short spoken reply to a press; bypasses quiet, silent and budgets."""
        if not self.input.spoken_replies or not pool:
            return
        now = snapshot.now
        n = self._reply_n.get(pool[0], 0)
        self._reply_n[pool[0]] = n + 1
        reply = Call(
            id=f"c-{next(self._counter)}",
            rule_id="reply",
            priority=1,
            text=pool[n % len(pool)],
            tags=["reply"],
            deadline_ms=3000,
            lap=snapshot.lap_num,
            t=now,
            trigger_t=now,
            urgency="reply",
            rank=_URGENCY_RANK["reply"],
        )
        self._queue_call(reply)

    def _log_press(
        self,
        now: float,
        snap: Snapshot,
        outcome: str,
        call: Call | None,
        by: str | None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        record: dict[str, Any] = {
            "t": now,
            "session_time": snap.session_time,
            "lap": snap.lap_num,
            "lap_distance": snap.lap_distance,
            "rule_id": call.rule_id if call else None,
            "call_id": call.id if call else None,
            "outcome": outcome,
            "suppressed_by": by,
            "inputs": {},
            "text": call.text if call else "",
        }
        record.update(extra or {})
        self.log.write(record)

    def _broadcast_press(self, payload: dict[str, Any]) -> None:
        if self.on_press_event is not None:
            self.on_press_event(payload)

    def _log(
        self,
        cand: Candidate,
        snap: Snapshot,
        now: float,
        outcome: str,
        by: str | None,
        call_id: str | None = None,
    ) -> None:
        self.log.write(
            {
                "t": now,
                "session_time": snap.session_time,
                "lap": snap.lap_num,
                "lap_distance": snap.lap_distance,
                "call_id": call_id,
                "rule_id": cand.rule.id,
                "priority": cand.priority,
                "urgency": cand.rule.defn.urgency_class(cand.priority),
                "rank": _URGENCY_RANK[cand.rule.defn.urgency_class(cand.priority)],
                "outcome": outcome,
                "suppressed_by": by,
                "inputs": cand.inputs,
                "text": cand.text,
                "active_plan": snap.active_plan,
                "on_plan": snap.on_plan if snap.active_plan else None,
            }
        )

    def _log_call(self, call: Call, outcome: str, by: str | None) -> None:
        snap = self.latest_snapshot
        self.log.write(
            {
                "t": snap.now if snap else self.clock.now(),
                "session_time": snap.session_time if snap else None,
                "lap": call.lap,
                "lap_distance": snap.lap_distance if snap else None,
                "call_id": call.id,
                "rule_id": call.rule_id,
                "priority": call.priority,
                "urgency": call.urgency,
                "rank": call.rank,
                "outcome": outcome,
                "suppressed_by": by,
                "inputs": {
                    **call.inputs,
                    "decision_m": call.decision_m,
                    "decision_s": call.decision_s,
                    "promoted": call.promoted,
                    "merged_ids": list(call.merged_ids),
                    "count": call.count,
                },
                "text": call.text,
                "active_plan": snap.active_plan if snap else "",
                "on_plan": snap.on_plan if snap and snap.active_plan else None,
            }
        )
