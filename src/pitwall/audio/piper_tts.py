"""Piper WAV renderer and voice management.

Voices are downloaded once into `speech.voices_dir` (`pitwall voice get`).
"""

from __future__ import annotations

import hashlib
import json
import logging
import string
import threading
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import yaml

from pitwall.audio.wav_speaker import (
    CACHE_SIZE as CACHE_SIZE,
)
from pitwall.audio.wav_speaker import (
    RENDER_VERSION,
    Player,
    Synth,
    WarmProcess,
    WavSpeaker,
    default_warm_workers,
    pad_speech,
    prepare_speech_text,
)
from pitwall.audio.wav_speaker import (
    NullPlayer as NullPlayer,
)
from pitwall.audio.wav_speaker import (
    WinsoundPlayer as WinsoundPlayer,
)
from pitwall.audio.wav_speaker import (
    default_player as default_player,
)
from pitwall.audio.wav_speaker import (
    radio_blip as radio_blip,
)
from pitwall.audio.wav_speaker import (
    to_wav as to_wav,
)
from pitwall.config.models import RuleDefModel, SpeechSettings
from pitwall.config.paths import storage_path

if TYPE_CHECKING:
    from pitwall.rules import spoken

SUGGESTED_VOICES = (
    "en_GB-northern_english_male-medium",
    "en_GB-alan-medium",
    "en_US-ryan-high",
    "en_US-lessac-medium",
)
PIPER_NOISE_SCALE = 0.667  # Piper's default phoneme noise; scaled per tone
log = logging.getLogger(__name__)


def voice_path(settings: SpeechSettings, name: str | None = None) -> Path:
    return storage_path(settings.voices_dir) / f"{name or settings.piper_voice}.onnx"


def installed_voices(settings: SpeechSettings) -> list[str]:
    d = storage_path(settings.voices_dir)
    if not d.is_dir():
        return []
    return sorted(p.stem for p in d.glob("*.onnx") if p.with_suffix(".onnx.json").exists())


def download_voice(settings: SpeechSettings, name: str) -> Path:
    from piper.download_voices import download_voice as _download

    d = storage_path(settings.voices_dir)
    d.mkdir(parents=True, exist_ok=True)
    _download(name, d)
    return voice_path(settings, name)


def make_piper_synth(settings: SpeechSettings) -> Synth:
    """Load the configured Piper voice; return text -> (wav bytes, seconds)."""
    return make_piper_tone_synths(settings)[2]


def make_piper_tone_synths(
    settings: SpeechSettings, *, ort_threads: int | None = None
) -> dict[int, Synth]:
    """One synth per call priority, sharing a single loaded voice.

    P1 is the urgent read (quicker, more pitch/energy variation), P3 the calm
    one (a touch slower and flatter), P2 the voice's normal delivery."""
    from piper import PiperVoice, SynthesisConfig

    path = voice_path(settings)
    if not path.exists():
        raise FileNotFoundError(
            f"Piper voice {settings.piper_voice} not found in {storage_path(settings.voices_dir)}/ "
            f"(run: pitwall voice get {settings.piper_voice})"
        )
    voice = PiperVoice.load(path)
    if ort_threads is not None:
        import onnxruntime  # type: ignore[import-untyped]

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = ort_threads
        options.inter_op_num_threads = 1
        voice.session = onnxruntime.InferenceSession(
            str(path), sess_options=options, providers=["CPUExecutionProvider"]
        )
    rate = max(-10, min(10, settings.rate))
    base_length = (1.0 - 0.04 * rate) / max(0.5, min(2.0, settings.piper_speed))
    volume = max(0, min(100, settings.volume)) / 100.0
    sample_rate = voice.config.sample_rate
    tones = {
        1: (settings.tone_urgent_speed, settings.tone_urgent_expression),
        2: (1.0, 1.0),
        3: (settings.tone_calm_speed, settings.tone_calm_expression),
    }

    def make(speed: float, expression: float) -> Synth:
        cfg = SynthesisConfig(
            length_scale=base_length / max(0.5, min(2.0, speed)),
            noise_scale=PIPER_NOISE_SCALE * max(0.0, min(2.0, expression)),
            volume=volume,
        )

        def synth(text: str) -> tuple[bytes, float]:
            spoken = prepare_speech_text(text)
            parts = [c.audio_float_array for c in voice.synthesize(spoken, syn_config=cfg)]
            raw = np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)
            samples = pad_speech(raw, sample_rate, radio_click=settings.radio_click)
            return to_wav(samples, sample_rate), len(samples) / sample_rate

        return synth

    return {prio: make(speed, expr) for prio, (speed, expr) in tones.items()}


_WARM_TONES: dict[int, Synth] | None = None


def _warm_init(settings: SpeechSettings) -> None:
    """ProcessPoolExecutor initializer: load the Piper voice once per worker."""
    global _WARM_TONES
    _WARM_TONES = make_piper_tone_synths(settings, ort_threads=1)


def _warm_render(task: tuple[str, int]) -> tuple[bytes, float]:
    text, priority = task
    tones = _WARM_TONES
    if tones is None:
        raise RuntimeError("piper warm worker has no loaded voice")
    return tones.get(priority, tones[2])(text)


