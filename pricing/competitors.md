# Competitor Pricing in Ride-Hailing — Study Notes

> For the full system context (pipeline, feedback loop, rider/driver pool asymmetry), see [`system-overview.md`](../system-overview.md).
> For how competitive bounds slot into the pricing optimization, see [`pricing.md`](./pricing.md).
>
> This file is the **competitive intelligence** deep dive: signals, data sources, and how they constrain (not replace) your own pricing engine.

## Core Concept

- You never have direct access to competitor pricing engines.
- "Accounting for competitor prices" means **inferring and responding through indirect signals**.
- Competitor pricing is a separate **external market-state input** — it sits alongside internal demand and supply forecasts but does not replace the core surge or pricing engine.
- Competitive intelligence acts as a **constraint/adjustment** on your pricing optimization, not as a replacement for your own model.

**Why it stays external:** internal demand and supply forecasts are derived from your own data. Competitor pricing is genuinely additive — there's no way to recover it from internal signals alone. That's why it's worth tracking separately rather than folding into the demand model.

---

## Where Competitive Data Sits in the Pipeline

Competitor pricing is an external market-state input that feeds the pricing optimization (see [`pricing.md` §2](./pricing.md)) in two distinct ways:

### 1. As a hard guardrail on the output
- Caps the surge multiplier or final price to stay within a range of competitor pricing.
- Example: "don't exceed estimated competitor fare by more than 20% on common routes."
- Defensible to regulators because it's market-state, not user-specific.

### 2. As a feature into the demand/elasticity model
- Price gap vs. competitor → predicted conversion drop.
- Effectively shifts your estimated demand curve: if a competitor is cheaper, your demand at any given price drops.
- The optimization then picks a lower point on the curve naturally — without needing an explicit cap.

These two paths often coexist: the feature path handles ordinary fluctuations smoothly; the guardrail handles extreme cases (e.g. competitor flash-promo) where the demand model hasn't adapted yet.

---

## Indirect Signals of Competitive Pressure

| Signal | What It Tells You | Latency |
|---|---|---|
| **Conversion rate drops** | Riders see your price but don't book → competitor likely cheaper | **Real-time** |
| **Request-to-ride ratio spikes** | More "window shopping" → price comparison behavior | **Real-time** |
| **Driver supply shifts** | Multi-homing drivers spend fewer online hours on your app → competitor offering better incentives | Hours–days |
| **Power user churn** | Frequency drops without lifestyle change → splitting trips with competitor | Days–weeks |
| **Geographic conversion gaps** | Conversion drops only in certain zones → localized competitor promo | Real-time |

**The two real-time signals (conversion + request-to-ride ratio) are the most operationally useful** — they're the only ones that can trigger same-day pricing adjustments. Everything else informs strategy on a longer horizon.

---

## How to Fetch / Estimate Competitor Prices

### 1. Manual Fare Checks
- Team opens competitor app, records fares on common routes.
- Accurate but doesn't scale across all routes/times.
- Used for spot-checking, not as primary signal.

### 2. Systematic Scraping
- Programmatically query competitor's fare estimation endpoint at regular intervals.
- Better coverage, but: **legal grey area**, competitors detect and block, may serve different prices to bots.
- Large platforms typically avoid this as a primary method due to legal exposure and the arms race it triggers.

### 3. Third-Party Data Providers
- Firms like Measurable AI aggregate transaction data from panel users (opted-in receipt sharing).
- Gives **actual paid fares**, not estimates — strictly higher quality than scraping.
- Downsides: sampled, delayed by days/weeks, expensive.
- Often the most legally defensible scaled source.

### 4. Driver Intelligence
- Multi-homing drivers see competitor fares daily.
- Surveys or incentives to share observations.
- Noisy and anecdotal but good for spotting promos or sudden changes.

### 5. Public Data & Press
- Announced base fare changes, new tiers, subscription prices.
- Regulatory filings in some markets require fare schedules.
- Free but sparse.

### 6. Rider Behavior as Proxy (Reverse Engineering)
- Observe your own demand shifts without any internal price change.
- Reverse-engineer approximate competitor price from your elasticity estimates + observed conversion drop.
- **The market effectively *tells* you when a competitor is cheaper** — and this is the only source that scales to every route, every minute, for free.
- Caveat: tells you *something changed*, not always *what* changed (could be weather, an event, etc.). Cross-reference with other signals.

---

## The Feedback Loop

Competitor intelligence is part of the system feedback loop (see [`system-overview.md` §8](../system-overview.md)):

```
internal price → riders see quote → accept/reject
                                       ↓
                       conversion rate measured per zone/route
                                       ↓
             unexpected drop without internal cause → flag
                                       ↓
   update competitor price estimate → feed into demand model + guardrails
```

This loop runs continuously. The real-time conversion signal is what closes the loop fast enough to matter operationally.

---

## What Happens in Practice

- **Weekly automated fare checks** on top 50–100 routes → build competitive index.
- **Third-party panel data** for broader coverage at lower frequency.
- **Real-time conversion monitoring** as the early warning system — by far the most operationally important signal.
- Competitive data shapes **guardrails and strategic parameters** (base fare levels, max surge caps, promo targeting).
- The real-time pricing engine still optimizes on your own supply/demand signals; competitor intelligence acts as a boundary layer and a demand-curve adjustment.

---

## TL;DR Cheat Sheet (Competitors)

- **You never observe competitor prices directly** — you infer them.
- **Competitor pricing is external market-state**, not derivable from internal signals.
- **Two integration paths:** hard guardrail on output, or feature into demand/elasticity model. Most systems use both.
- **The real-time signal is conversion rate drop** — everything else is slow.
- **Reverse-engineering from your own demand** is the only source that scales to every route, every minute, for free.
- **Scraping is legally risky** and rarely used as primary signal by large platforms.
- **Third-party panel data** is the most defensible scaled source for actual fare estimates.
- **Competitor intelligence shapes guardrails and strategy, not the core engine** — auditability-wise, this is clean: market-state in, market-state out.

For how these bounds and features feed the pricing optimization, see [`pricing.md` §2](./pricing.md). For the full system feedback loop, see [`system-overview.md` §8](../system-overview.md).