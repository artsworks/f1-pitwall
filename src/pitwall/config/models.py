"""Settings model (pydantic v2). Layered: packaged defaults -> profile -> live
overrides, deep-merged, hash-stamped (docs/08)."""

from __future__ import annotations

import collections
import math
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from pitwall.net.profile import ProfileName


class ConnectionSettings(BaseModel):
    udp_host: str = "0.0.0.0"
    udp_port: int = 20777
    send_rate_hz: int = 30
    http_host: str = "0.0.0.0"
    http_port: int = 8000
    require_pin: bool = True
    pin_trust_localhost: bool = True
    https_cert: str = ""
    https_key: str = ""
    shutdown_timeout_s: int = 3


class RecordingSettings(BaseModel):
    enabled: bool = True
    directory: str = "recordings"
    profile: ProfileName = "lite"
    compress_on_close: bool = True


class EngineSettings(BaseModel):
    tick_hz: int = 10
    ema_fast_s: float = 3.0
    ema_slow_s: float = 30.0
    straight_hold_s: float = 1.0  # full-throttle hold that counts as "on a straight"
    heartbeat_s: float = 5.0
    recovery_max_age_s: float = 300.0
    recovery_tail_s: float = 120.0
    watchdog: bool = True  # `pitwall start` = recorder/supervisor + engine child
    engine_port: int = 20787  # loopback port the supervisor forwards datagrams to
    watchdog_stall_s: float = 20.0
    watchdog_grace_s: float = 60.0
    watchdog_backoff_max_s: float = 10.0
    watchdog_reset_s: float = 60.0
    staleness_s: dict[str, float] = Field(
        default_factory=lambda: {
            "session": 2.0,
            "lap_data": 0.5,
            "car_telemetry": 0.5,
            "car_status": 0.5,
            "car_damage": 0.5,
            "motion_ex": 0.5,
            "participants": 15.0,
            "car_setups": 5.0,
            "session_history": 5.0,
            "tyre_sets": 5.0,
            "car_telemetry_2": 1.0,
        }
    )


class PolicySettings(BaseModel):
    verbosity: Literal["silent", "critical", "normal", "coach"] = "normal"
    deadlines_s: dict[int, float] = Field(default_factory=lambda: {1: 5.0, 2: 3.0, 3: 1.5})
    calls_per_lap: int | None = None  # None -> verbosity preset table
    min_gap_s: float = 3.0
    min_gap_defer_s: float = 10.0  # a call inside min_gap waits up to this long, else dropped
    max_call_age_s: float = 10.0  # drop a call this long after its trigger, replies and menu exempt
    dedupe_window_s: float = 20.0
    quiet: bool = False
    mute_until_lap: int = 0
    p3_straight_only: bool = True
    p3_straight_wait_s: float = 8.0  # extra deadline while a P3 call waits for a straight
    decision_near_s: float = 12.0
    outcome_tie_eps: float = 0.05
    resolved_window_s: float = 30.0
    focus_window_s: float = 10.0
    coherence_window_s: float = 15.0
    digest_battle_gap_s: float = 1.0
    digest_max_items: int = 3
    digest_tactical_gap_s: float = (
        2.0  # tactical lines join a digest only with every rival further than this
    )
    digest_prefixes: list[str] = Field(
        default_factory=lambda: [
            "Also: ",
            "Quick ones: ",
            "While it's quiet: ",
            "Couple of things: ",
        ]
    )


class UiSettings(BaseModel):
    state_hz: int = 5
    pages: list[str] = Field(default_factory=lambda: ["race", "car", "track"])
    auto_page: bool = False  # contextual page switching (race / track); driver press wins
    auto_page_battle_gap_s: float = 1.0  # rival ahead/behind inside this = battle page
    auto_page_call_hold_s: float = 8.0  # no auto switch this soon after a call went out


class ShortcutBinding(BaseModel):
    """A dedicated button that asks one menu item directly (docs/12)."""

    bit: int
    item: str  # menu item id


class MenuOpenActions(BaseModel):
    """What the page / mindset buttons do while the menu is open ("" = as usual)."""

    page: Literal["confirm", "close", ""] = ""
    mindset: Literal["confirm", "close", ""] = ""


