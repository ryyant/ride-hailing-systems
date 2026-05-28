# Pricing — Deep Dive

> For the full system context (matching, ETA, demand forecasting, repositioning, feedback loop), see [`system-context.md`](./system-context.md).
>
> This file is the **pricing-specific** deep dive: layers, dynamics, and design trade-offs.

**Core question:** What should this ride cost *right now*, given everything we know about the market?

Pricing draws on two signal families — **market-state** (demand, supply, zone ETA, competitor prices) and **behavioral** (WTP, elasticity, churn risk) — combined into a single constrained optimization. The `final_price = market_price + bounded_behavioral_adjustment` decomposition is intentional: it keeps the components auditable separately. See [`system-context.md §1`](./system-context.md) for the rationale.

---

## 1. Pricing Layers

Pricing is often described in layers — each adds responsiveness at the cost of complexity. **In practice, modern systems collapse these into a single constrained optimization** (§2). The layered view is still useful for understanding what each input contributes.

### 1.1 Base Fare
- `base_fee + (per_km × distance) + (per_min × time)`
- The **base fee** covers driver acquisition cost per trip + fixed overhead (payment processing, insurance per-trip cost).
- Dominates total fare on short trips; negligible on long trips.

### 1.2 Surge / Dynamic Pricing
- Applies a multiplier based on **real-time supply vs. demand per zone**.
- **Simple form:** ratio-based (demand 2× supply → 2× price).
- **Sophisticated form:** ML model using zone demand, available drivers, zone-level ETA, time of day, weather, nearby events.
- **Objective:** maximize completed rides / revenue while keeping wait times reasonable.

### 1.3 Predictive Pricing
- Forecasts demand **15–30 min ahead** and adjusts prices *before* the surge hits.
- **Not really a separate layer** — demand forecasts are *features inside* the surge model. The model sees both current and forecasted demand/supply ratios and optimizes over both.
- Depends on demand forecasting and broader market-state signals (supply forecast, event context).

### 1.4 Personalized Pricing
- Different prices for different riders in the same zone.
- Signals: device type, booking history, past surge-acceptance, trip purpose, loyalty profile.
- **Two-sided tension:** price must satisfy both WTP (rider converts) *and* WTA (driver accepts). A price too low for any driver to accept is useless.
- Raises **fairness and regulatory concerns** — most platforms bound this adjustment tightly (e.g. ±15% around market price).

---

## 2. The Pricing Optimization

The actual system solves a single constrained optimization at request time:

```
objective:   max E[completed_trips × margin]

subject to:  P(rider converts) > threshold        ← WTP, elasticity, churn
             P(driver accepts) > threshold        ← WTA
             regulatory caps                       ← hard clip (e.g. max 3.5×)
             loyalty / promo rules                 ← hard adjustments
             |behavioral_adj| < bound              ← auditability bound
```

**What feeds in:**

| Source | Signal | Role |
|---|---|---|
| Demand forecast | Anticipated zone demand | Demand side of imbalance |
| Supply forecast | Predicted available drivers | Supply side |
| Zone-level ETA | Expected wait time in zone | Quality-adjusts supply signal |
| Competitor pricing | External fare bounds | Guardrails on output |
| WTP | Rider price ceiling | Personalized conversion constraint |
| WTA | Driver acceptance probability | Driver-side feasibility constraint |
| Elasticity | Demand curve shape | Where on the curve to sit |
| Trip purpose | Commute / leisure / airport | Feature into elasticity |
| Churn risk | Long-term retention sensitivity | Caps aggressive pricing on at-risk users |

**Latency budget:** ~100–150ms total. Market-state signals are pre-computed and cached; only behavioral models and the solver itself run on-demand. The solver is lightweight (constrained optimization over a small search space), not deep RL at serving time.

**Why not RL at serving time?** Non-stationary environments, hard constraint enforcement, and explainability requirements all push against it. The practical pattern: **RL trains offline → policy distilled into a simpler scorer/lookup → scorer serves in prod.** (See §4.6.)

---

## 3. Pricing's Relationships to Other Subsystems

For the complete interdependency table, see [`system-context.md §7`](./system-context.md). Pricing-specific notes:

