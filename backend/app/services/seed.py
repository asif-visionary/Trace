"""Idempotent scenario seed importer unifying built-in fixtures with persistent storage & DB."""

from __future__ import annotations

from app.core.config import settings
from app.core.constants import SCENARIO_CATALOG
from app.repositories import investigation_repo
from app.services.evaluation import load_ground_truth
from app.services.integrity import compute_sha256_file


def _scenario_dir(scenario_id: str):
    if scenario_id == "scenario_a":
        return settings.SCENARIO_A_DIR
    if scenario_id == "scenario_b":
        return settings.SCENARIO_B_DIR
    raise KeyError(f"Unknown scenario_id: {scenario_id}")


def ensure_scenario_seeded(
    scenario_id: str,
    *,
    clock_offsets_override: dict[str, int] | None = None,
    force: bool = False,
):
    """
    Idempotently load, preserve, analyze, and persist a built-in scenario into PostgreSQL/DB
    and backend/storage/ using the exact same investigation pipeline as uploaded files.
    """
    if scenario_id not in SCENARIO_CATALOG:
        raise KeyError(f"Unknown scenario_id: {scenario_id}")

    meta = SCENARIO_CATALOG[scenario_id]
    sdir = _scenario_dir(scenario_id)
    target_offsets = (
        dict(clock_offsets_override)
        if clock_offsets_override is not None
        else dict(meta["default_clock_offsets_seconds"])  # type: ignore[arg-type]
    )

    if not force:
        existing_bundle = investigation_repo.get_persisted_case_bundle(scenario_id)
        if existing_bundle is not None:
            ov = existing_bundle["overview"]
            expected_hashes = {
                str(fname): compute_sha256_file(sdir / str(fname))
                for fname in meta["evidence_files"]  # type: ignore[attr-defined]
                if (sdir / str(fname)).is_file()
            }
            stored_hashes = {f.file_name: f.sha256 for f in ov.evidence_files}
            if stored_hashes == expected_hashes and dict(ov.clock_offsets_applied) == target_offsets:
                return existing_bundle

    # Lazy import avoids circular dependency with pipeline module
    from app.services.pipeline import run_investigation_on_directory

    gt = load_ground_truth(sdir)
    analyzed = run_investigation_on_directory(
        case_id=scenario_id,
        evidence_dir=sdir,
        title=str(meta["title"]),
        scenario_id=scenario_id,
        clock_offsets_seconds=target_offsets,
        ground_truth=gt,
        audit_action="DEMO_SEEDED",
        audit_details={"scenario_id": scenario_id, "idempotent_source": "fixture_dir"},
    )
    return analyzed


def seed_all_default_scenarios(*, force: bool = False) -> list[str]:
    """Seed both Scenario A and Scenario B idempotently without modifying custom investigations."""
    seeded_ids: list[str] = []
    for sid in SCENARIO_CATALOG:
        ensure_scenario_seeded(sid, force=force)
        seeded_ids.append(sid)
    return seeded_ids


if __name__ == "__main__":
    import argparse

    from app.core.database import init_db

    parser = argparse.ArgumentParser(description="Idempotently seed Trace Scenario A and B.")
    parser.add_argument("--force", action="store_true", help="Re-analyze and refresh demo rows.")
    args = parser.parse_args()
    init_db()
    ids = seed_all_default_scenarios(force=args.force)
    print(f"Seeded scenarios idempotently: {', '.join(ids)}")

