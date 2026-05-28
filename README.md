# Ride Pricing Systems

Study notes on how ride-hailing platforms price rides — base fare, surge, predictive and personalized layers — plus a small Python simulation of the surge convergence dynamics.

The notes are the spec; the code makes the notes concrete. Pricing is the focus, but it only makes sense in context, so the broader platform (matching, ETA, demand forecasting, repositioning, feedback loop) is sketched in `system-context.md`.

## Contents

- [`system-context.md`](./system-context.md) — bird's-eye view of the ride-hailing system: background models, per-ride pipeline (steps 1–6), feedback loop.
- [`pricing.md`](./pricing.md) — pricing deep dive: layers (base → surge → predictive → personalized), the constrained optimization, convergence dynamics, oscillation, RL.
- [`competitors.md`](./competitors.md) — competitive intelligence: indirect signals, data sources, and how competitive bounds constrain (not replace) the pricing engine.
- [`flowchart.png`](./flowchart.png) — system flowchart embedded in `system-context.md`.
- `base_fare.py`, `surge.py`, `market.py`, `simulate.py` — Python simulation of the surge controller and convergence dynamics from `pricing.md §4`.

## Reading Order

Start with `system-context.md` for the big picture, then `pricing.md` for pricing-specific reasoning, then `competitors.md` for competitive intelligence.

## Running the Simulation

Stdlib only — no install step.

```bash
python3 simulate.py
```

Runs several scenarios (one-shot shock, continuous market, aggressive controller, sluggish controller) and prints per-tick demand, supply, surge multiplier, and rides served. The summary line at the end of each scenario reports `peak`, `final`, `served`, `unserved`, and `reversals` — the last being an oscillation indicator (see `pricing.md §4.4`).

## Stack

- Markdown notes
- Python 3 (stdlib only)
- PNG diagram
