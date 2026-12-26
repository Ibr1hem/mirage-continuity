#!/usr/bin/env python
"""Export the patent evidence package (spec section 50: `make
export-evidence`).

Regenerates the experiment reports from a fresh run (never reuses a
possibly-stale `artifacts/reports/` from an earlier session — spec section
49's "reports regenerate from raw results" acceptance criterion), then
copies every evidence document (invention, architecture, implementation,
experiments, security docs, the final report, README) plus the fresh
reports into one timestamped, self-contained directory under
`artifacts/exports/`, along with a manifest listing exactly what's inside
and where it came from.
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import UTC, datetime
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

DOC_SOURCES = (
    "docs/invention",
    "docs/architecture",
    "docs/implementation",
    "docs/experiments",
    "docs/security",
)
ROOT_FILES = ("README.md", "FINAL_IMPLEMENTATION_REPORT.md", "CLAUDE.md", "SECURITY.md")


def _regenerate_experiment_reports(export_dir: Path) -> dict[str, int]:
    db_path = export_dir / "_scratch_experiments.db"
    engine = create_sqlite_engine(f"sqlite:///{db_path}")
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
    db_path.unlink(missing_ok=True)

    reports_dir = export_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    json_report = build_json_report(scenario_runs, baseline_runs)
    (reports_dir / "experiment_report.json").write_text(
        json.dumps(json_report, indent=2), encoding="utf-8"
    )
    (reports_dir / "experiment_report.md").write_text(
        build_markdown_report(scenario_runs, baseline_runs), encoding="utf-8"
    )
    return {"scenario_runs": len(scenario_runs), "baseline_runs": len(baseline_runs)}


def _copy_docs(export_dir: Path) -> list[str]:
    copied: list[str] = []
    for rel in DOC_SOURCES:
        src = ROOT / rel
        if not src.is_dir():
            continue
        dest = export_dir / rel
        shutil.copytree(src, dest, dirs_exist_ok=True)
        copied.append(rel)
    for name in ROOT_FILES:
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, export_dir / name)
            copied.append(name)
    screenshots_dir = ROOT / "docs" / "screenshots"
    if screenshots_dir.is_dir():
        shutil.copytree(screenshots_dir, export_dir / "docs" / "screenshots", dirs_exist_ok=True)
        copied.append("docs/screenshots")
    return copied


def main() -> int:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    export_dir = ROOT / "artifacts" / "exports" / f"mirage-evidence-{timestamp}"
    export_dir.mkdir(parents=True, exist_ok=True)

    print("Regenerating experiment reports from a fresh run...")
    counts = _regenerate_experiment_reports(export_dir)
    print(f"  {counts['scenario_runs']} scenario runs, {counts['baseline_runs']} baseline runs")

    print("Copying evidence documents...")
    copied = _copy_docs(export_dir)
    for item in copied:
        print(f"  {item}")

    manifest = {
        "generated_at": timestamp,
        "scenario_runs": counts["scenario_runs"],
        "baseline_runs": counts["baseline_runs"],
        "contents": [*copied, "reports/experiment_report.json", "reports/experiment_report.md"],
        "note": (
            "Experiment reports in this bundle were regenerated fresh at export time, "
            "not copied from a prior session's artifacts/reports/ directory."
        ),
    }
    (export_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    archive_path = shutil.make_archive(str(export_dir), "zip", root_dir=export_dir)

    print(f"\nEvidence package exported to: {export_dir}")
    print(f"Zipped archive: {archive_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
