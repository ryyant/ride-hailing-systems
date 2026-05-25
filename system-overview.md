# Ride-Hailing System — Overall Notes

The end-to-end view of how a ride-hailing platform stitches its subsystems together. Each subsystem has its own deep-dive notes:

- **Pricing** → see [`pricing.md`](./pricing/pricing.md)
- **Competitor Pricing** → see [`pricing/competitors.md`](./pricing/competitors.md)
- *(future: matching, ETA, demand forecasting, repositioning)*

---

## 1. The Big Picture

![Ride-hailing system flowchart](./image.png)

The diagram has three regions:
1. **Background systems** (top) — always running, model the market.
2. **Per-ride pipeline** (numbered 1–6) — what happens for each request.
3. **Feedback loop** (left edge) — completed rides update every model.

The platform is an **ecosystem of interdependent algorithms**. No single model decides outcomes — they shape each other's inputs.

---

## 2. Background Layer (always running)

| Box | Role | Feeds into |
|---|---|---|
| **Demand forecasting** (predict demand by zone) | Anticipates *where* and *when* rides will be needed | Pricing (anticipatory surge), Repositioning (where to nudge drivers) |
| **Repositioning** (nudge idle drivers) | Pre-positions supply toward predicted hotspots | The Available drivers pool used in matching |
| **Competitive monitoring** (track competitor fares via indirect signals) | Infers relative price position without direct access to competitor engines | Pricing (guardrails + demand model features) |

**Why they matter:** Good background systems mean fewer shocks for the per-ride pipeline to absorb. Supply already in place → less aggressive surge needed later.

---

## 3. Per-Ride Pipeline (steps 1–6)

| # | Step | What it does | Input | Output |
|---|---|---|---|---|
| **1** | **ETA model** | Predict trip time + distance | Origin, destination, traffic, road conditions | ETA + distance |
| **2** | **Pricing model** | `base fare × surge multiplier` | ETA + distance, supply/demand ratio | Upfront fare |
| **3** | **Rider sees price** | Accept or reject the quote | Upfront fare | Accepted riders → dispatch queue |
| **4** | **Matching model** | Pair rider ↔ driver | Dispatch queue + Available drivers | Driver assignment |
| **5** | **Driver gets ping** | Sees pickup location only — *no price* | Match assignment | Accept → step 6, Decline → next driver |
| **6** | **Ride completed** | Trip finishes | — | Feedback signal to all models |

---

## 4. Side-Inputs to the Pipeline

The right column of the diagram shows things flowing *into* pipeline nodes from outside the main sequence:

- **Supply / Demand ratio** → feeds **Pricing (step 2)**. This is the live measurement behind surge.
- **Available drivers pool** → feeds **Matching (step 4)**. Drivers sit here without seeing prices.
- **Competitive price bounds** → feeds **Pricing (step 2)**. Sets guardrails on the output (e.g. don't exceed competitor by >20%) rather than driving the core optimization. See [`pricing/competitors.md`](./pricing/competitors.md).

---

## 5. Key Asymmetry: Rider Pool vs. Driver Pool

This is one of the most important design choices in the whole system.

| | Riders | Drivers |
|---|---|---|
| Sees price? | **Yes — before queueing** | **No — pickup location only** |
| Filter step | Step 3 (accept/reject quote) | Step 5 (accept/decline ping) |
| Enters main flow via | Dispatch queue (price-filtered) | Available drivers pool (unfiltered) |

The two pools converge at the **Matching model (step 4)**.

**Implication:** Price suppresses *demand* but does not directly suppress *supply* — drivers don't see fares, they migrate based on **aggregate signals** (heat maps, surge zones).

---

## 6. Subsystem Interdependencies

| From → To | What flows | Why it matters |
|---|---|---|
| Demand forecasting → Pricing | Anticipated zone demand | Enables anticipatory surge instead of reactive |
| Demand forecasting → Repositioning | Predicted hotspots | Pre-positions drivers before demand hits |
| Repositioning → Pricing | Pre-positioned supply | Reduces need for aggressive surge |
| ETA → Pricing | Trip time + distance | Bad ETA = bad price = bad experience |
| Pricing → Matching | Price-filtered rider pool | Matching only sees serious requests |
| Matching → Pricing (indirect) | Driver utilization | Efficient matching = higher effective supply = less surge |
| Competitive Intelligence → Pricing | Competitor price estimates + conversion signals | Sets bounds on the optimization output; price-gap feeds into demand model as a feature |

---

## 7. The Feedback Loop (left edge of diagram)

Completed-ride data flows back to improve every model:

| Signal | Updates |
|---|---|
| Actual trip time vs. predicted | **ETA model** |
| Accept/reject rate at step 3 | **Pricing model** |
| Driver accept/decline at step 5 | **Matching model** |
| Cancellations + completion patterns | **Demand forecasting** |
| Conversion rate drop / request-to-ride ratio spike (without internal price change) | **Competitive intelligence** — signals a competitor has undercut your price |

Every completed ride is a training signal. This is what lets ML-based systems (especially RL-based pricing) learn over time.

---

## 8. Mental Model Cheat Sheet

- **Background systems** model the *market* (forecasting + repositioning).
- **Per-ride pipeline** services one *request* (ETA → price → match → ride).
- **Pricing is the demand-shaping node**; matching is the micro-logistics node.
- **Riders are price-filtered; drivers aren't** — the two pools meet at matching.
- **Feedback loop closes the system** — every ride trains every model.
- **Competitive intelligence shapes guardrails, not the core engine** — you infer competitor prices indirectly; conversion-rate drops are the real-time signal.

For the deep dive on how pricing actually works (surge layers, convergence dynamics, oscillation, RL), see [`pricing.md`](./pricing/pricing.md).
