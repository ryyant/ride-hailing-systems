# Ride-Hailing Systems

Study notes on ride-hailing system design — how pricing, matching, ETA, demand forecasting, and repositioning fit together end-to-end.

## Contents

- [`system-overview.md`](./system-overview.md) — bird's-eye view of the full system: background layer, per-ride pipeline (steps 1–6), feedback loop.
- [`pricing/pricing.md`](./pricing/pricing.md) — deep dive on pricing: layers (base → surge → predictive → personalized), convergence dynamics, oscillation, RL.
- [`pricing/competitors.md`](./pricing/competitors.md) — competitor pricing intelligence: indirect signals, data sources, and how competitive bounds constrain (not replace) the pricing engine.
- [`image.png`](./image.png) — system flowchart referenced from both notes.

## How to read

Start with `system-overview.md` for the big picture, then drop into `pricing/pricing.md` for the pricing-specific reasoning. Each subsystem deep-dive (matching, ETA, etc.) will live in `pricing/` as it's added.

## Stack

- Markdown notes
- PNG diagram
