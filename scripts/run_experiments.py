#!/usr/bin/env python
"""Run the full MIRAGE experiment suite (spec section 50:
`python scripts/run_experiments.py --all --seed 42`).

Writes a JSON report and a Markdown report to artifacts/reports/,
generated entirely from real `ExperimentRun` records — never fabricated
(spec section 35's ground rule).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mirage.application.experiment_report import (  # noqa: E402
    build_json_report,
    build_markdown_report,
)
from mirage.application.experiment_service import ExperimentService  # noqa: E402
from mirage.storage.database import (  # noqa: E402
    create_all_tables,
    create_sqlite_engine,
    make_session_factory,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the MIRAGE experiment suite")
    parser.add_argument(
        "--all", action="store_true", help="Run all scenarios and the baseline comparison"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Recorded for reproducibility; each scenario also carries its own fixed seed",
    )
    parser.add_argument("--database-url", default="sqlite:///./artifacts/experiments.db")
    parser.add_argument("--output-dir", default=str(ROOT / "artifacts" / "reports"))
    args = parser.parse_args()

    if not args.all:
        print("Only --all is currently supported; running the full suite.")

    engine = create_sqlite_engine(args.database_url)
    create_all_tables(engine)
    session = make_session_factory(engine)()

    service = ExperimentService()
    try:
        scenario_runs = service.run_all_scenarios(session)
        baseline_runs = service.run_baseline_comparison(session)
        session.commit()
    finally:
        session.close()
        engine.dispose()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    json_report = build_json_report(scenario_runs, baseline_runs)
    json_report["seed"] = args.seed
    (output_dir / "experiment_report.json").write_text(
        json.dumps(json_report, indent=2), encoding="utf-8"
    )
    (output_dir / "experiment_report.md").write_text(
        build_markdown_report(scenario_runs, baseline_runs), encoding="utf-8"
    )

    print(f"Ran {len(scenario_runs)} scenarios and {len(baseline_runs)} baseline comparison runs.")
    print(f"Reports written to {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
