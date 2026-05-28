# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Two things side by side, both pricing-focused, all at the repo root:

1. **Study notes** — `pricing.md` is the centerpiece (layers, optimization, convergence dynamics, RL). `competitors.md` is the competitive-intelligence spoke. `system-context.md` is the bird's-eye view of the broader ride-hailing platform so pricing has a place to anchor. These notes are the *spec* for any code added later.
2. **Python simulation** — `base_fare.py`, `surge.py`, `market.py`, `simulate.py`. A small stdlib-only simulation that implements ideas from `pricing.md`, currently focused on surge convergence dynamics (`§4`).

When in doubt, the notes win — code is there to make the notes concrete and runnable, not the other way around.

## Layout

Flat — everything lives at the repo root. New pricing modules and notes go at the root next to the existing ones.

## Running the simulation

```bash
python3 simulate.py    # surge convergence scenarios from pricing.md §4
```

- **Stdlib only.** No `requirements.txt`, no venv, no installed deps. If you need numpy/pandas/torch later, add a `requirements.txt` and document it here — don't pull in heavyweight deps for trivial tasks.
- **Every module is anchored to a section of `pricing.md`.** Module docstrings cite the section explicitly (e.g. `§1.1`, `§4.3`). Keep that convention when editing or adding.
- **Current modules:**
  - `base_fare.py` — deterministic foundation (`§1.1`).
  - `surge.py` — surge multiplier controller with the three `§4.3` knobs (`step_cap`, `smoothing_alpha`, ceiling/floor). Centerpiece — the oscillation problem in `§4.4` is what smoothing + step cap defend against.
  - `market.py` — scalar demand/supply pools that react to a multiplier (`§4.1` two simultaneous effects).
  - `simulate.py` — driver script that reproduces the `§4.1` convergence table across several controller configurations.
- **No tests yet.** Add them with `pytest` (in a fresh `requirements.txt`) when behavior gets non-trivial; for now the simulation output is the smoke test.

## Extending the project

The next pricing layers to implement, in order, are predictive (`§1.3`), personalized (`§1.4`), and an RL trajectory optimizer (`§4.6`). When adding them:

- Mirror the notes' layering: predictive pricing wraps surge, it doesn't replace it. Keep `surge.py` doing only what `§1.2` / `§4` describe.
- New modules land at the root (e.g. `predictive.py`, `personalized.py`). Don't introduce a folder until the count of related files makes the root cluttered.
- If a code experiment surfaces an insight the notes don't yet have, update `pricing.md` (or `competitors.md`) *and* leave a comment in the code citing the new section.

## Document conventions (when editing the notes themselves)

- **Hub-and-spoke:** `system-context.md` provides the broader system view; `pricing.md` and `competitors.md` are the deep-dive spokes that open with a blockquote linking back. Keep them tightly cross-linked.
- **Numbered pipeline steps are load-bearing.** "Step 3" / "step 5" in any note refers to `system-context.md §4` (per-ride pipeline). Renumbering means updating every file that references them.
- **`flowchart.png`** is embedded in `system-context.md §1` only. If the diagram changes, update the prose around it there.
- **Tables for comparisons, prose for dynamics.** Every doc ends with a bulleted cheat-sheet section.
