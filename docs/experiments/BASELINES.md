# Baselines

Source: spec section 33. Implemented in `mirage.simulation.baselines`
(Phase 11). Each baseline runs the same scenario harness as MIRAGE but with
one or more continuity components removed, to isolate what MIRAGE's
mechanism actually contributes.

| Baseline | Mechanism used | What it lacks vs. MIRAGE |
|---|---|---|
| A. Chat History Transfer | Transfers conversation text only | No typed state separation, no effect identity, no lease |
| B. Prompt Replay | Replays original request + prior messages | No checkpoint, model must re-infer everything |
| C. Request-ID Idempotency | Raw request identifier only | No semantic equivalence — different wording defeats it |
| D. Workflow Retry | Retries failed step, no semantic effect identity | Cannot distinguish `COMMIT_UNKNOWN` from `FAILED`; risks duplicate effects |
| E. MIRAGE | Full mechanism: checkpoint, capsule, lease, semantic effect identity, reconciliation | — |

## Fairness rules

- All baselines run against the same tool/network failure injection given
  the same seed.
- All baselines use the same underlying model adapters (mock/cloud/local) —
  the difference under test is the continuity mechanism, not model quality.
- `duplicate_effect_count` and `incorrect_resume_count` are the primary
  metrics distinguishing MIRAGE from A–D (see `METRICS.md`).

## Implementation and results (Phase 11)

Implemented in `mirage.simulation.baselines`. Only the five scenarios whose
core question is "does a retry across a wording/alias change produce a
duplicate?" (`BASELINE_COMPARABLE_SCENARIOS`) are run across all five
baselines — baselines A–D have no lease, capsule, or reconciliation stage
at all, so scenarios that test those mechanisms specifically (expired
lease, capsule tampering, ...) have no equivalent to run there. This is a
documented scope boundary, not a silently skipped comparison.

Real result from `python scripts/run_experiments.py --all --seed 42`
(`artifacts/reports/experiment_report.md`, regenerable from a clean
checkout):

| Baseline | Duplicate effect rate |
|---|---|
| A. Chat History Transfer | 100% |
| B. Prompt Replay | 100% |
| C. Request-ID Idempotency | 100% |
| D. Workflow Retry | 100% |
| E. MIRAGE | 0% |

Every baseline lacking semantic effect identity duplicates the effect on
every comparable-scenario run; MIRAGE never does. This is the
core result.
