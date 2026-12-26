# Experiment Protocol

Status: protocol defined now (Phase 00); executed and populated with real
results in Phase 11. No results in this document are ever fabricated — every
number must come from an actual `ExperimentRun` (spec section 9.12) produced
by `scripts/run_experiments.py`.

## Goal

Measure whether MIRAGE's continuity mechanism (semantic checkpoint +
capsule + lease + semantic effect identity + reconciliation) prevents
duplicate external effects and produces correct resumption across a cloud→
local model handoff, compared against four baselines that lack one or more
of those components (see `BASELINES.md`).

## Method

1. For each scenario in `FAILURE_SCENARIOS.md`, run the same freeform task
   under a fixed random seed against each baseline (A–E, spec section 33).
2. Failure injection (`mirage.simulation.failure_injector`) is deterministic
   given the seed — the same seed must reproduce the same injected failure
   sequence.
3. Record metrics listed in `METRICS.md` for every run.
4. Aggregate per-scenario and per-baseline results into
   `artifacts/reports/` (JSON) and a rendered Markdown summary.

## Reproducibility requirement

`python scripts/run_experiments.py --all --seed 42` must be able to
regenerate the same reported metrics from a clean checkout. Reports are
generated from raw run data, never hand-edited.

## Non-goals

This protocol does not attempt statistical significance testing across many
seeds — the prototype's goal is to demonstrate the mechanism works and
measure it, not to produce a publication-grade statistical study.
