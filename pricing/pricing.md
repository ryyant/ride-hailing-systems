# Pricing — Deep Dive

> For the full system context (matching, ETA, demand forecasting, repositioning, feedback loop), see [`system-overview.md`](../system-overview.md).
>
> This file is the **pricing-specific** deep dive: layers, dynamics, and design trade-offs.

**Core question:** What should this ride cost *right now*, given everything we know about the market?

Pricing uses two broad families of signals:
- **Market-state signals** describe the current environment: demand forecast, supply forecast, zone-level ETA (effective supply tightness), competitor pricing.
- **Behavioral signals** describe the individual: willingness-to-pay (WTP), willingness-to-accept (WTA), elasticity, trip purpose, churn risk, promo sensitivity.

Market-state signals are computed continuously in the background; behavioral signals are request-triggered and personalize at the margin. **Keeping them separate matters for auditability** — you want to be able to decompose any price into:

```
final_price = market_price + bounded_behavioral_adjustment
```

So "surge was 1.8× because demand was 2× supply" is defensible, and "user-specific adjustment was +5%" is auditable separately. Folding everything into one model loses that decomposition.

---

## 1. Pricing Models (the layers)

Pricing is often described as built up in layers — each one adds responsiveness at the cost of complexity. **In practice, modern systems collapse these into a single constrained optimization** (see §2). But the layered view is still useful for understanding what each input contributes.

### 1.1 Base Fare (deterministic foundation)
- Formula: `base_fee + (per_km × distance) + (per_min × time)`
- Purely a function of distance and time — nothing dynamic.
- The **base fee** is a floor that covers driver acquisition cost per trip + fixed overhead (payment processing, insurance per-trip cost).
- For short trips, base fee dominates total. For long trips, distance/time dominates.

### 1.2 Surge / Dynamic Pricing (reactive layer)
- Monitors **real-time supply vs. demand per zone** and applies a multiplier.
- **Simple form:** ratio-based (demand 2× supply → 2× price).
- **Sophisticated form:** continuous functions or ML models using features:
  - zone demand, available drivers
  - zone-level ETA (quality-adjusts the supply signal)
  - time of day, weather
  - nearby events, historical patterns
- **Objective:** maximize completed rides / revenue while keeping wait times reasonable.
- This is an internal market-state signal; competitor pricing is a separate external input providing guardrails.

### 1.3 Predictive / Anticipatory Pricing (forecast features)
- Forecasts demand **15–30 min ahead** using historical patterns (e.g. Friday 6pm CBD).
- Proactively adjusts prices *before* the surge actually hits.
- Pre-positions the market rather than playing catch-up.
- **Not really a separate layer** — in practice, demand forecasts are *features inside* the surge model. The model sees both current ratio and forecasted ratio and optimizes over both.
- Depends heavily on **demand forecasting** and broader market-state signals such as supply forecast and event context.

### 1.4 Personalized Pricing (controversial frontier)
- Different prices for different riders in the same zone.
- Signals used to infer willingness-to-pay:
  - device type
  - booking history
  - past surge-acceptance behavior
  - trip purpose and loyalty profile
- Uses behavioral models to adjust price within the range set by market-state signals and competitor guardrails.
- **The two-sided tension:** you also need P(driver accepts) above threshold (WTA). A price low enough to convert the rider but too low for any driver to accept is useless. Both WTP and WTA constrain the personalized adjustment simultaneously.
- Powerful, but raises **fairness & regulatory concerns** — most platforms are cautious publicly and bound this adjustment tightly (e.g. ±15% around the market price).

---

## 2. The Pricing Optimization (what actually runs)

The "layers" above are conceptual. The actual system solves a single constrained optimization at request time:

```
objective:   max E[completed_trips × margin]

subject to:  P(rider converts) > threshold        ← WTP, elasticity, churn
             P(driver accepts) > threshold        ← WTA
             regulatory caps                       ← hard clip (e.g. max 3.5×)
             loyalty / promo rules                 ← hard adjustments
             |behavioral_adj| < bound              ← auditability bound
```