class InputSettings(BaseModel):
    double_press_ms: int = 350
    long_press_ms: int = 2000
    bounce_ms: int = 60
    response_window_s: float = 6.0
    say_again: bool = True  # late single press re-speaks the last call
    say_again_window_s: float = 30.0
    spoken_replies: bool = False  # packaged settings.yaml turns this on
    ack_replies: list[str] = Field(default_factory=lambda: ["Copy.", "Copy that.", "Understood."])
    neg_replies: list[str] = Field(default_factory=lambda: ["Noted.", "Copy, noted."])
    bookmark_replies: list[str] = Field(default_factory=lambda: ["Marked."])
    quiet_minutes: float = 5.0
    udp_action_bit: int = 0x00100000
    long_press: Literal["bookmark", "silent"] = "bookmark"
    silent_toggle_bit: int = 0  # an unused UDP Action bit toggles radio silence
    silent_keeps_p1: bool = True
    mindset_toggle_bit: int = 0  # e.g. 0x01000000 = UDP Action 5; balanced <-> aggressive
    mindset_cycle: list[str] = Field(default_factory=lambda: ["balanced", "aggressive"])
    mindset_replies: dict[str, str] = Field(
        default_factory=lambda: {
            "balanced": "Copy, balanced.",
            "aggressive": "Copy, aggressive. Pushing.",
        }
    )
    page_cycle_bit: int = 0  # e.g. 0x00800000 = UDP Action 4; resets to the first page
    volume_cycle_bit: int = 0
    # Driver menu (docs/12): up/down open and scroll; Action 1 confirms while open.
    menu_up_bit: int = 0  # e.g. 0x00200000 = UDP Action 2
    menu_down_bit: int = 0  # e.g. 0x00400000 = UDP Action 3
    menu_close_bit: int = 0  # dedicated close button; closes without answering
    menu_open_actions: MenuOpenActions = Field(default_factory=MenuOpenActions)
    shortcuts: list[ShortcutBinding] = Field(default_factory=list)
    silent_on_replies: list[str] = Field(
        default_factory=lambda: [
            "Radio silent. Leave you to it.",
            "Copy, I'll leave you to it.",
            "Going silent. It's all yours.",
        ]
    )
    silent_off_replies: list[str] = Field(
        default_factory=lambda: [
            "Back with you. Feeding you info again.",
            "Radio's back on.",
            "Back on the radio.",
        ]
    )
    negative_mute_laps: int = 3

    @model_validator(mode="after")
    def _unique_bits(self) -> InputSettings:
        bits = {
            "udp_action_bit": self.udp_action_bit,
            "silent_toggle_bit": self.silent_toggle_bit,
            "mindset_toggle_bit": self.mindset_toggle_bit,
            "page_cycle_bit": self.page_cycle_bit,
            "volume_cycle_bit": self.volume_cycle_bit,
            "menu_up_bit": self.menu_up_bit,
            "menu_down_bit": self.menu_down_bit,
            "menu_close_bit": self.menu_close_bit,
        }
        items: set[str] = set()
        for i, sc in enumerate(self.shortcuts):
            if sc.item in items:
                raise ValueError(f"input.shortcuts: item {sc.item!r} bound twice")
            items.add(sc.item)
            bits[f"shortcuts[{i}]"] = sc.bit
        seen: dict[int, str] = {}
        for name, bit in bits.items():
            if not bit:
                continue
            if bit in seen:
                raise ValueError(f"input.{name} and input.{seen[bit]} share bit {bit:#010x}")
            seen[bit] = name
        return self


MenuAction = Literal["mindset", "silent", "page", "budget"]


def call_budget(value: Any) -> float | None:
    if value is None:
        return None
    if value == "unlimited":
        return math.inf
    if isinstance(value, int | float) and value < 0:
        raise ValueError("call budget cannot be negative")
    if value == math.inf:
        return math.inf
    budget = int(value)
    if budget < 0:
        raise ValueError("call budget cannot be negative")
    return budget


def _default_budget_steps() -> list[int | Literal["unlimited"]]:
    return [0, 15, "unlimited"]


class MenuItemModel(BaseModel):
    """One driver-menu entry (docs/12). `kind`:
    question -> answered from the snapshot by the `answer` handler (defaults to id);
    opinion  -> recorded (decision log + SQLite) and acknowledged from `replies`;
    action   -> runs `action` (mindset / silent / page / budget)."""

    id: str
    label: str  # shown on the overlay and spoken on scroll; keep it 2-3 words
    kind: Literal["question", "opinion", "action"] = "question"
    answer: str = ""
    action: MenuAction | None = None
    topic: str = ""  # opinions: items sharing a topic replace each other (e.g. "balance")
    # Rule-style expressions on the snapshot at menu open: hide unless
    # `show_when`, float to the top while `rank_when` (YAML order otherwise).
    show_when: str = ""
    rank_when: str = ""
    shortcut_only: bool = False
    related_rules: list[str] = Field(default_factory=list)
    # case -> reply templates (variants rotate). Opinions and actions use "default".
    replies: dict[str, list[str]] = Field(default_factory=dict)


