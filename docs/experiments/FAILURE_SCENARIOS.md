# Failure Scenarios

Source: spec section 34. At least these 25 scenarios must be implemented in
`mirage.simulation.scenarios` (Phase 11) and be runnable individually or as
part of the full suite. Each scenario must be reproducible from a seed
(`mirage.simulation.failure_injector`, spec section 26).

1. Disconnect before tool call
2. Disconnect during tool call
3. Commit then timeout (primary demonstration scenario, spec section 5)
4. Delayed acknowledgement
5. Corrupted receipt
6. Local model attempts resend
7. Same action with different wording
8. Same action with recipient alias
9. Same attachment with different filename
10. Different attachment content
11. Stale capsule
12. Expired lease
13. Revoked lease
14. Local model unavailable
15. Cloud reconnects with changed plan
16. Cloud and local produce equivalent effects
17. Cloud and local produce conflicting effects
18. Tool verification succeeds
19. Tool verification fails
20. Event chain tampering
21. Capsule hash tampering
22. Duplicate provider receipt
23. Two local continuation attempts
24. Version conflict in virtual file
25. Calendar duplicate prevention

All 25 scenarios are implemented as `ScenarioDefinition` entries in
`mirage.simulation.scenarios.SCENARIOS`, executed by
`mirage.application.experiment_service.ExperimentService`, and covered by
`tests/integration/test_experiment_service.py` (one parametrized test per
scenario, asserting both that the run completes and that it produces its
specific, spec-derived expected `task_completed` value — see
`docs/implementation/PHASE_11_EXPERIMENTS.md` for the full report,
including one real scenario-design bug this test suite caught before it
reached a generated report).