The solver finds the surge multiplier (and any personalized adjustment) that maximizes expected platform value while satisfying every constraint.

**What feeds in:**

| Source | Signal | Role |
|---|---|---|
| Demand forecast | Anticipated zone demand | Defines the demand side of the imbalance |
| Supply forecast | Predicted available drivers | Defines the supply side |
| Zone-level ETA | Effective supply tightness | Quality-adjusts the supply signal |
| Competitor pricing | External fare bounds | Guardrails on output |
| WTP | Rider price ceiling | Personalized conversion constraint |
| WTA | Driver acceptance probability | Driver-side feasibility constraint |
| Elasticity | Demand curve shape at this point | Tells the solver where on the curve to sit |
| Trip purpose | Commute vs leisure vs airport | Feature into elasticity |
| Churn risk | Long-term retention sensitivity | Caps aggressive pricing on at-risk users |

**Latency budget:** ~100–150ms total. This is why market-state signals are pre-computed and cached — only behavioral models and the solver itself run on-demand. The solver is typically lightweight (constrained optimization over a small search space), not deep RL at serving time.

**Why not RL end-to-end at serving time?**
- Non-stationary environments make RL unstable in prod.
- Hard to enforce hard constraints (regulatory, fairness).
- Explainability requirements — regulators want to know *why* a price was set.

The practical pattern: **RL trains a policy offline → that policy is distilled into a simpler scorer/lookup → that serves in prod.**

---

## 3. How Pricing Connects to Other Subsystems

Pricing both depends on and shapes the other subsystems. Full diagram in [`system-overview.md`](../system-overview.md); here's the pricing-centric view.

| Direction | Relationship |
|---|---|
| **ETA → Pricing** | Two ETAs feed in. **Zone-level ETA** is a market-state input to surge (quality-adjusts supply). **Trip-level ETA** feeds the per-minute fare component. If either is wrong, pricing is wrong → bad rider experience. **ETA accuracy is upstream of pricing accuracy.** |
| **Demand Forecasting → Pricing** | Enables anticipatory surge (§1.3) — set prices before the shock, not after. |
| **Pricing → Matching** | Pricing runs first at zone level and shapes the pool of requests entering dispatch. Matching is micro-logistics on that filtered pool. Price is also a *feature* in matching (high surge → higher predicted acceptance for long pickups). |
| **Pricing ↔ Repositioning** | Surge acts as a *passive* repositioning signal — drivers migrate to high-price zones. Dedicated repositioning algorithms go further (predicting stadium ends, flight arrivals). **Good repositioning means less aggressive pricing is needed** — they work in tension. |
| **Matching → Utilization → Pricing** | Efficient matching (short pickups, less deadheading) = more rides/hr/driver = higher *effective* supply = less need to surge. |
| **WTA → Pricing & Matching** | WTA is used twice. In pricing: "will *any* driver accept at this price?" (zone-level). In matching: "*which* driver is most likely to accept?" (per-driver ranking). Same model, different aggregation. |
| **Competitive Intelligence → Pricing** | Competitor price estimates (inferred indirectly) bound the optimization output and feed demand/conversion features. Conversion-rate drops without an internal price change signal a competitor is cheaper. See [`competitors.md`](./competitors.md). |

**Asymmetry to remember:** riders see the price *before* entering the queue; drivers never see the price. That's why surge suppresses demand directly but only attracts supply *indirectly* (through heat maps and surge-zone signals).

---

## 4. Convergence Dynamics — How Surge Settles

### 4.1 The Basic Cycle (worked example: concert lets out)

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

### 4.2 Equilibrium is a Moving Target

The system **rarely reaches true equilibrium** — it's always chasing it:
- New requests keep arriving.
- Drivers finish trips, go offline, take breaks.
- Traffic conditions shift.
- A new event starts somewhere else.