class MenuSettings(BaseModel):
    enabled: bool = True
    timeout_s: float = 6.0  # idle seconds before the menu closes by itself
    speak_on_scroll: bool = True  # speak each item name as it is highlighted
    wrap: bool = True
    opinion_hold_laps: int = 5  # a balance opinion biases advice this many laps
    # "budget" action cycles the P2/P3 calls-per-lap limit through these (overrides mindset)
    budget_steps: list[int | Literal["unlimited"]] = Field(default_factory=_default_budget_steps)
    items: list[MenuItemModel] = Field(default_factory=list)

    @model_validator(mode="after")
    def _nonnegative_budget_steps(self) -> MenuSettings:
        if any(isinstance(step, int) and step < 0 for step in self.budget_steps):
            raise ValueError("menu.budget_steps cannot contain negative values")
        return self


class VoiceSettings(BaseModel):
    """Listen while the driver menu is open or after V; Action 1 keeps doc-12 gestures."""

    enabled: bool = False
    engine: Literal["sapi"] = "sapi"
    recognizer: str = ""  # SAPI recogniser token description substring; "" = first installed
    device: int = 0  # index into the SAPI audio inputs (`pitwall voice devices`)
    early_close_ms: int = 300  # SAPI CompleteResponseSpeed: silence after a full phrase
    close_silence_ms: int = 1000  # SAPI IncompleteResponseSpeed: silence after a partial one
    max_open_s: float = 6.0  # hard cap on an open channel
    key_max_open_s: float = 2.0  # cap for a V key open
    open_warn_s: float = 3.0  # dashboard turns amber after this with nothing recognised
    confidence_min: float = 0.7  # EngineConfidence below this is a miss
    priority: Literal["below_normal", "normal"] = "below_normal"
    affinity_mask: int = 0  # 0 = leave the OS default
    intents: dict[str, list[str]] = Field(default_factory=dict)  # intent -> phrases


class PersistenceSettings(BaseModel):
    enabled: bool = True
    path: str = "~/.pitwall/pitwall.sqlite"


class LearningSettings(BaseModel):
    auto_calibrate: bool = True  # maintain() refits priors, writes overlays, tunes cooldowns
    pack_dir: str = "learnings"
    pack_keep_days: int = 30


class SpeechSettings(BaseModel):
    enabled: bool = True
    engine: str = "auto"
    piper_voice: str = "en_GB-northern_english_male-medium"
    piper_speed: float = 1.3
    omnivoice_url: str = "http://127.0.0.1:8080"
    omnivoice_timeout_s: float = 2.5  # startup /v1/models health-check timeout
    # How long a cold (uncached) line waits for OmniVoice WAV before Piper provisional
    # audio plays. 0 restores instant Piper.
    omnivoice_wait_s: float = 5.0
    # max wait for one primary render before provisional audio or a drop; None or 0 = no limit
    render_timeout_s: float | None = Field(default=4.0, ge=0)
    kokoro_voice: str = "af_heart"
    kokoro_lang: str = "en-us"
    kokoro_speed: float = 1.0
    kokoro_device: Literal["auto", "cpu"] = "auto"
    kokoro_prosody: bool = True
    voices_dir: str = "voices"
    warm_phrases: int = 1450  # phrases pre-rendered by `pitwall voice warm`
    # Driver names pre-rendered into name slots; custom names stay cache misses.
    warm_drivers: list[str] = Field(
        default_factory=lambda: [
            "VERSTAPPEN",
            "SAINZ",
            "GASLY",
            "ALBON",
            "BOTTAS",
            "HAMILTON",
            "LECLERC",
            "STROLL",
            "LINDBLAD",
            "PIASTRI",
            "BORTOLETO",
            "NORRIS",
            "BEARMAN",
            "PÉREZ",
            "OCON",
            "HULKENBERG",
            "HADJAR",
            "LAWSON",
            "COLAPINTO",
            "ALONSO",
            "ANTONELLI",
            "RUSSELL",
        ]
    )
    # None -> engine default (half the cores; omnivoice at most 4)
    warm_workers: int | None = Field(default=None, ge=1)
    rate: int = 0
    volume: int = 100
    volume_steps: list[int] = Field(default_factory=lambda: [70, 40, 70, 100])

    @field_validator("volume_steps")
    @classmethod
    def _clamp_volume_steps(cls, steps: list[int]) -> list[int]:
        return [max(0, min(150, step)) for step in steps]

    radio_click: bool = True
    tone_urgent_speed: float = 1.1
    tone_urgent_expression: float = 1.2
    tone_calm_speed: float = 0.95
    tone_calm_expression: float = 0.85

    def volume_label(self, percent: int) -> str:
        steps = self.volume_steps
        if not steps:
            return "normal"
        if percent < steps[0]:
            return "low"
        if percent > steps[0]:
            return "max"
        return "normal"


