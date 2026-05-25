# Ride-Hailing System — Overall Notes

The end-to-end view of how a ride-hailing platform stitches its subsystems together. This file is the **hub**; each subsystem has its own deep-dive spoke:

- **Pricing** → [`pricing/pricing.md`](./pricing/pricing.md)
- **Competitor Pricing** → [`pricing/competitors.md`](./pricing/competitors.md)
- *(future: matching, ETA, demand forecasting, repositioning)*

**Reading order:** sections below build top-down — diagram → models → per-ride pipeline → cross-subsystem flows → feedback loop → cheat sheet. The pipeline step numbers (1–6) are load-bearing and referenced everywhere else.

---

## 1. The Big Picture

<img src="./flowchart.png" alt="Ride-hailing system flowchart" width="560" />

The diagram splits into three regions, in the order a request flows through them:

1. **Background systems** (top) — always running, model the market.
2. **Per-ride pipeline** (numbered 1–6) — what happens for each request.
3. **Feedback loop** (left edge) — completed rides update every model.

The platform is an **ecosystem of interdependent algorithms** — no single model decides outcomes; they shape each other's inputs.

Zooming in on the models themselves, they fall into two families that are worth keeping separate in your head:

- **Market-state models** answer: *what is the world doing right now?* Computed continuously in the background — see §2.
- **Behavioral models** answer: *what will this specific person do?* Triggered on request, run in parallel — see §3.

**Why keep them separate?** Market-state outputs are defensible to regulators ("surge was 1.8x because demand was 2x supply"). Behavioral outputs are subjective and per-user. Folding behavioral signals into market state would conflate "the market was tight" with "this user looked like they'd pay more" — a regulatory and explainability hazard. The clean pattern is:

```
final_price = market_price + bounded_behavioral_adjustment
```

So the optimization is unified, but the **reporting is decomposable**.

> The current diagram only shows a subset of the background layer (demand forecasting + repositioning). Supply forecasting, competitor pricing, and the behavioral models live in the prose below until the diagram is regenerated.

---

## 2. Market-State Models (always running)

These models estimate the current state of the market and feed the per-ride pipeline from the outside. They are precomputed continuously, independent of any specific request.

| Box | Role | Feeds into |
|---|---|---|
| **Demand forecasting** | Anticipates *where* and *when* rides will be needed using internal features such as weather, events, time-of-day, and zone history | Pricing (anticipatory surge), Repositioning, Matching |
| **Supply forecasting** | Predicts available driver supply and logout risk using driver patterns, online/offline behavior, and external conditions | Pricing, Repositioning, Matching |
| **Zone-level ETA** | Average expected wait time across available drivers in a zone — a *quality adjustment* on the supply signal | Pricing (surge calculation) |
| **Competitor pricing** | Tracks external fare signals from competitors; genuinely additive and not derived from internal demand/supply state | Pricing guardrails, demand model features |

**Properties:**
- Demand, supply, and zone-level ETA are internal market-state signals.
- Competitor pricing is the only external one — genuinely additive, not derivable from internal state.
- These models run in the background and are cached in-memory.
- Competitor pricing is refreshed frequently, typically every 30s–2min per zone.

**Note on ETA — there are two of them:**
- **Zone-level ETA** is market state (above). It tells the pricing model how *tight* effective supply is.
- **Trip-level ETA** is per-request, computed in pipeline step 1. Same model, different aggregation.

The cleanest framing of market state is:

```
market_state = f(demand, effective_supply)
                          ↑
              supply discounted by zone-level ETA
```

Related background system:
- **Repositioning** uses demand/supply forecasts to nudge idle drivers toward predicted hotspots. It is a downstream action, not itself a pure market-state model.

**Why they matter:** Good market-state signals mean the per-ride pipeline can run with more stable pricing and better match accuracy. Supply already in place → less aggressive surge needed later.

---

## 3. Behavioral Models (request-triggered)

These models only run when a rider request or driver event occurs. They consume user/context features to predict specific responses.

| Model | Predicts | Notes |
|---|---|---|
| **WTP (willingness to pay)** | How much a rider is willing to pay for this trip | Personalizes demand elasticity |
| **WTA (willingness to accept)** | Whether a driver will accept a match or ping | **Used twice** — see below |
| **Elasticity** | How sensitive this rider is to price changes | Depends on trip purpose (see arrow below) |
| **Churn risk** | Whether this rider is likely to defect or delay future usage | Longer horizon than WTP — WTP is per trip, churn is per relationship |
| **Trip purpose** | Why this trip is being taken (commute, airport, social) | Feeds into elasticity as a feature |
| **Promo sensitivity** | How likely the rider is to respond to a discount | Shapes promo targeting, not core fare |

**Properties:**
- Behavioral models fire only on request.
- They use rider/driver features plus local context.
- Almost all run in parallel — the **only sequential dependency** is:

  ```
  trip purpose ──→ elasticity
  ```

  Trip purpose (airport vs commute vs leisure) is a feature input to the elasticity model, so elasticity has to wait for it. Everything else fires concurrently.

**WTA appears in two places:**

| System | Question | Action |
|---|---|---|
| Pricing | Will *any* driver accept at this price? | Adjust price / driver incentive |
| Matching | *Which* driver is most likely to accept? | Rank candidate drivers |

Same model, different consumers. Pricing uses it at zone level; matching uses it per individual driver.

---

## 4. Per-Ride Pipeline (steps 1–6)

When a rider taps "find ride," the per-ride pipeline runs once, top to bottom. Steps 1–6 are the canonical numbering used across all the notes — when another doc says "step 3," it means the row below.