| Relationship | Why It Matters |
|---|---|
| **ETA → Pricing** | Zone-level ETA quality-adjusts the supply signal for surge. Trip-level ETA feeds the per-minute fare. Bad ETA = bad price. |
| **Pricing → Matching** | Pricing runs first and filters the rider pool entering dispatch. Price is also a feature in matching (high surge → higher predicted WTA for long pickups). |
| **Pricing ↔ Repositioning** | Surge passively attracts drivers to high-price zones. Dedicated repositioning algorithms go further. Good repositioning means less aggressive pricing is needed. |
| **WTA → Pricing & Matching** | Same model, two uses: zone-level aggregation in pricing, per-driver ranking in matching. |

**Key asymmetry:** Riders see the price *before* entering the queue; drivers never see it. Surge suppresses demand directly but only attracts supply *indirectly* (heat maps, surge-zone signals).

---

## 4. Convergence Dynamics

### 4.1 The Basic Cycle

| Step | Demand | Supply | Surge |
|---|---|---|---|
| Shock | 50 requests | 10 drivers | **2.0×** |
| Riders drop, drivers migrate | 35 | 13 | **1.7×** |
| Next cycle | ↓ | ↑ | **1.5×** |
| Next cycle | ↓ | ↑ | **1.3×** |
| Equilibrium-ish | balanced | balanced | **~1.0×** |

A surge multiplier has **two simultaneous effects**: some riders drop off (demand shrinks) and some drivers migrate in (supply grows).

### 4.2 Equilibrium Is a Moving Target

The system rarely reaches true equilibrium — new requests keep arriving, drivers finish trips, traffic shifts, new events start. By the time one shock is converging, another disturbance has already hit.

### 4.3 Design Knobs

| Knob | Trade-off |
|---|---|
| **Update frequency** | 30s = responsive but risks oscillation. 5min = smooth but slow. Most platforms: **1–2 min**. |
| **Step cap** (max Δ per cycle) | Large steps = fast but wild swings. Small caps (e.g. ±0.2×) = smooth but slow. *Same idea as learning rate in gradient descent.* |
| **Smoothing** | EMAs blend current reading with recent history. Prevents oscillation at the cost of lag. |

### 4.4 The Oscillation Problem

Without smoothing:
> surge → 2× → riders flee → oversupply → surge drops to 1× → riders return → undersupply → surge jumps again …

This is the **classic control-theory instability problem**. The thermostat analogy: blast full power, overshoot, shut off, undershoot, repeat. Aggressive corrections oscillate; gentle corrections lag. Finding the balance is one of the hardest problems in dynamic pricing.

### 4.5 Elasticity Models

Pure ratio-based surge discovers the demand curve by trial and error — that's what causes oscillation. **Estimating elasticity directly** (typically via causal ML / Double ML) lets the solver know the curve shape ahead of time:

- Inelastic segments (commuters): surge less aggressively — they'll pay anyway.
- Elastic segments (leisure): small surge causes large drop-off.

This is why elasticity is a core behavioral signal in the optimization (§2), not a nice-to-have.

### 4.6 Why Reinforcement Learning Is Appealing

- **Rule-based systems** react to current conditions → prone to oscillation.
- **RL** learns from experience: *"When I surge to 2.5× in this situation, demand crashes too hard 2 min later — 1.8× is actually better long-term."*
- RL optimizes the **trajectory**, not just the current moment.
- Practical constraint: used **offline** to train policies, which are distilled into simpler serving models for latency and explainability reasons.

---

## TL;DR

- **Layers:** base fare → surge → predictive → personalized. Each adds responsiveness.
- **In practice:** single constrained optimization — max E[completed trips × margin] subject to rider/driver conversion thresholds + regulatory caps.
- **Two surge effects:** suppresses demand *and* attracts supply simultaneously.
- **Two ETAs:** zone-level (surge input) and trip-level (per-minute fare).
- **WTA constrains pricing too** — not just matching.
- **Convergence is iterative, never finished.**
- **Three knobs:** update frequency, step cap, smoothing — all trade reactivity vs. stability.
- **Oscillation = control-theory instability.** Elasticity avoids ping-pong; RL optimizes trajectory.
- **Pricing is downstream of ETA and forecasting, upstream of matching.**
- **Riders are price-filtered; drivers aren't.** Supply is attracted only indirectly.

For competitive intelligence and how competitor bounds slot into the optimization, see [`competitors.md`](./competitors.md).
