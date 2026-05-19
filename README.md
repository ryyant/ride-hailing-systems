# Ride-Hailing Systems

Study notes on ride-hailing system design — how pricing, matching, ETA, demand forecasting, and repositioning fit together end-to-end.

## Contents

- [`system-overview.md`](./system-overview.md) — bird's-eye view of the full system: background layer, per-ride pipeline (steps 1–6), feedback loop.
- [`pricing.md`](./pricing.md) — deep dive on pricing: layers (base → surge → predictive → personalized), convergence dynamics, oscillation, RL.
- [`image.png`](./image.png) — system flowchart referenced from both notes.

## How to read

Start with `system-overview.md` for the big picture, then drop into `pricing.md` for the pricing-specific reasoning. Each subsystem deep-dive (matching, ETA, etc.) will live alongside `pricing.md` as it's added.

## Stack

- Markdown notes
- PNG diagram
