# System Context — Where Pricing Sits

This repo is focused on **pricing**, but pricing only makes sense inside the larger ride-hailing system. This file is the **context**: the end-to-end view of how the platform stitches its subsystems together, so the pricing deep-dives have a place to anchor.

- **Pricing deep dive** → [`pricing.md`](./pricing.md)
- **Competitor pricing** → [`competitors.md`](./competitors.md)

Matching, ETA, demand forecasting, and repositioning appear below as context for how pricing fits in — they're not deep-dive topics in this repo.

**Reading order:** diagram → models → per-ride pipeline → cross-subsystem flows → feedback loop → cheat sheet. The pipeline step numbers (1–6) are load-bearing and referenced from the pricing notes.

---

## 1. The Big Picture

<img src="./flowchart.png" alt="Ride-hailing system flowchart" width="560" />

The diagram splits into three regions:

1. **Background systems** (top) — always running, model the market.
2. **Per-ride pipeline** (numbered 1–6) — what happens for each request.
3. **Feedback loop** (left edge) — completed rides update every model.

The platform is an **ecosystem of interdependent algorithms** — no single model decides outcomes; they shape each other's inputs.

The models fall into two families:

- **Market-state models** answer: *what is the world doing right now?* Computed continuously in the background — see §2.
- **Behavioral models** answer: *what will this specific person do?* Triggered on request, run in parallel — see §3.

Keeping them separate matters for auditability. Market-state outputs are defensible to regulators ("surge was 1.8× because demand was 2× supply"). Behavioral outputs are per-user and subjective. The clean pattern:

```
final_price = market_price + bounded_behavioral_adjustment
```

The optimization is unified, but the **reporting is decomposable**.

---

## 2. Market-State Models (always running)

These models estimate the current state of the market and feed the per-ride pipeline from outside. They are precomputed continuously, independent of any specific request.

| Model | Role | Feeds into |
|---|---|---|
| **Demand forecasting** | Anticipates *where* and *when* rides will be needed (weather, events, time-of-day, zone history) | Pricing (anticipatory surge), Repositioning, Matching |
| **Supply forecasting** | Predicts available driver supply and logout risk (driver patterns, online/offline behavior, external conditions) | Pricing, Repositioning, Matching |
| **Zone-level ETA** | Average expected wait time in a zone — a *quality adjustment* on the supply signal | Pricing (surge calculation) |
| **Competitor pricing** | External fare signals; genuinely additive, not derivable from internal demand/supply state | Pricing guardrails, demand model features |

Demand, supply, and zone-level ETA are internal and cached in-memory. Competitor pricing is the only external signal — refreshed every 30s–2min per zone.

**Note on ETA — there are two:**
- **Zone-level ETA** is market state (above) — how *tight* effective supply is.
- **Trip-level ETA** is per-request, computed in pipeline step 1.

The cleanest framing of market state:

```
market_state = f(demand, effective_supply)
                          ↑
              supply discounted by zone-level ETA
```

**Repositioning** uses demand/supply forecasts to nudge idle drivers toward predicted hotspots. It is a downstream action, not itself a pure market-state model.

---

## 3. Behavioral Models (request-triggered)

These models only run when a rider request or driver event occurs. They consume user/context features to predict specific responses.

| Model | Predicts | Notes |
|---|---|---|
| **WTP (willingness to pay)** | How much a rider is willing to pay for this trip | Personalizes demand elasticity |
| **WTA (willingness to accept)** | Whether a driver will accept a match or ping | **Used twice** — see below |
| **Elasticity** | How sensitive this rider is to price changes | Depends on trip purpose |
| **Churn risk** | Whether this rider is likely to defect or delay future usage | Per-relationship, not per-trip |
| **Trip purpose** | Why this trip is being taken (commute, airport, social) | Feature input to elasticity |
| **Promo sensitivity** | How likely the rider is to respond to a discount | Shapes promo targeting, not core fare |

Almost all behavioral models run in parallel. The **only sequential dependency** is:

```
trip purpose ──→ elasticity
```

**WTA appears in two places:**

| System | Question | Action |
|---|---|---|
| Pricing | Will *any* driver accept at this price? | Adjust price / driver incentive |
| Matching | *Which* driver is most likely to accept? | Rank candidate drivers |

Same model, different aggregation level.

---

## 4. Per-Ride Pipeline (steps 1–6)

When a rider taps "find ride," the per-ride pipeline runs top to bottom. Steps 1–6 are the canonical numbering used across all notes.

| # | Step | What it does | Input | Output |
|---|---|---|---|---|
| **1** | **ETA model** (trip-level) | Predict trip time + distance | Origin, destination, traffic, road conditions | ETA + distance |
| **2** | **Pricing optimization** | Solve for fare under marketplace + behavioral constraints | Market state, behavioral predictions, ETA + distance | Upfront fare |
| **3** | **Rider sees price** | Accept or reject the quote | Upfront fare | Accepted riders → dispatch queue |
| **4** | **Matching model** | Pair rider ↔ driver | Dispatch queue + Available drivers | Driver assignment |
| **5** | **Driver gets ping** | Sees pickup location only — *no price* | Match assignment | Accept → step 6, Decline → next driver |
| **6** | **Ride completed** | Trip finishes | — | Feedback signal to all models |

