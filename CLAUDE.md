# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Two things side by side:

1. **Study notes** — `system-overview.md` (hub) at the root; `pricing/pricing.md` and `pricing/competitors.md` are the spokes (living alongside the code they describe). These are the *spec* for any code added later.
2. **`pricing/`** — the active learning project. A small Python simulation that implements ideas straight out of `pricing/pricing.md`, starting with the surge convergence dynamics in section3.

When in doubt, the notes win — code is there to make the notes concrete and runnable, not the other way around.

## Working in `pricing/`

```bash
cd pricing-model
python3 simulate.py    # runs the concert-shock convergence from pricing.md section3.1
```

- **Stdlib only.** No `requirements.txt`, no venv, no installed deps. If you need numpy/pandas/torch later, add a `requirements.txt` and document it here — don't pull in heavyweight deps for trivial tasks.
- **Every module is anchored to a section of `pricing.md`.** Module docstrings cite the section explicitly (`section1.2`, `section3.3`, etc.). When editing or adding, keep that convention so a reader can jump between code and notes.
- **Current modules:**
  - `base_fare.py` — deterministic foundation (section1.1).
  - `surge.py` — surge multiplier controller with the three section3.3 knobs (`step_cap`, `smoothing_alpha`, ceiling/floor). This is the centerpiece — the oscillation problem in section3.4 is what the smoothing + step cap defend against.
  - `market.py` — scalar demand/supply pools that react to a multiplier (section3.1's two simultaneous effects).
  - `simulate.py` — driver script that reproduces the section3.1 convergence table.
  - `competitors.md` — study notes on competitive intelligence (not code); lives here for now but follows the hub-and-spoke note conventions.
- **No tests yet.** Add them with `pytest` (in a fresh `requirements.txt`) when behavior gets non-trivial; for now the simulation output is the smoke test.

## Extending the project

The notes describe four more subsystems (matching, ETA, demand forecasting, repositioning) and three more pricing layers (predictive section1.3, personalized section1.4, RL section3.5). When adding any of them:

- Mirror the notes' layering: predictive pricing wraps surge, it doesn't replace it. Keep `surge.py` doing only what section1.2/section3 describe.
- New subsystems should land as new modules in `pricing/` (e.g. `eta.py`, `matching.py`) — flat layout until there's a reason for packages.
- If a code experiment surfaces an insight the notes don't yet have, update the relevant `.md` at the root *and* leave a comment in the code citing the new section.

## Document conventions (when editing the notes themselves)

- **Hub-and-spoke:** `system-overview.md` is the hub; subsystem deep-dives are spokes that open with a blockquote linking back. Add new spokes alongside `pricing.md` and register them in both the hub's subsystem list and the README's Contents.
- **Numbered pipeline steps are load-bearing.** "Step 3" / "step 5" in either note refers to `system-overview.md` section3 and is cross-cited. Renumbering means updating both files.
- **`image.png`** is shared between both notes — update its describing prose in both if the diagram changes.
- **Tables for comparisons, prose for dynamics.** Every doc ends with a bulleted cheat-sheet section.