class PiperRenderer:
    per_priority = True

    def __init__(
        self,
        tones: dict[int, Synth],
        synth: Synth,
        label: str,
        cache_identity: str,
        *,
        warm_workers: int | None = None,
        warm_process: WarmProcess | None = None,
    ) -> None:
        self.tones = tones
        self.synth = synth
        self.label = label
        self.cache_identity = cache_identity
        self.warm_parallelism = "process" if warm_process is not None else None
        self.warm_workers = warm_workers if warm_workers is not None else default_warm_workers()
        self.warm_process = warm_process

    def render(self, text: str, priority: int, *, background: bool = False) -> tuple[bytes, float]:
        return self.tones.get(priority, self.synth)(text)


def lazy_piper_tones(
    settings: SpeechSettings,
) -> Callable[[str, int], tuple[bytes, float] | None]:
    """Provisional audio from Piper, loaded on first use. Returns None when Piper is unavailable."""
    lock = threading.Lock()
    tones: dict[int, Synth] | None = None
    failed = False

    def provisional(text: str, priority: int) -> tuple[bytes, float] | None:
        nonlocal tones, failed
        with lock:
            if tones is None and not failed:
                try:
                    tones = make_piper_tone_synths(settings)
                except Exception as exc:  # noqa: BLE001 - report the missing voice once
                    failed = True
                    log.warning("Piper provisional audio unavailable: %s", exc)
            loaded = tones
        if loaded is None:
            return None
        return loaded.get(priority, loaded[2])(text)

    return provisional


