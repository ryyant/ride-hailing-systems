"""Market state — pricing.md section 3.1 + 3.2.

A market tick now has three phases:
  1. New requests arrive (inflow_per_tick) — keeps the market alive. Without
     this, demand only decays and section 3.4 oscillation can't manifest.
  2. Riders & drivers react to the current surge multiplier.
  3. Matching consumes some demand (drivers serve riders, one-for-one this tick).

Idealizations to keep the model legible:
  - Supply represents *available* drivers; serving a ride doesn't remove them
    (driver finishes and is immediately available again).
  - Reaction is linear in (multiplier - 1.0). Crude but enough to feel the
    trade-offs in section 3.3.
"""

from dataclasses import dataclass


@dataclass
class TickResult:
    served: float
    demand_after: float
    supply_after: float


@dataclass
class Market:
    demand: float
    supply: float
    inflow_per_tick: float = 0.0

    def tick(
        self,
        multiplier: float,
        rider_sensitivity: float = 0.30,
        driver_attraction: float = 0.20,
    ) -> TickResult:
        # 1. new requests arrive
        self.demand += self.inflow_per_tick

        # 2. market reacts to current price
        excess = max(0.0, multiplier - 1.0)
        self.demand = max(0.0, self.demand * (1 - rider_sensitivity * excess))
        self.supply = self.supply * (1 + driver_attraction * excess)

        # 3. matching: each tick, drivers serve as many riders as they can
        served = min(self.demand, self.supply)
        self.demand -= served

        return TickResult(served=served, demand_after=self.demand, supply_after=self.supply)