class MindsetSettings(BaseModel):
    active: str = "balanced"


class EscalationModel(BaseModel):
    """Phrases used once a call has triggered `after` times inside the rule's repeat window."""

    after: int = Field(ge=2)
    say: list[str]


class SeverityModel(BaseModel):
    """Phrases (and optionally a more urgent priority) used while `when` holds;
    the first matching tier wins over the base `say` pool."""

    when: str
    say: list[str]
    priority: Literal[1, 2, 3] | None = None


class RuleDefModel(BaseModel):
    """Validated rule definition (rules.RuleDef mirrors this at runtime)."""

    id: str
    sessions: list[str] = Field(default_factory=list)
    priority: Literal[1, 2, 3]  # 1 critical, 2 tactical, 3 informational
    urgency: Literal["safety", "execution", "tactical", "info", "coaching"] | None = None
    urgency_by_priority: dict[
        Literal[1, 2, 3], Literal["safety", "execution", "tactical", "info", "coaching"]
    ] = Field(default_factory=dict)
    when: str  # trigger predicate over the snapshot, `th.*` and `mode.*`
    # Release predicate; a separate value from `when` gives hysteresis.
    clear_when: str | None = None
    # Revalidated just before speaking; deliberately looser than `when`.
    still_true: str | None = None
    # Snapshot fields frozen at trigger time: the queued call dies when one changes.
    unchanged: list[str] = Field(default_factory=list)
    # Snapshot fields whose change between evaluations re-arms the rule.
    rearm_on_change: list[str] = Field(default_factory=list)
    suppress_when: dict[str, str] = Field(default_factory=dict)  # log reason -> predicate
    retry_on_suppression: bool = False  # rearm after budget or focus suppression
    cooldown_s: float = 0.0  # min seconds between calls of this rule
    cooldown_group: str = ""  # rules sharing a group share one cooldown clock
    conflict_group: str = ""  # queued calls in one group: only the one still true is kept
    supersedes: list[str] = Field(default_factory=list)  # rule ids this call replaces in the queue
    # Rule ids that never speak alongside this call, declared on either rule. The higher
    # priority speaks, then the higher urgency class, then the newest call.
    contradicts: list[str] = Field(default_factory=list)
    decision_point: Literal["", "pit_entry", "line"] = ""
    outcome_score: str | None = None
    rotate_with: list[str] = Field(default_factory=list)
    resolved_by: list[str] = Field(default_factory=list)
    escalates: list[str] = Field(default_factory=list)
    flushes_queue: bool = False
    obvious_when: str | None = None
    provisional: bool = False
    worst_case_urgent: bool = False
    worst_case_when: str | None = None
    location_ref: bool = False
    say_many: list[str] = Field(default_factory=list)
    brief: str = ""
    max_per_stint: int | None = None  # cap on calls of this rule per tyre stint
    min_lap: int = 0  # no call before this lap
    requires: list[str] = Field(default_factory=list)  # packets that must be fresh, else skip
    # Phrasing template, or variants rotated without repeats (the first call uses the first).
    say: str | list[str] = ""
    # Other say pools once the call triggered N times within repeat_window_s; `{repeat}`
    # in a phrase is the count (ADR 0008).
    escalate: list[EscalationModel] = Field(default_factory=list)
    severity: list[SeverityModel] = Field(default_factory=list)
    repeat_window_s: float = 600.0  # window that counts repeats for `escalate`
    screen_only: bool = False  # shown on the dashboard, never spoken
    tags: list[str] = Field(default_factory=list)
    # Spoken reply when the driver acks / negs this call; generic replies if empty.
    on_ack: str | list[str] = ""
    on_neg: str | list[str] = ""
    response_window_s: float | None = None  # overrides input.response_window_s
    no_response: Literal["", "ack", "neg"] = ""

    def urgency_class(self, priority: int | None = None) -> str:
        priority = priority or self.priority
        if priority in self.urgency_by_priority:
            return self.urgency_by_priority[priority]
        if self.urgency is not None:
            return self.urgency
        return {1: "execution", 2: "tactical", 3: "info"}[priority]

    def say_pool(self) -> list[str]:
        if isinstance(self.say, str):
            return [self.say] if self.say else []
        return list(self.say)


