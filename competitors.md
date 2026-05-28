# Competitor Pricing — Deep Dive

> For the full system context (pipeline, feedback loop, rider/driver pool asymmetry), see [`system-context.md`](./system-context.md).
> For how competitive bounds slot into the pricing optimization, see [`pricing.md`](./pricing.md).
>
> This file covers **competitive intelligence**: indirect signals, data sources, and how they constrain (not replace) your pricing engine.

You never have direct access to competitor pricing engines. "Accounting for competitor prices" means **inferring and responding through indirect signals**. Competitor pricing is an external market-state input — genuinely additive, not derivable from internal demand/supply state, and worth tracking separately for that reason.

---

## How Competitive Data Feeds the Optimization

Competitor pricing enters the pricing optimization ([`pricing.md §2`](./pricing.md)) in two distinct ways:

### 1. Hard guardrail on the output
- Caps the surge multiplier or final price to stay within a range of competitor pricing.
- Example: "don't exceed estimated competitor fare by more than 20% on common routes."
- Defensible to regulators because it's market-state, not user-specific.

### 2. Feature into the demand/elasticity model
- Price gap vs. competitor → predicted conversion drop.
- Effectively shifts your estimated demand curve: if a competitor is cheaper, your demand at any given price drops.
- The optimization picks a lower point naturally — without needing an explicit cap.

These two paths coexist: the feature path handles ordinary fluctuations; the guardrail handles extreme cases (e.g. competitor flash-promo) where the demand model hasn't adapted yet.

---

## Indirect Signals of Competitive Pressure

| Signal | What It Tells You | Latency |
|---|---|---|
| **Conversion rate drops** | Riders see your price but don't book → competitor likely cheaper | Real-time |
| **Request-to-ride ratio spikes** | More "window shopping" → price comparison behavior | Real-time |
| **Driver supply shifts** | Multi-homing drivers spend fewer hours on your app → competitor offering better incentives | Hours–days |
| **Power user churn** | Frequency drops without lifestyle change → splitting trips | Days–weeks |
| **Geographic conversion gaps** | Drops only in certain zones → localized competitor promo | Real-time |

The **two real-time signals** (conversion + request-to-ride ratio) are the most operationally useful — the only ones that can trigger same-day pricing adjustments.

---

## Data Sources

| Method | Notes |
|---|---|
| **Manual fare checks** | High accuracy, low scale. Used for spot-checking top routes. |
| **Systematic scraping** | Legal grey area; competitors detect and block; may serve different prices to bots. |
| **Third-party panel data** | Actual paid fares (not estimates), sampled. Delayed days/weeks; expensive. Most defensible scaled source. |
| **Driver intelligence** | Multi-homing drivers see competitor fares daily. Noisy but good for spotting promos or sudden changes. |
| **Public data / press** | Announced fare changes, regulatory filings. Free but sparse. |
| **Rider behavior as proxy** | Reverse-engineer competitor price from elasticity + observed conversion drop. Scales to every route and minute for free. Caveat: can't distinguish competitor action from weather or events alone. |

---

## In Practice

- **Weekly automated fare checks** on top 50–100 routes → build competitive index.
- **Third-party panel data** for broader coverage at lower frequency.
- **Real-time conversion monitoring** as the early warning system — by far the most operationally important.
- Competitive data shapes **guardrails and strategic parameters** (base fare levels, max surge caps, promo targeting). The real-time pricing engine still runs on internal supply/demand signals; competitor intelligence is the boundary layer.

---

## TL;DR

- **You never observe competitor prices directly** — you infer them.
- **Two integration paths:** hard guardrail on output, or feature into demand/elasticity model. Most systems use both.
- **Real-time signal: conversion rate drop.** Everything else is slow.
- **Rider behavior as proxy** is the only source that scales to every route, every minute, for free.
- **Scraping is legally risky** and rarely primary for large platforms.
- **Third-party panel data** is the most defensible scaled source for actual fare estimates.
- **Competitor intelligence shapes guardrails and strategy, not the core engine.**

For how these bounds feed the pricing optimization, see [`pricing.md §2`](./pricing.md). For the full feedback loop, see [`system-context.md §8`](./system-context.md).
