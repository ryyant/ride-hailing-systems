"""Base fare — pricing.md section1.1.

Deterministic foundation: distance + time only. Everything dynamic (surge,
predictive, personalized) multiplies on top of the value computed here.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FareConfig:
    base_fee: float = 2.50
    per_km: float = 1.20
    per_min: float = 0.30


def base_fare(distance_km: float, duration_min: float, cfg: FareConfig = FareConfig()) -> float:
    return cfg.base_fee + cfg.per_km * distance_km + cfg.per_min * duration_min
