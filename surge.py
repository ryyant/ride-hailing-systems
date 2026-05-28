"""Surge multiplier — pricing.md section1.2 and section4 (convergence dynamics).

Implements the three design knobs from section4.3:
  - step_cap        — max Δmultiplier per cycle (gradient-descent-style learning rate)
  - smoothing_alpha — EMA weight on the new reading vs. recent history
  - update frequency is the caller's concern: call update_multiplier() once per tick

Without step_cap and smoothing, ratio-based surge oscillates (section4.4).
"""

from dataclasses import dataclass


@dataclass
class SurgeConfig:
    floor: float = 1.0
    ceiling: float = 5.0
    step_cap: float = 0.3
    smoothing_alpha: float = 0.5


def target_multiplier(demand: float, supply: float, ceiling: float = 5.0) -> float:
    """Raw demand/supply ratio — the section1.2 'simple form'. Never goes below 1.0×."""
    if supply <= 0:
        return ceiling
    return max(1.0, demand / supply)


def update_multiplier(
    current: float,
    demand: float,
    supply: float,
    cfg: SurgeConfig = SurgeConfig(),
) -> float:
    """One tick of the surge controller: EMA smooth → step-cap → bound."""
    raw = target_multiplier(demand, supply, cfg.ceiling)
    smoothed = cfg.smoothing_alpha * raw + (1 - cfg.smoothing_alpha) * current

    delta = smoothed - current
    if delta > cfg.step_cap:
        smoothed = current + cfg.step_cap
    elif delta < -cfg.step_cap:
        smoothed = current - cfg.step_cap

    return max(cfg.floor, min(cfg.ceiling, smoothed))
