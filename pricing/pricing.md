# Pricing — Deep Dive

> For the full system context (matching, ETA, demand forecasting, repositioning, feedback loop), see [`system-overview.md`](../system-overview.md).
>
> This file is the **pricing-specific** deep dive: layers, dynamics, and design trade-offs.

**Core question:** What should this ride cost *right now*, given everything we know about the market?

---

## 1. Pricing Models (the layers)

Pricing is built up in layers — each one adds responsiveness at the cost of complexity.

### 1.1 Base Fare Pricing (deterministic foundation)
- Formula: `base_fee + (per_km × distance) + (per_min × time)`
- Purely a function of distance and time — nothing dynamic.
- Gives the "normal" price of a ride; everything else multiplies on top.

### 1.2 Surge / Dynamic Pricing (reactive layer)
- Monitors **real-time supply vs. demand per zone** and applies a multiplier.
- **Simple form:** ratio-based (demand 2× supply → 2× price).
- **Sophisticated form:** continuous functions or ML models using features:
  - zone demand, available drivers
  - time of day, weather
  - nearby events, historical patterns
- **Objective:** maximize completed rides / revenue while keeping wait times reasonable — subject to competitive guardrails (see [`pricing-model/competitors.md`](./competitors.md)).

### 1.3 Time-of-Day / Predictive Pricing (anticipatory layer)
- Forecasts demand **15–30 min ahead** using historical patterns (e.g. Friday 6pm CBD).
- Proactively adjusts prices *before* the surge actually hits.
- Pre-positions the market rather than playing catch-up.
- Depends heavily on **demand forecasting** (see system overview section2).

### 1.4 Personalized Pricing (controversial frontier)
- Different prices for different riders in the same zone.
- Signals used to infer willingness-to-pay:
  - device type
  - booking history
  - past surge-acceptance behavior
- Powerful, but raises **fairness & regulatory concerns** — most platforms cautious publicly.

---

## 2. How Pricing Connects to Other Subsystems

Pricing both depends on and shapes the other subsystems. Full diagram in [`system-overview.md`](./system-overview.md); here's the pricing-centric view.

| Direction | Relationship |
|---|---|
| **ETA → Pricing** | Upfront price depends on estimated trip duration. If ETA is wrong, pricing is wrong → bad rider experience. **ETA accuracy is upstream of pricing accuracy.** |
| **Demand Forecasting → Pricing** | Enables anticipatory surge (section1.3) — set prices before the shock, not after. |
| **Pricing → Matching** | Pricing runs first at zone level and shapes the pool of requests entering dispatch. Matching is micro-logistics on that filtered pool. Price can also be a *feature* in matching (high surge → higher predicted acceptance for long pickups). |
| **Pricing ↔ Repositioning** | Surge acts as a *passive* repositioning signal — drivers migrate to high-price zones. Dedicated repositioning algorithms go further (predicting stadium ends, flight arrivals). **Good repositioning means less aggressive pricing is needed** — they work in tension. |
| **Matching → Utilization → Pricing** | Efficient matching (short pickups, less deadheading) = more rides/hr/driver = higher *effective* supply = less need to surge. |
| **Competitive Intelligence → Pricing** | Competitor price estimates (inferred indirectly) bound the optimization output. Conversion-rate drops without an internal price change signal a competitor is cheaper. See [`pricing-model/competitors.md`](./competitors.md). |

**Asymmetry to remember:** riders see the price *before* entering the queue; drivers never see the price. That's why surge suppresses demand directly but only attracts supply *indirectly* (through heat maps and surge-zone signals).

---

## 3. Convergence Dynamics — How Surge Settles

### 3.1 The Basic Cycle (worked example: concert lets out)

| Step | Demand | Supply | Surge |
|---|---|---|---|
| Shock | 50 requests | 10 drivers | → set to **2.0×** |
| Riders drop off + drivers migrate in | 35 | 13 | **1.7×** |
| Next cycle | ↓ | ↑ | **1.5×** |
| Next cycle | ↓ | ↑ | **1.3×** |
| Equilibrium-ish | balanced | balanced | **~1.0×** |

**Two simultaneous effects of a surge multiplier:**
1. Some riders see the price and **drop off** (demand shrinks).
2. Some drivers see the higher fares and **migrate over** (supply grows).

### 3.2 Equilibrium is a Moving Target

The system **rarely reaches true equilibrium** — it's always chasing it:
- New requests keep arriving.
- Drivers finish trips, go offline, take breaks.
- Traffic conditions shift.
- A new event starts somewhere else.

By the time you're converging on one shock, another disturbance has hit.

### 3.3 Design Knobs for Convergence

| Knob | Trade-off |
|---|---|
| **Update frequency** | 30s = aggressive, responsive, but risks oscillation. 5min = smooth but slow. Most platforms: **1–2 min**. |
| **Step size** (max Δmultiplier per cycle) | Large steps (1.0× → 3.0×) = fast but wild swings. Small caps (e.g. ±0.2×) = smooth but slow. *Same idea as learning rate in gradient descent.* |
| **Smoothing / dampening** | EMAs or decay functions blend current reading with recent history. Prevents oscillation. |

### 3.4 The Oscillation Problem

**Without smoothing, you get a ping-pong effect:**
> surge → 2× → riders flee → oversupply → surge drops to 1× → riders return → undersupply → surge jumps again …

This is the **classic control-theory instability problem**.

**Thermostat analogy:** A dumb thermostat blasts at full power, overshoots, shuts off, undershoots — endless oscillation. A smart one *gradually reduces* heating as it nears the target. Surge pricing has the same challenge: aggressive corrections oscillate, gentle corrections lag. **Finding the balance is one of the hardest problems in dynamic pricing.**

### 3.5 Why Reinforcement Learning Is Appealing Here

- **Rule-based systems** react to current conditions → prone to oscillation.
- **RL agents** learn from experience:
  > "When I surge to 2.5× in this situation, demand crashes too hard 2 min later — so 1.8× is actually better long-term."
- RL optimizes the **trajectory**, not just the current moment.

---

## TL;DR Cheat Sheet (Pricing)

- **Layers:** base fare → surge → predictive → (personalized). Each adds responsiveness.
- **Surge has two simultaneous effects:** suppresses demand *and* attracts supply.
- **Convergence is iterative, never finished.** The market is constantly disturbed.
- **Three design knobs:** update frequency, step size, smoothing — all trade reactivity vs. stability.
- **Oscillation = control-theory instability.** RL helps because it optimizes the trajectory.
- **Pricing sits downstream of ETA & forecasting, upstream of matching.**
- **Riders are price-filtered; drivers aren't.** Price only attracts supply *indirectly*.
- **Competitive bounds cap the optimization output** — you never observe competitor prices directly; conversion-rate drops are the signal that you've been undercut.

For the full pipeline (where pricing fits, the feedback loop, the rider/driver pool asymmetry in full), see [`system-overview.md`](./system-overview.md).