**Step 2** runs the pricing optimization — see [`pricing.md §2`](./pricing.md) for the full treatment. The fare formula:

```
fare = (base_fare × surge) + (per_minute × ETA) + (per_km × distance)
```

**Step 4** — matching is structurally an **assignment problem** — bipartite matching between riders and drivers. In theory it's a MILP; in practice, solving city-wide MILP is too slow:

| Method | Used for |
|---|---|
| Sequential greedy with learned scoring | Real-time prod default |
| Hungarian algorithm | Small batched windows (<500 pairs) |
| RL-based dispatch | Offline-trained policy, served as scoring |

The scoring function:

```
score(driver) = f(P(accept | price), trip-level ETA, destination preference, current earnings)
```

Ranking is argmax over score — not a separate model, just sorting on the prediction.

---

## 5. Side-Inputs to the Pipeline

Live signals from the background layer feed into pipeline nodes from outside the main sequence:

- **Supply / demand ratio** → Pricing (step 2). The live measurement behind surge.
- **Zone-level ETA** → Pricing (step 2). Quality-adjusts the supply signal.
- **Available drivers pool** → Matching (step 4). Drivers sit here without seeing prices.
- **Competitive price bounds** → Pricing (step 2). Guardrails on output. See [`competitors.md`](./competitors.md).

---

## 6. Key Asymmetry: Rider Pool vs. Driver Pool

| | Riders | Drivers |
|---|---|---|
| Sees price? | **Yes — before queueing** | **No — pickup location only** |
| Filter step | Step 3 (accept/reject quote) | Step 5 (accept/decline ping) |
| Enters main flow via | Dispatch queue (price-filtered) | Available drivers pool (unfiltered) |

The two pools converge at **Matching (step 4)**.

**Implication:** Price suppresses *demand* directly but does not directly suppress *supply* — drivers migrate based on **aggregate signals** (heat maps, surge zones).

---

## 7. Subsystem Interdependencies

| From → To | What flows | Why it matters |
|---|---|---|
| Demand forecasting → Pricing | Anticipated zone demand | Enables anticipatory surge instead of reactive |
| Demand forecasting → Repositioning | Predicted hotspots | Pre-positions drivers before demand hits |
| Repositioning → Pricing | Pre-positioned supply | Reduces need for aggressive surge |
| ETA (trip-level) → Pricing | Trip time + distance | Bad ETA = bad price = bad experience |
| Zone-level ETA → Pricing | Effective supply tightness | Quality-adjusts the supply signal |
| Trip purpose → Elasticity | Per-user demand curve shape | The only sequential dependency in behavioral layer |
| Pricing → Matching | Price-filtered rider pool + price input to WTA | Matching only sees serious requests |
| WTA → Pricing & Matching | Driver acceptance probability | Reused at two aggregation levels |
| Matching → Pricing (indirect) | Driver utilization | Efficient matching = higher effective supply = less surge |
| Competitive Intelligence → Pricing | Competitor price estimates + conversion signals | Sets bounds on optimization output; price-gap feeds into demand model as a feature |

---

## 8. The Feedback Loop

Completed-ride data flows back to improve every model:

| Signal | Updates |
|---|---|
| Actual trip time vs. predicted | **ETA model** |
| Accept/reject rate at step 3 | **Pricing model, WTP, elasticity** |
| Driver accept/decline at step 5 | **Matching model, WTA** |
| Cancellations + completion patterns | **Demand forecasting** |
| Conversion rate drop / request-to-ride ratio spike (without internal price change) | **Competitive intelligence** — signals a competitor has undercut your price |

Every completed ride is a training signal.

---

## 9. Cheat Sheet

- **Background systems** model the *market* (demand forecast, supply forecast, zone-level ETA, competitor pricing, repositioning).
- **Behavioral models** predict individuals on request (WTP, WTA, elasticity, churn risk, trip purpose, promo sensitivity).
- **Per-ride pipeline** services one *request* (ETA → price → match → ride).
- **Market vs behavioral separation is for auditability** — `final_price = market_price + bounded_behavioral_adjustment`.
- **Two ETAs**: zone-level (market state) vs trip-level (per request).
- **WTA is used twice**: pricing (zone-level aggregation) and matching (per-driver ranking).
- **Trip purpose → elasticity** is the one sequential dependency in the behavioral layer.
- **Matching is bipartite assignment** — MILP in theory, greedy + learned scoring in practice.
- **Pricing is the demand-shaping node; matching is the micro-logistics node.**
- **Riders are price-filtered; drivers aren't** — the two pools meet at matching.
- **Feedback loop closes the system** — every ride trains every model.
- **Competitive intelligence shapes guardrails, not the core engine** — conversion-rate drops are the real-time signal.

For the pricing deep dive (surge layers, convergence dynamics, oscillation, RL), see [`pricing.md`](./pricing.md). For competitive intelligence, see [`competitors.md`](./competitors.md).