class TrackOverlay(BaseModel):
    """Per-track overlay (docs/18): cold-start priors + threshold overrides.
    Packaged at config/defaults/tracks/<id>.yaml; ~/.pitwall/tracks wins."""

    track_id: int
    name: str = ""
    pit_loss_s: dict[str, float] = Field(default_factory=dict)  # green/vsc/sc
    pit_exit_m: float = 0.0
    pit_entry_m: float = 0.0
    fuel_kg_per_lap: float = 0.0
    deg_ms_per_lap: dict[int, float] = Field(default_factory=dict)  # actual compound -> ms
    deg_race_laps: int = 0  # race laps the deg values were measured at; 0 = full distance
    base_pace_ms: int = 0  # 0 = unknown
    thresholds: dict[str, float | dict[int, float]] = Field(default_factory=dict)


class Settings(BaseModel):
    connection: ConnectionSettings = Field(default_factory=ConnectionSettings)
    recording: RecordingSettings = Field(default_factory=RecordingSettings)
    engine: EngineSettings = Field(default_factory=EngineSettings)
    policy: PolicySettings = Field(default_factory=PolicySettings)
    speech: SpeechSettings = Field(default_factory=SpeechSettings)
    ui: UiSettings = Field(default_factory=UiSettings)
    input: InputSettings = Field(default_factory=InputSettings)
    menu: MenuSettings = Field(default_factory=MenuSettings)
    persistence: PersistenceSettings = Field(default_factory=PersistenceSettings)
    learning: LearningSettings = Field(default_factory=LearningSettings)
    voice: VoiceSettings = Field(default_factory=VoiceSettings)
    mindset: MindsetSettings = Field(default_factory=MindsetSettings)
    thresholds: dict[str, float | dict[int, int] | dict[int, float]] = Field(default_factory=dict)
    setup_rules: dict[str, Any] = Field(default_factory=dict)
    track: TrackOverlay | None = None
    mindsets: dict[str, dict[str, Any]] = Field(default_factory=dict)
    rules: list[RuleDefModel] = Field(default_factory=list)

    @model_validator(mode="after")
    def _known_supersedes(self) -> Settings:
        rule_ids = {rule.id for rule in self.rules}
        for rule in self.rules:
            for field_name in (
                "supersedes",
                "contradicts",
                "rotate_with",
                "resolved_by",
                "escalates",
            ):
                for referenced_id in getattr(rule, field_name):
                    if referenced_id not in rule_ids:
                        raise ValueError(
                            f"rule {rule.id!r} references unknown rule {referenced_id!r} "
                            f"in {field_name}"
                        )
        direct = {rule.id: list(rule.supersedes) for rule in self.rules}
        for rule in self.rules:
            expanded: list[str] = []
            seen = {rule.id}
            queue = collections.deque(direct[rule.id])
            while queue:
                target = queue.popleft()
                if target in seen:
                    continue
                seen.add(target)
                expanded.append(target)
                queue.extend(direct.get(target, ()))
            rule.supersedes = expanded
        return self

    @model_validator(mode="after")
    def _pressure_sizes(self) -> Settings:
        medium = self.thresholds.get("pressure_size_medium_c", 3.0)
        large = self.thresholds.get("pressure_size_large_c", 6.0)
        if not isinstance(large, int | float) or large <= 0:
            raise ValueError(f"thresholds.pressure_size_large_c must be > 0, got {large!r}")
        if not isinstance(medium, int | float) or not 0 <= medium <= large:
            raise ValueError(
                "thresholds.pressure_size_medium_c must be between 0 and "
                f"pressure_size_large_c ({large}), got {medium!r}"
            )
        return self

    def resolved_mindset(self) -> dict[str, Any]:
        """Active mindset vector with `inherits` resolution."""
        return resolve_mindset(self.mindsets, self.mindset.active)


def resolve_mindset(mindsets: dict[str, dict[str, Any]], name: str) -> dict[str, Any]:
    entry = dict(mindsets.get(name, {}))
    parent = entry.pop("inherits", None)
    if parent:
        base = resolve_mindset(mindsets, str(parent))
        base.update(entry)
        return base
    return entry
