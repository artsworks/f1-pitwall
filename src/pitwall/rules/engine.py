"""Rule engine: evaluate declarative rules against a snapshot.

Per-rule hysteresis: fires on the `when` rising edge, re-arms on `clear_when`
(or on `when` going false if no clear_when). `requires` packets must be fresh.
"""

from __future__ import annotations

import dataclasses
import logging
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from pitwall.config.models import RuleDefModel
from pitwall.rules import spoken
from pitwall.rules.expr import (
    Predicate,
    TrackedNamespace,
    make_namespace,
    namespace_data,
    public_names,
)
from pitwall.rules.phrases import PhraseBook
from pitwall.state.session import Snapshot

log = logging.getLogger(__name__)

STALENESS_DEFAULT_S = 1.0


def _jsonable(value: Any) -> Any:
    """Decision-log inputs must survive json.dumps (JSONL and SQLite mirrors)."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return _jsonable(dataclasses.asdict(value))
    if isinstance(value, Mapping):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


class _WithRepeat(dict[str, Any]):
    """Format mapping: the predicate namespace plus `repeat`, the number of
    times this call triggered inside its repeat window (1 = first time).
    `quantize` buckets numeric slots so spoken text lands on warm-cacheable
    values; briefs stay raw."""

    def __init__(self, ns: Mapping[str, Any], repeat: int, *, quantize: bool = True) -> None:
        super().__init__(repeat=repeat)
        self._ns = ns
        self._quantize = quantize

    def __missing__(self, key: str) -> Any:
        value = self._ns[key]
        if self._quantize:
            value = spoken.quantize(key, value)
        return _OneDecimal(value) if type(value) is float else value


class _OneDecimal(float):
    """Float that renders to one decimal when a template gives no format spec."""

    def __format__(self, spec: str) -> str:
        if spec:
            return format(float(self), spec)
        text = f"{float(self):.1f}"
        return text[:-2] if text.endswith(".0") else text


@dataclass(slots=True)
class Candidate:
    rule: Rule
    text: str
    priority: int
    tags: list[str]
    still_true: Callable[[Snapshot], bool] | None
    inputs: dict[str, Any]
    trigger_t: float
    screen_only: bool = False
    current: Callable[[Snapshot], bool] | None = None
    outcome_score: float | None = None
    obvious: bool = False
    provisional_silent: bool = False
    brief: str = ""
    unchanged: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Suppressed:
    rule: Rule
    reason: str
    detail: str = ""
    inputs: dict[str, Any] | None = None


class Rule:
    def __init__(self, defn: RuleDefModel) -> None:
        self.defn = defn
        self.id = defn.id
        self.when = Predicate(defn.when)
        self.clear_when = Predicate(defn.clear_when) if defn.clear_when else None
        self._still_true = Predicate(defn.still_true) if defn.still_true else None
        self._suppress_when = {
            reason: Predicate(expr) for reason, expr in defn.suppress_when.items()
        }
        self._last_suppression: dict[str, tuple[int, int]] = {}
        self.armed = True
        self._rearm_seen: dict[str, Any] = {}
        self.obvious_noted = False
        self.fires_this_stint = 0
        self.phrases = PhraseBook(defn)
        self.severity = [Predicate(t.when) for t in defn.severity]
        self._outcome_score = Predicate(defn.outcome_score) if defn.outcome_score else None
        self._obvious = Predicate(defn.obvious_when) if defn.obvious_when else None
        self._worst_case = Predicate(defn.worst_case_when) if defn.worst_case_when else None

    def extras(self, ns: TrackedNamespace) -> tuple[float | None, bool, bool]:
        score = self._outcome_score(ns) if self._outcome_score is not None else None
        if isinstance(score, bool) or not isinstance(score, int | float):
            score = None
        else:
            score = float(score)
            if not math.isfinite(score):
                score = None
        obvious = bool(self._obvious(ns)) if self._obvious is not None else False
        worst_case = bool(self._worst_case(ns)) if self._worst_case is not None else True
        provisional_silent = self.defn.provisional and not (
            self.defn.worst_case_urgent and worst_case
        )
        return score, obvious, provisional_silent

    def still_true(self, snapshot: Snapshot, ns_kwargs: dict[str, Any]) -> bool:
        if self._still_true is None:
            return True
        ns = make_namespace(snapshot, **ns_kwargs)
        return bool(self._still_true(ns))

    def holds(self, snapshot: Snapshot, ns_kwargs: dict[str, Any]) -> bool:
        ns = make_namespace(snapshot, **ns_kwargs)
        return bool(self.when(ns)) and self.suppression_reason(ns) is None

    def suppression_reason(self, ns: TrackedNamespace) -> str | None:
        for reason, predicate in self._suppress_when.items():
            if predicate(ns):
                return reason
        return None

    def should_log_suppression(self, snapshot: Snapshot, reason: str) -> bool:
        key = (snapshot.session_uid, snapshot.lap_num)
        if key == self._last_suppression.get(reason):
            return False
        self._last_suppression[reason] = key
        return True


@dataclass(slots=True)
class EvalResult:
    candidates: list[Candidate] = field(default_factory=list)
    suppressed: list[Suppressed] = field(default_factory=list)


class RuleEngine:
    def __init__(
        self,
        rules: list[RuleDefModel],
        *,
        thresholds: Mapping[str, Any],
        mode: Mapping[str, Any],
        staleness_s: Mapping[str, float] | None = None,
    ) -> None:
        self.rules = [Rule(r) for r in rules]
        self.thresholds = dict(thresholds)
        self.mode = {
            "sector_loss_call_ms": 100,
            "battle_conserve_calls": True,
            **mode,
        }
        self.staleness_s = dict(staleness_s or {})
        self._noted_errors: set[tuple[str, str]] = set()

    def _note_error(self, rule: Rule, kind: str, exc: Exception) -> None:
        key = (rule.id, kind)
        if key in self._noted_errors:
            return
        self._noted_errors.add(key)
        log.warning("rule %s %s: %s", rule.id, kind, exc)

    def _ns_kwargs(self) -> dict[str, Any]:
        return {
            "thresholds": self.thresholds,
            "mode": self.mode,
            "staleness_age": self._age,
            "staleness_limit": self._limit,
        }

    _snapshot: Snapshot | None = None

    def _age(self, name: str) -> float:
        assert self._snapshot is not None
        return self._snapshot.age(name)

    def _limit(self, name: str) -> float:
        return self.staleness_s.get(name, STALENESS_DEFAULT_S)

    def _call_checks(
        self, rule: Rule, ns_kwargs: dict[str, Any], data: Mapping[str, Any]
    ) -> tuple[
        Callable[[Snapshot], bool] | None,
        Callable[[Snapshot], bool] | None,
        dict[str, Any],
    ]:
        """still_true/current closures plus the trigger-time values of the
        rule's `unchanged` fields. The frozen values ride on the call so the
        dispatcher can drop it when one of them changes."""
        d = rule.defn
        frozen = {name: data.get(name) for name in d.unchanged}
        still_true = None
        if rule._still_true is not None or frozen or rule._suppress_when:

            def still_true(
                s: Snapshot,
                r: Rule = rule,
                k: dict[str, Any] = ns_kwargs,
                f: dict[str, Any] = frozen,
            ) -> bool:
                for name, was in f.items():
                    if getattr(s, name, None) != was:
                        return False
                if r._suppress_when:
                    ns = make_namespace(s, **k)
                    if r.suppression_reason(ns) is not None:
                        return False
                    if r._still_true is not None:
                        return bool(r._still_true(ns))
                    return True
                return r.still_true(s, k) if r._still_true is not None else True

        current = None
        if d.conflict_group or d.supersedes or d.rotate_with:
            if rule._still_true is not None:
                current = still_true
            else:

                def current(
                    s: Snapshot,
                    r: Rule = rule,
                    k: dict[str, Any] = ns_kwargs,
                    f: dict[str, Any] = frozen,
                ) -> bool:
                    for name, was in f.items():
                        if getattr(s, name, None) != was:
                            return False
                    return r.holds(s, k)

        return still_true, current, frozen

    def candidate_for(self, rule_id: str, snapshot: Snapshot, text: str | None = None) -> Candidate:
        """Build a rule candidate for replay without changing its trigger state."""
        self._snapshot = snapshot
        rule = next(item for item in self.rules if item.id == rule_id)
        data = namespace_data(snapshot, **self._ns_kwargs())
        ns = TrackedNamespace(data)
        severity = 0
        for i, pred in enumerate(rule.severity, start=1):
            try:
                if pred(ns):
                    severity = i
                    break
            except Exception as exc:  # noqa: BLE001 - broken severity falls back to the prior tier
                self._note_error(rule, "severity_error", exc)
                continue
        tier_priority = rule.defn.severity[severity - 1].priority if severity else None
        priority = tier_priority or rule.defn.priority
        template = text
        if template is None:
            _, pool = rule.phrases.pool(1, severity)
            template = pool[0] if pool else ""
        try:
            rendered = template.format_map(_WithRepeat(ns, 1, quantize=True))
        except Exception as exc:  # noqa: BLE001 - broken templates use their source text
            self._note_error(rule, "format_error", exc)
            rendered = template
        try:
            outcome_score, obvious, provisional_silent = rule.extras(ns)
        except Exception as exc:  # noqa: BLE001 - optional extras fall back to defaults
            self._note_error(rule, "extras_error", exc)
            outcome_score, obvious, provisional_silent = None, False, False
        snap_attrs = frozenset(public_names(snapshot))
        inputs = {
            name: _jsonable(ns.get(name))
            for name in dict.fromkeys(ns.accessed)
            if name in snap_attrs
        }
        ns_kwargs = self._ns_kwargs()
        still_true, current, frozen = self._call_checks(rule, ns_kwargs, data)
        d = rule.defn

        brief = ""
        if d.brief:
            try:
                brief = d.brief.format_map(_WithRepeat(ns, 1, quantize=False))
            except Exception as exc:  # noqa: BLE001 - broken briefs use their source text
                self._note_error(rule, "brief_error", exc)
                brief = d.brief
        return Candidate(
            rule=rule,
            text=rendered,
            priority=priority,
            tags=list(d.tags),
            still_true=still_true,
            inputs=inputs,
            trigger_t=snapshot.now,
            screen_only=d.screen_only,
            current=current,
            outcome_score=outcome_score,
            obvious=obvious,
            provisional_silent=provisional_silent,
            brief=brief,
            unchanged=frozen,
        )

    def evaluate(self, snapshot: Snapshot) -> EvalResult:
        self._snapshot = snapshot
        result = EvalResult()
        data = namespace_data(snapshot, **self._ns_kwargs())
        snap_attrs = frozenset(public_names(snapshot))
        for rule in self.rules:
            d = rule.defn
            if d.sessions and snapshot.session_kind not in d.sessions:
                continue
            if snapshot.lap_num < d.min_lap:
                result.suppressed.append(Suppressed(rule, "min_lap"))
                continue
            stale = [r for r in d.requires if snapshot.age(r) >= self._limit(r)]
            if stale:
                result.suppressed.append(Suppressed(rule, "stale"))
                continue
            ns = TrackedNamespace(data)
            try:
                fired = bool(rule.when(ns))
                blocked = rule.suppression_reason(ns) if fired and d.suppress_when else None
                fired = fired and blocked is None
            except Exception as exc:  # noqa: BLE001 - failed predicates suppress this rule
                self._note_error(rule, "expr_error", exc)
                result.suppressed.append(Suppressed(rule, "expr_error", str(exc)))
                continue
            if rule.clear_when is not None:
                try:
                    if rule.clear_when(ns):
                        rule.armed = True
                except Exception as exc:  # noqa: BLE001 - failed clear predicates keep the rule armed state
                    self._note_error(rule, "clear_error", exc)
                    result.suppressed.append(Suppressed(rule, "clear_error", str(exc)))
            elif not fired:
                rule.armed = True
            if d.rearm_on_change:
                for name in d.rearm_on_change:
                    if name not in rule._rearm_seen:
                        rule._rearm_seen[name] = data.get(name)
                    elif rule._rearm_seen[name] != data.get(name):
                        rule._rearm_seen[name] = data.get(name)
                        rule.armed = True
            if blocked is not None and rule.should_log_suppression(snapshot, blocked):
                inputs = {
                    name: _jsonable(ns.get(name))
                    for name in dict.fromkeys(ns.accessed)
                    if name in snap_attrs
                }
                result.suppressed.append(Suppressed(rule, blocked, inputs=inputs))
            if not (fired and rule.armed):
                continue
            try:
                outcome_score, obvious, provisional_silent = rule.extras(ns)
            except Exception as exc:  # noqa: BLE001 - optional extras fall back to defaults
                self._note_error(rule, "extras_error", exc)
                outcome_score, obvious, provisional_silent = None, False, False
            if obvious:
                if rule.obvious_noted:
                    continue
                rule.obvious_noted = True
                repeat = 1
            else:
                rule.obvious_noted = False
                rule.armed = False
                if d.max_per_stint is not None and rule.fires_this_stint >= d.max_per_stint:
                    result.suppressed.append(Suppressed(rule, "max_per_stint"))
                    continue
                repeat = rule.phrases.trigger(snapshot.now)
            severity = 0
            for i, pred in enumerate(rule.severity, start=1):
                try:
                    if pred(ns):
                        severity = i
                        break
                except Exception as exc:  # noqa: BLE001 - broken severity falls back to the prior tier
                    self._note_error(rule, "severity_error", exc)
                    continue
            if obvious:
                pool = rule.phrases.pool(repeat, severity)[1]
                template = pool[0] if pool else ""
            else:
                template = rule.phrases.pick(repeat, severity)
            tier_priority = d.severity[severity - 1].priority if severity else None
            priority = tier_priority or d.priority
            try:
                text = template.format_map(_WithRepeat(ns, repeat, quantize=True))
            except Exception as exc:  # noqa: BLE001 - broken templates use their source text
                self._note_error(rule, "format_error", exc)
                text = template
            brief = ""
            if d.brief:
                try:
                    brief = d.brief.format_map(_WithRepeat(ns, repeat, quantize=False))
                except Exception as exc:  # noqa: BLE001 - broken briefs use their source text
                    self._note_error(rule, "brief_error", exc)
                    brief = d.brief
            inputs = {
                name: _jsonable(ns.get(name))
                for name in dict.fromkeys(ns.accessed)
                if name in snap_attrs
            }
            ns_kwargs = self._ns_kwargs()
            still_true, current, frozen = self._call_checks(rule, ns_kwargs, data)

            result.candidates.append(
                Candidate(
                    rule=rule,
                    text=text,
                    priority=priority,
                    tags=list(d.tags),
                    still_true=still_true,
                    inputs=inputs,
                    trigger_t=snapshot.now,
                    screen_only=d.screen_only,
                    current=current,
                    outcome_score=outcome_score,
                    obvious=obvious,
                    provisional_silent=provisional_silent,
                    brief=brief,
                    unchanged=frozen,
                )
            )
        return result