def make_piper_speaker(settings: SpeechSettings, player: Player | None = None) -> WavSpeaker:
    tones = make_piper_tone_synths(settings)
    model = voice_path(settings)
    identity = hashlib.sha256(
        json.dumps(
            {
                "render_version": RENDER_VERSION,
                "settings": settings.model_dump(mode="json"),
                "model_size": model.stat().st_size,
                "model_mtime_ns": model.stat().st_mtime_ns,
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    label = f"piper ({settings.piper_voice})"
    renderer = PiperRenderer(
        tones,
        tones[2],
        label,
        identity,
        warm_workers=settings.warm_workers,
        warm_process=WarmProcess(_warm_init, (settings,), _warm_render),
    )
    return WavSpeaker(
        renderer,
        player or default_player(),
        cache_dir=storage_path(settings.voices_dir) / ".phrases",
        render_timeout_s=settings.render_timeout_s,
    )


_FORMATTER = string.Formatter()


def _template_cap(priority: int, *, is_race: bool) -> int:
    if not is_race:
        return 25
    return {1: 100, 2: 70, 3: 30}.get(priority, 30)


def common_phrases(
    limit: int = 150,
    extra: Iterable[tuple[str, int]] = (),
    *,
    vocab: spoken.Vocab | None = None,
    stats: dict[str, Any] | None = None,
    rule_counts: Mapping[str, int] | None = None,
) -> list[tuple[str, int]]:
    """Rule say/reply templates expanded over the spoken slot domains.

    All fixed (no-slot) templates are kept; parameterized pools warm only
    their primary (first) parameterized template to avoid paraphrase
    multiplication. Expanded phrases are ranked by `rule_counts` (most-fired
    first), race applicability, priority, and compact template size.

    `stats`, when a dict is passed, is filled with coverage info: per-rule
    expanded/skipped template counts (skipped split into `missing_domain` and
    `over_cap`), per-slot `templates`/`allowed`/`blocked` counts, plus the
    `phrases` total before truncation and how many the `limit` cut."""
    from pitwall.audio.speaker import REJOIN_OPENER, STARTUP_LINES, STARTUP_PRIORITY
    from pitwall.rules import spoken

    vocab = vocab if vocab is not None else spoken.make_vocab()

    root = Path(__file__).resolve().parents[1] / "config" / "defaults" / "rules"
    fixed: set[tuple[str, int]] = set()
    expanded_ranks: dict[tuple[str, int], tuple[int, int, int, int, int, str]] = {}
    rule_stats: dict[str, dict[str, int]] = {}
    slot_stats: dict[str, dict[str, int]] = {}
    domains: dict[tuple[str, str], tuple[str, ...] | None] = {}

    def slot_domain(name: str, spec: str) -> tuple[str, ...] | None:
        key = (name, spec)
        if key not in domains:
            domains[key] = spoken.domain(name, spec, vocab)
        return domains[key]

    def add(
        text: str,
        priority: int,
        rule_id: str = "",
        *,
        is_race: bool = True,
        when: str = "",
    ) -> None:
        if not text:
            return
        names = {
            name
            for _literal, name, _spec, _conversion in _FORMATTER.parse(text)
            if name is not None
        }
        if stats is not None and rule_id:
            counters = rule_stats[rule_id]
            counters["templates"] += 1
            for name in names:
                slot = slot_stats.setdefault(name, {"templates": 0, "allowed": 0, "blocked": 0})
                slot["templates"] += 1
        if not names:
            expanded = [(text, priority)]
        else:
            bounds = dict(spoken.extract_bounds(when, vocab.thresholds)) if when else {}
            if rule_id == "out_lap_s3_tyres_ready":
                cold_lo = float(vocab.thresholds.get("tyre_inner_cold_c", 80.0))
                hot_hi = float(vocab.thresholds.get("tyre_inner_hot_c", 110.0)) + 10.0
                window = ((">=", cold_lo), ("<=", hot_hi))
                bounds["tyre_inner_front_c"] = window
                bounds["tyre_inner_rear_c"] = window
            expanded = spoken.expand(
                text,
                priority,
                vocab,
                cap=_template_cap(priority, is_race=is_race),
                bounds=bounds or None,
                when=when,
            )
        if not names:
            fixed.update(phrase for phrase in expanded if phrase[0])
        else:
            count = (rule_counts or {}).get(rule_id, 0) if rule_id else 0
            base_rank = (
                0 if count > 0 else 1,
                -count,
                0 if is_race else 1,
                priority,
                len(expanded),
            )
            for phrase in expanded:
                if not phrase[0]:
                    continue
                phrase_rank = (*base_rank, phrase[0])
                prev = expanded_ranks.get(phrase)
                if prev is None or phrase_rank < prev:
                    expanded_ranks[phrase] = phrase_rank
        if stats is None or not rule_id:
            return
        counters = rule_stats[rule_id]
        if expanded:
            counters["expanded"] += 1
            for name in names:
                slot_stats[name]["allowed"] += 1
            return
        counters["skipped"] += 1
        blocked = {
            name
            for _literal, name, spec, conversion in _FORMATTER.parse(text)
            if name is not None
            and (
                conversion is not None
                or (spec is not None and "{" in spec)
                or not slot_domain(name, spec or "")
            )
        }
        if blocked:
            counters["missing_domain"] += 1
            for name in blocked:
                slot_stats[name]["blocked"] += 1
        else:
            counters["over_cap"] += 1

    def add_pool(
        pool: Iterable[str],
        priority: int,
        rule_id: str = "",
        *,
        is_race: bool = True,
        when: str = "",
    ) -> None:
        taken_param = False
        for text in pool:
            if not text:
                continue
            has_slots = any(
                name is not None for _literal, name, _spec, _conversion in _FORMATTER.parse(text)
            )
            if has_slots:
                if taken_param:
                    continue
                taken_param = True
            add(text, priority, rule_id, is_race=is_race, when=when)

    for path in sorted(root.glob("*.yaml")):
        for rule in yaml.safe_load(path.read_text(encoding="utf-8")).get("rules", []):
            definition = RuleDefModel.model_validate(rule)
            priority = definition.priority
            is_race = not definition.sessions or "race" in definition.sessions
            rule_when = definition.when or ""
            if stats is not None:
                rule_stats[definition.id] = {
                    "templates": 0,
                    "expanded": 0,
                    "skipped": 0,
                    "missing_domain": 0,
                    "over_cap": 0,
                }
            add_pool(
                definition.say_pool(),
                priority,
                definition.id,
                is_race=is_race,
                when=rule_when,
            )
            for escalation in definition.escalate:
                add_pool(escalation.say, priority, definition.id, is_race=is_race, when=rule_when)
            add_pool(definition.say_many, priority, definition.id, is_race=is_race, when=rule_when)
            for severity in definition.severity:
                sev_when = f"({rule_when}) and ({severity.when})" if rule_when else severity.when
                add_pool(
                    severity.say,
                    severity.priority or priority,
                    definition.id,
                    is_race=is_race,
                    when=sev_when,
                )
            for reply in (definition.on_ack, definition.on_neg):
                replies = [reply] if isinstance(reply, str) else reply
                add_pool(replies, 1, definition.id, is_race=is_race, when=rule_when)

    add(REJOIN_OPENER, STARTUP_PRIORITY)
    for text, extra_priority in extra:
        add(text, extra_priority)

    startup = [(text, STARTUP_PRIORITY) for _, text in STARTUP_LINES]
    startup_set = set(startup)
    fixed_ordered = sorted(fixed - startup_set, key=lambda item: (item[1], item[0]))
    seen = startup_set | fixed
    expanded_ordered = sorted(
        (phrase for phrase in expanded_ranks if phrase not in seen),
        key=lambda item: expanded_ranks[item],
    )
    ordered = startup + fixed_ordered + expanded_ordered
    if stats is not None:
        stats["templates"] = sum(c["templates"] for c in rule_stats.values())
        stats["expanded"] = sum(c["expanded"] for c in rule_stats.values())
        stats["skipped"] = sum(c["skipped"] for c in rule_stats.values())
        stats["missing_domain"] = sum(c["missing_domain"] for c in rule_stats.values())
        stats["over_cap"] = sum(c["over_cap"] for c in rule_stats.values())
        stats["phrases"] = len(ordered)
        stats["truncated"] = max(0, len(ordered) - max(0, limit))
        stats["rules"] = rule_stats
        stats["slots"] = slot_stats
    return ordered[: max(0, limit)]
