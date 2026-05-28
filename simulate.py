"""Pricing simulator — pricing.md section4 (convergence dynamics).

Drives the surge controller (`surge.py`) against a continuous market
(`market.py`) so the section4.3 design knobs and the section4.4 oscillation
problem are observable end-to-end.

A Scenario bundles everything you need to run one experiment: an initial
market state, an inflow rate, a controller config, and how long to run.

We run a list of Scenarios and print each one as a per-tick table followed
by a summary line so you can compare controller behaviors head-to-head:

    peak         — the highest surge multiplier seen
    final        — the multiplier at the last tick
    served       — total rides matched across the run (efficiency metric)
    unserved     — demand still waiting at the end (>0 = supply-constrained)
    reversals    — number of times the multiplier changed direction (oscillation indicator)
"""

from dataclasses import dataclass, field

from market import Market
from surge import SurgeConfig, update_multiplier


@dataclass
class TickRecord:
    tick: int
    multiplier: float
    demand: float
    supply: float
    served: float


@dataclass
class Scenario:
    label: str
    initial_demand: float = 50.0
    initial_supply: float = 10.0
    inflow_per_tick: float = 0.0
    steps: int = 12
    cfg: SurgeConfig = field(default_factory=SurgeConfig)


def run(scenario: Scenario) -> list[TickRecord]:
    market = Market(scenario.initial_demand, scenario.initial_supply, scenario.inflow_per_tick)
    multiplier = 1.0
    records = [TickRecord(0, multiplier, market.demand, market.supply, 0.0)]
    for t in range(1, scenario.steps + 1):
        multiplier = update_multiplier(multiplier, market.demand, market.supply, scenario.cfg)
        result = market.tick(multiplier)
        records.append(TickRecord(t, multiplier, result.demand_after, result.supply_after, result.served))
    return records


def count_reversals(values: list[float]) -> int:
    """How many times a sequence changes direction (oscillation indicator)."""
    deltas = [b - a for a, b in zip(values, values[1:])]
    signs = [1 if d > 1e-6 else -1 if d < -1e-6 else 0 for d in deltas]
    nonzero = [s for s in signs if s != 0]
    return sum(1 for a, b in zip(nonzero, nonzero[1:]) if a != b)


def summarize(records: list[TickRecord]) -> dict:
    surges = [r.multiplier for r in records]
    return {
        "peak": max(surges),
        "final": surges[-1],
        "served": sum(r.served for r in records),
        "unserved": records[-1].demand,
        "reversals": count_reversals(surges),
    }


def print_run(scenario: Scenario) -> None:
    print(f"\n=== {scenario.label} ===")
    print(f"    inflow={scenario.inflow_per_tick}/tick  "
          f"alpha={scenario.cfg.smoothing_alpha}  step_cap={scenario.cfg.step_cap}")
    records = run(scenario)
    print(f"{'tick':>4} | {'demand':>7} | {'supply':>7} | {'surge':>6} | {'served':>7}")
    print("-" * 50)
    for r in records:
        marker = "  (shock)" if r.tick == 0 else ""
        print(f"{r.tick:>4} | {r.demand:>7.1f} | {r.supply:>7.1f} | {r.multiplier:>5.2f}x | {r.served:>7.1f}{marker}")
    s = summarize(records)
    print(f"    peak={s['peak']:.2f}x  final={s['final']:.2f}x  "
          f"served={s['served']:.1f}  unserved={s['unserved']:.1f}  "
          f"reversals={s['reversals']}")


SCENARIOS = [
    Scenario(
        label="one-shot shock (no inflow)",
        inflow_per_tick=0.0,
        cfg=SurgeConfig(),
    ),
    Scenario(
        label="continuous market, default controller",
        inflow_per_tick=8.0,
        cfg=SurgeConfig(),
    ),
    Scenario(
        label="continuous market, aggressive controller",
        inflow_per_tick=8.0,
        cfg=SurgeConfig(smoothing_alpha=1.0, step_cap=2.0),
    ),
    Scenario(
        label="continuous market, sluggish controller",
        inflow_per_tick=8.0,
        cfg=SurgeConfig(smoothing_alpha=0.2, step_cap=0.1),
    ),
]


def main() -> None:
    for s in SCENARIOS:
        print_run(s)


if __name__ == "__main__":
    main()
