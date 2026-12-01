"""Qualifying run plan: push again, cool, box, or push now (docs/17).

`RunTracker` follows the player's laps within a run (line crossings, hot vs
cool laps, per-lap mistakes); `run_plan` is the pure decision taken at each
line crossing of a hot lap."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

# Lap kinds within a run.
OUT = "out"
HOT = "hot"
COOL = "cool"


@dataclass(frozen=True, slots=True)
class HotLap:
    """Summary of one completed push lap."""

    lap_time_ms: int
    s1_ms: int
    s2_ms: int
    s3_ms: int
    ers_start_pct: float
    ers_end_pct: float
    lockups: int
    spins: int
    invalid: bool
    compound: int = 0


@dataclass(frozen=True, slots=True)
class Plan:
    plan: str  # "push" | "cool" | "box" | "push_now" | ""
    reason: str  # "ready" | "battery" | "tyres" | "safe" | "time" | "fuel" | "flag" | "invalid"


def run_plan(
    *,
    margin_ms: int,
    margin_kind: str,
    safe_margin_ms: int,
    ers_pct: float,
    ers_min_pct: float,
    hottest_c: float,
    tyre_hot_c: float,
    time_left_s: float,
    cool_lap_s: float,
    fuel_laps: float,
    fuel_push_laps: float = 2.0,
    fuel_cool_laps: float = 3.0,
) -> Plan:
    """Decision on crossing the line after a hot lap.

    Cooling needs time for a cool lap before the flag and fuel for cool + hot
    lap; pushing needs fuel for one hot lap (no in lap: the garage is a menu
    option). Outside the cut with no
    time or fuel to cool, keep pushing on whatever battery is left."""
    if time_left_s <= 0:
        return Plan("box", "flag")
    if margin_kind and margin_ms >= safe_margin_ms:
        return Plan("box", "safe")
    if fuel_laps < fuel_push_laps:
        return Plan("box", "fuel")
    need = "battery" if ers_pct < ers_min_pct else "tyres" if hottest_c >= tyre_hot_c else ""
    if not need:
        return Plan("push", "ready")
    if time_left_s < cool_lap_s:
        return Plan("push_now", "time")
    if fuel_laps < fuel_cool_laps:
        return Plan("push_now", "fuel")
    return Plan("cool", need)


def mistakes_text(
    lap: HotLap,
    best_s: tuple[int, int, int],
    *,
    sector_loss_call_ms: float = 100.0,
    theoretical_best_s: tuple[int, int, int] | None = None,
    mode: Mapping[str, object] | None = None,
) -> str:
    """Spoken summary of what went wrong on a hot lap, '' if it was clean."""
    parts: list[str] = []
    if lap.lockups:
        parts.append("a lock-up" if lap.lockups == 1 else f"{lap.lockups} lock-ups")
    if lap.spins:
        parts.append("a spin" if lap.spins == 1 else f"{lap.spins} spins")
    if lap.invalid:
        parts.append("lap invalid")
    if mode is not None:
        raw_loss = mode.get("sector_loss_call_ms", sector_loss_call_ms)
        loss_min_ms = (
            float(raw_loss) if isinstance(raw_loss, int | float) else float(sector_loss_call_ms)
        )
        use_theoretical = (
            mode.get("phrasing") == "directive"
            or mode.get("plan_pick") == "gain"
            or loss_min_ms < 100.0
        )
    else:
        loss_min_ms = float(sector_loss_call_ms)
        use_theoretical = loss_min_ms < 100.0
    if theoretical_best_s is not None and use_theoretical:
        ref_s = tuple(
            min((b for b in (best, theo) if b > 0), default=0)
            for best, theo in zip(best_s, theoretical_best_s, strict=True)
        )
    elif theoretical_best_s is not None:
        ref_s = tuple(
            best if best > 0 else theo
            for best, theo in zip(best_s, theoretical_best_s, strict=True)
        )
    else:
        ref_s = best_s
    mine_s = (lap.s1_ms, lap.s2_ms, lap.s3_ms)
    lost = [
        (mine - best, i + 1)
        for i, (mine, best) in enumerate(zip(mine_s, ref_s, strict=True))
        if mine > 0 and best > 0
    ]
    if lost:
        worst_ms, sector = max(lost)
        if worst_ms > 0 and worst_ms >= loss_min_ms:
            # Finite spoken vocabulary (pitwall voice warm): sub-half-second
            # losses share one phrase, larger ones land on a 0.5 s grid.
            if worst_ms < 500:
                amount = "under half a second"
            else:
                amount = f"{round(worst_ms / 500) / 2:.1f}".removesuffix(".0")
            parts.append(f"{amount} lost in sector {sector} to your best")
    return ", ".join(parts)


def run_plan_why(
    reason: str,
    *,
    ers_pct: float,
    hot_wheel: str,
    hot_temp_c: float,
    minutes_left: float,
) -> str:
    """The 'why' stem of a run-plan call ("Battery's 40", "You're safe").
    Percent and temp land on a 5-step grid so the spoken set stays finite
    (pitwall voice warm); "" for reasons with nothing to explain."""
    if reason == "battery":
        return f"Battery's {round(ers_pct / 5) * 5:.0f}"
    if reason == "tyres":
        return f"{hot_wheel}'s at {round(hot_temp_c / 5) * 5:.0f}"
    if reason == "time":
        if 5.0 <= minutes_left <= 60.0:
            minutes_left = round(minutes_left / 5) * 5
        return f"{minutes_left:.0f} minutes left"
    if reason == "fuel":
        return "No fuel for another lap"
    if reason == "flag":
        return "That's the flag"
    if reason == "invalid":
        return "Next lap's gone too, track limits"
    if reason == "safe":
        return "You're safe"
    return ""


def cool_tyre_hint_text(
    temps: Sequence[float],
    low_c: float,
    high_c: float,
    wheel_names: Sequence[str],
) -> str:
    """Cool-lap tyre guidance from inner temps (RL, RR, FL, FR order).
    Temps land on a 5-degree grid before comparing and rendering, so the
    spoken set stays finite (pitwall voice warm)."""
    grid = tuple(round(t / 5) * 5 if math.isfinite(t) else t for t in temps)
    if not all(math.isfinite(t) for t in grid):
        return ""
    hot_i = max(range(4), key=lambda i: grid[i])
    if grid[hot_i] > high_c:
        return f"{wheel_names[hot_i]} {grid[hot_i]:.0f}, off the kerbs"
    if min(grid) < low_c:
        cold_i = min(range(4), key=lambda i: grid[i])
        return f"{wheel_names[cold_i]} {grid[cold_i]:.0f}, keep heat in it"
    fronts = round((grid[2] + grid[3]) / 10) * 5
    rears = round((grid[0] + grid[1]) / 10) * 5
    return f"tyres in the window, fronts {fronts:.0f}, rears {rears:.0f}"


class RunTracker:
    """Line crossings and lap kinds during a qualifying run.

    The game keeps `driver_status` on flying lap across consecutive laps, so
    cool laps are tracked here: a lap starts as the plan says, and the sector
    1 time overrides it (slower than best by `cool_pace_pct` = cool)."""

    __slots__ = (
        "kind",
        "crossings",
        "last_hot",
        "plan",
        "_prev_lap_ms",
        "_prev_sector",
        "_s1",
        "_s2",
        "_ers_start",
        "_lockups0",
        "_spins0",
        "_invalid",
        "cool_start_t",
        "next_lap_invalid",
        "cool_held",
        "_throttle_samples",
        "_full_throttle_samples",
    )

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.kind = ""
        self.crossings = 0
        self.last_hot: HotLap | None = None
        self.plan = Plan("", "")
        self._prev_lap_ms: int | None = None
        self._prev_sector = 0
        self._s1 = self._s2 = 0
        self._ers_start = 0.0
        self._lockups0 = self._spins0 = 0
        self._invalid = False
        self.cool_start_t = 0.0
        self.next_lap_invalid = False
        self.cool_held = False
        self._throttle_samples = 0
        self._full_throttle_samples = 0

    def note_rewind(self) -> None:
        self._prev_lap_ms = None

    def _start_lap(self, t: float, kind: str, ers: float, lockups: int, spins: int) -> None:
        self.kind = kind
        self._s1 = self._s2 = 0
        self._ers_start = ers
        self._lockups0 = lockups
        self._spins0 = spins
        self._invalid = False
        self.cool_held = False
        self._throttle_samples = 0
        self._full_throttle_samples = 0
        if kind == COOL:
            self.cool_start_t = t

    @property
    def full_throttle_share(self) -> float:
        if not self._throttle_samples:
            return 0.0
        return self._full_throttle_samples / self._throttle_samples

    def _sample_throttle(self, sector: int, lap_distance: float, throttle: float) -> None:
        if sector == 0 and lap_distance > 0:
            self._throttle_samples += 1
            if throttle >= 0.9:
                self._full_throttle_samples += 1

    def confirm_push(self) -> None:
        if self.kind == COOL:
            self.kind = HOT
            self.plan = Plan("push", "driver")

    def hold_cool(self) -> None:
        if self.kind == COOL:
            self.cool_held = True

    def update(
        self,
        *,
        t: float,
        phase: str,
        lap_time_ms: int,
        lap_distance: float,
        sector: int,
        sector1_ms: int,
        sector2_ms: int,
        invalid: bool,
        ers_pct: float,
        lockups: int,
        spins: int,
        best_s1_ms: int,
        cool_pace_pct: float,
        decide: Callable[[], Plan],
        extend_cool: bool = False,
        throttle: float = 0.0,
        fuel_short: bool = False,
        fuel_cool_short: bool = False,
        compound: int = 0,
    ) -> HotLap | None:
        """Feed one Lap Data tick and return any completed HotLap.

        `decide` plans after a hot lap; `extend_cool` keeps a cool plan.
        Short fuel boxes after a cool lap or invalid start.
        """
        prev_ms, self._prev_lap_ms = self._prev_lap_ms, lap_time_ms
        prev_sector, self._prev_sector = self._prev_sector, sector
        if phase == "out_lap":
            if self.kind != OUT:
                self.kind = OUT
                self.plan = Plan("", "")
            return None
        if phase != "flying":
            if self.kind:
                self.kind = ""
                self.plan = Plan("", "")
            return None
        if self.kind in ("", OUT):
            self._start_lap(t, HOT, ers_pct, lockups, spins)
            self._invalid = invalid
            self.crossings += 1
            self._sample_throttle(sector, lap_distance, throttle)
            return None
        crossed = prev_ms is not None and lap_time_ms + 5000 < prev_ms and lap_distance < 500
        if not crossed:
            self._invalid |= invalid
        if crossed:
            assert prev_ms is not None
            done: HotLap | None = None
            self.crossings += 1
            # A flag set on the first tick of the new lap deletes that lap, whether
            # it carried over the line or first appeared here. The completed lap
            # keeps its own state (_invalid), so a flag that first appears on this
            # tick never invalidates the lap just finished.
            starts_invalid = invalid
            if self.kind == HOT:
                done = HotLap(
                    lap_time_ms=prev_ms,
                    s1_ms=self._s1,
                    s2_ms=self._s2,
                    s3_ms=max(0, prev_ms - self._s1 - self._s2) if self._s1 and self._s2 else 0,
                    ers_start_pct=self._ers_start,
                    ers_end_pct=ers_pct,
                    lockups=lockups - self._lockups0,
                    spins=spins - self._spins0,
                    invalid=self._invalid,
                    compound=compound,
                )
                self.last_hot = done
                self.plan = decide()
            elif fuel_short:
                self.plan = Plan("box", "fuel")
            elif not (self.kind == COOL and extend_cool):
                self.plan = Plan("", "")
            if starts_invalid and self.plan.plan != "box":
                self.plan = Plan("box", "fuel") if fuel_cool_short else Plan("cool", "invalid")
            self._start_lap(t, COOL if self.plan.plan == "cool" else HOT, ers_pct, lockups, spins)
            self._invalid = invalid
            self.next_lap_invalid = starts_invalid
            self._sample_throttle(sector, lap_distance, throttle)
            return done
        if sector == 1 and prev_sector == 0 and sector1_ms > 0:
            self._s1 = sector1_ms
            if best_s1_ms > 0:
                slow = sector1_ms > best_s1_ms * (1 + cool_pace_pct / 100)
                new = COOL if slow else HOT
                if self.cool_held and self.kind == COOL and new == HOT:
                    new = COOL
                if new != self.kind:
                    self.kind = new
                    if new == COOL:
                        self.cool_start_t = t
        elif sector == 2 and prev_sector == 1 and sector2_ms > 0:
            self._s2 = sector2_ms
        self._sample_throttle(sector, lap_distance, throttle)
        return None
