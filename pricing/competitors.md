# Competitor Pricing in Ride-Hailing — Study Notes

> For the full system context (pipeline, feedback loop, rider/driver pool asymmetry), see [`system-overview.md`](../system-overview.md).
> For how competitive bounds slot into the pricing optimization layer, see [`pricing.md`](./pricing.md).
>
> This file is the **competitive intelligence** deep dive: signals, data sources, and how they constrain (not replace) your own pricing engine.

## Core Concept
- You never have direct access to competitor pricing engines
- "Accounting for competitor prices" = inferring and responding through indirect signals
- Competitive intelligence acts as a **constraint/adjustment** on your pricing optimisation, not a replacement for your own model

---

## Where Competitive Data Sits in the Pipeline

1. **Demand model** predicts ride volume at various price points (by zone, time, context)
2. **Optimisation layer** picks the price that maximises your objective (revenue, rides, margin)
3. **Competitive intelligence** either:
   - Bounds the output (e.g. "don't exceed competitor by >20%")
   - Feeds into the demand model as a feature (price gap → predicted conversion drop)

---

## Indirect Signals of Competitive Pressure

| Signal | What It Tells You |
|---|---|
| Conversion rate drops | Riders see your price but don't book → competitor likely cheaper |
| Request-to-ride ratio spikes | More "window shopping" → price comparison behaviour |
| Power user churn | Frequency drops without lifestyle change → splitting trips with competitor |
| Driver supply shifts | Drivers multi-home; fewer online hours on your app → competitor offering better incentives |

---

## How to Fetch / Estimate Competitor Prices

### 1. Manual Fare Checks
- Team opens competitor app, records fares on common routes
- Accurate but doesn't scale across all routes/times

### 2. Systematic Scraping
- Programmatically query competitor's fare estimation endpoint at regular intervals
- Better coverage, but: legal grey area, competitors detect and block, may serve different prices to bots

### 3. Third-Party Data Providers
- Firms like Measurable AI aggregate transaction data from panel users (opted-in receipt sharing)
- Gives actual paid fares, not estimates
- Downside: sampled, delayed by days/weeks, expensive

### 4. Driver Intelligence
- Multi-homing drivers see competitor fares daily
- Surveys or incentives to share observations
- Noisy and anecdotal but good for spotting promos or sudden changes

### 5. Public Data & Press
- Announced base fare changes, new tiers, subscription prices
- Regulatory filings in some markets require fare schedules
- Free but sparse

### 6. Rider Behaviour as Proxy (Reverse Engineering)
- Observe your own demand shifts without any internal price change
- Reverse-engineer approximate competitor price from your elasticity estimates + observed conversion drop
- The market effectively *tells* you when a competitor is cheaper

---

## What Happens in Practice

- **Weekly automated fare checks** on top 50–100 routes → build competitive index
- **Third-party panel data** for broader coverage
- **Real-time conversion monitoring** as early warning system
- Competitive data shapes **guardrails and strategic parameters** (base fare levels, max surge caps, promo targeting)
- Real-time pricing engine still optimises on your own supply/demand signals