By the time you're converging on one shock, another disturbance has hit.

### 4.3 Design Knobs for Convergence

| Knob | Trade-off |
|---|---|
| **Update frequency** | 30s = aggressive, responsive, but risks oscillation. 5min = smooth but slow. Most platforms: **1–2 min**. |
| **Step size** (max Δmultiplier per cycle) | Large steps (1.0× → 3.0×) = fast but wild swings. Small caps (e.g. ±0.2×) = smooth but slow. *Same idea as learning rate in gradient descent.* |
| **Smoothing / dampening** | EMAs or decay functions blend current reading with recent history. Prevents oscillation. |

### 4.4 The Oscillation Problem

**Without smoothing, you get a ping-pong effect:**
> surge → 2× → riders flee → oversupply → surge drops to 1× → riders return → undersupply → surge jumps again …

This is the **classic control-theory instability problem**.

**Thermostat analogy:** A dumb thermostat blasts at full power, overshoots, shuts off, undershoots — endless oscillation. A smart one *gradually reduces* heating as it nears the target. Surge pricing has the same challenge: aggressive corrections oscillate, gentle corrections lag. **Finding the balance is one of the hardest problems in dynamic pricing.**

### 4.5 Elasticity Models — Avoiding Blind Oscillation

Pure ratio-based surge discovers the demand curve through trial and error — that's what causes oscillation. **Modern systems estimate elasticity directly** (typically via causal ML / Double ML) so the solver knows the curve shape at this moment, location, and user segment.

If you know the curve, you can pick the right surge in one shot rather than ping-ponging across it:
- Commuter segments: inelastic → surge less aggressively (they'll pay anyway).
- Leisure segments: elastic → small surge bumps cause big drop-off.

This is why **elasticity is a core behavioral signal feeding the optimization** (§2), not just a nice-to-have.

### 4.6 Why Reinforcement Learning Is Appealing Here

- **Rule-based systems** react to current conditions → prone to oscillation.
- **RL agents** learn from experience:
  > "When I surge to 2.5× in this situation, demand crashes too hard 2 min later — so 1.8× is actually better long-term."
- RL optimizes the **trajectory**, not just the current moment.
- But (as noted in §2) RL is typically used **offline** to learn policies, which are then distilled into simpler serving models due to latency and explainability constraints.

---

## TL;DR Cheat Sheet (Pricing)

- **Conceptual layers:** base fare → surge → predictive → personalized. Each adds responsiveness.
- **Actual system:** single constrained optimization at request time, maximizing E[completed trips × margin] subject to rider/driver conversion thresholds + regulatory caps.
- **Auditability:** keep `final_price = market_price + bounded_behavioral_adjustment` so the components are decomposable.
- **Surge has two simultaneous effects:** suppresses demand *and* attracts supply.
- **Two ETAs feed pricing:** zone-level (market-state, surge input) and trip-level (per-minute fare).
- **WTA feeds pricing too** — not just matching. Driver-side feasibility is a hard constraint.
- **Convergence is iterative, never finished.** The market is constantly disturbed.
- **Three convergence knobs:** update frequency, step size, smoothing — all trade reactivity vs. stability.
- **Oscillation = control-theory instability.** Elasticity models help avoid ping-pong; RL helps optimize the trajectory.
- **Pricing sits downstream of ETA & forecasting, upstream of matching.**
- **Riders are price-filtered; drivers aren't.** Price only attracts supply *indirectly*.
- **Competitive bounds cap the optimization output** — you never observe competitor prices directly; conversion-rate drops are the signal that you've been undercut.

For the full pipeline (where pricing fits, the feedback loop, the rider/driver pool asymmetry in full), see [`system-overview.md`](../system-overview.md). For how competitor pricing is inferred and how its bounds slot into the optimization, see [`competitors.md`](./competitors.md).