| # | Step | What it does | Input | Output |
|---|---|---|---|---|
| **1** | **ETA model** (trip-level) | Predict trip time + distance | Origin, destination, traffic, road conditions | ETA + distance |
| **2** | **Pricing optimization** | Solve for fare under marketplace + behavioral constraints | Market state, behavioral predictions, ETA + distance | Upfront fare |
| **3** | **Rider sees price** | Accept or reject the quote | Upfront fare | Accepted riders → dispatch queue |
| **4** | **Matching model** | Pair rider ↔ driver | Dispatch queue + Available drivers | Driver assignment |
| **5** | **Driver gets ping** | Sees pickup location only — *no price* | Match assignment | Accept → step 6, Decline → next driver |
| **6** | **Ride completed** | Trip finishes | — | Feedback signal to all models |

**Step 2 in more detail — the pricing optimization:**

```
objective:  max E[completed trips × margin]

s.t.        P(rider converts) > threshold   ← WTP, elasticity, churn
            P(driver accepts) > threshold   ← WTA
            regulatory caps                 ← hard clip
            loyalty / promo rules           ← hard adjustments
```

Final fare:

```
fare = (base_fare × surge) + (per_minute × ETA) + (per_km × distance)
```

The **base fare** is a floor — it covers driver acquisition cost per trip + fixed overhead (payment processing, insurance per-trip cost). For short trips it dominates the total; for long trips it's negligible.

**Step 4 in more detail — matching:**

Matching is structurally an **assignment problem** — bipartite matching between riders and drivers. In theory it's a MILP (binary decision: assign driver *i* to rider *j* or not, maximize total score, one driver per rider). In practice, solving city-wide MILP is too slow:

| Method | Used for |
|---|---|
| Sequential greedy with learned scoring | Real-time prod default |
| Hungarian algorithm | Small batched windows (<500 pairs) |
| RL-based dispatch | Offline-trained policy, served as scoring |

The scoring function used in ranking:

```
score(driver) = f(P(accept | price), trip-level ETA, destination preference, current earnings)
```

Ranking is **argmax over score** — not a separate model, just sorting on the prediction.

---

## 5. Side-Inputs to the Pipeline

The pipeline doesn't run in isolation — live signals from the background layer feed *into* pipeline nodes from outside the main sequence (right column of the diagram):

- **Supply / Demand ratio** → feeds **Pricing (step 2)**. This is the live measurement behind surge.
- **Zone-level ETA** → feeds **Pricing (step 2)**. Quality-adjusts the supply signal.
- **Available drivers pool** → feeds **Matching (step 4)**. Drivers sit here without seeing prices.
- **Competitive price bounds** → feeds **Pricing (step 2)**. Sets guardrails on the output (e.g. don't exceed competitor by >20%) rather than driving the core optimization. See [`pricing/competitors.md`](./pricing/competitors.md).

---

## 6. Key Asymmetry: Rider Pool vs. Driver Pool

This is one of the most important design choices in the whole system.

| | Riders | Drivers |
|---|---|---|
| Sees price? | **Yes — before queueing** | **No — pickup location only** |
| Filter step | Step 3 (accept/reject quote) | Step 5 (accept/decline ping) |
| Enters main flow via | Dispatch queue (price-filtered) | Available drivers pool (unfiltered) |

The two pools converge at the **Matching model (step 4)**.

**Implication:** Price suppresses *demand* but does not directly suppress *supply* — drivers don't see fares, they migrate based on **aggregate signals** (heat maps, surge zones).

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
| Competitive Intelligence → Pricing | Competitor price estimates + conversion signals | Sets bounds on the optimization output; price-gap feeds into demand model as a feature |

---

## 8. The Feedback Loop (left edge of diagram)

Completed-ride data flows back to improve every model:

| Signal | Updates |
|---|---|
| Actual trip time vs. predicted | **ETA model** |
| Accept/reject rate at step 3 | **Pricing model, WTP, elasticity** |
| Driver accept/decline at step 5 | **Matching model, WTA** |
| Cancellations + completion patterns | **Demand forecasting** |
| Conversion rate drop / request-to-ride ratio spike (without internal price change) | **Competitive intelligence** — signals a competitor has undercut your price |

Every completed ride is a training signal. This is what lets ML-based systems (especially RL-based pricing) learn over time.

---

## 9. Mental Model Cheat Sheet

- **Background systems** model the *market* (demand forecast, supply forecast, zone-level ETA, competitor pricing, repositioning).
- **Behavioral models** predict individuals on request (WTP, WTA, elasticity, churn risk, trip purpose, promo sensitivity).
- **Per-ride pipeline** services one *request* (ETA → price → match → ride).
- **Market vs behavioral separation is for auditability** — `final_price = market_price + bounded_behavioral_adjustment`.
- **Two ETAs**: zone-level (market state) vs trip-level (per request).
- **WTA is used twice**: pricing (zone-level aggregation) and matching (per-driver ranking).
- **Trip purpose → elasticity** is the one sequential dependency in the behavioral layer; everything else fires in parallel.
- **Matching is bipartite assignment** — MILP in theory, greedy + learned scoring in practice.
- **Pricing is the demand-shaping node**; matching is the micro-logistics node.
- **Riders are price-filtered; drivers aren't** — the two pools meet at matching.
- **Feedback loop closes the system** — every ride trains every model.
- **Competitive intelligence shapes guardrails, not the core engine** — you infer competitor prices indirectly; conversion-rate drops are the real-time signal.

For the deep dive on how pricing actually works (surge layers, convergence dynamics, oscillation, RL), see [`pricing.md`](./pricing/pricing.md).