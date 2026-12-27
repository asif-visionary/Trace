"""Permanent immutable evidence and report storage management under backend/storage/."""

from __future__ import annotations

import json
import mimetypes
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.integrity import compute_sha256_bytes, compute_sha256_file, sanitize_filename

_ALLOWED_CASE_ID_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")


@dataclass(frozen=True)
class StoredEvidenceArtifact:
    """Descriptor for an immutable preserved original evidence file."""

    evidence_uuid: str
    safe_filename: str
    sha256: str
    size_bytes: int
    mime_type: str
    relative_path: str


def _sanitize_segment(value: str) -> str:
    cleaned = "".join(ch if ch in _ALLOWED_CASE_ID_CHARS else "_" for ch in value.strip())
    return cleaned.strip("._") or "unknown"


def _resolve_within_storage(relative_path: str) -> Path:
    """Resolve a storage-relative path safely inside settings.STORAGE_DIR (anti-traversal)."""
    base = settings.STORAGE_DIR.resolve()
    candidate = (base / relative_path).resolve()
    candidate.relative_to(base)
    return candidate


def preserve_original_evidence(
    case_id: str,
    original_filename: str,
    raw_bytes: bytes,
    *,
    evidence_uuid: str | None = None,
) -> StoredEvidenceArtifact:
    """
    Hash raw bytes BEFORE any parsing, generate a UUID-isolated directory,
    and persist original bytes without ever overwriting an existing artifact.
    Returns only a storage-relative path (never exposes host absolute paths).
    """
    sha256 = compute_sha256_bytes(raw_bytes)
    safe_name = sanitize_filename(original_filename)
    safe_case = _sanitize_segment(case_id)
    ev_uuid = _sanitize_segment(evidence_uuid or str(uuid.uuid4()))

    relative_dir = Path("evidence") / safe_case / ev_uuid / "original"
    relative_path = (relative_dir / safe_name).as_posix()
    target_path = _resolve_within_storage(relative_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    # Preserve write-once immutability: identical bytes stay intact; conflicting writes get new UUID dir
    if target_path.exists():
        existing_hash = compute_sha256_file(target_path)
        if existing_hash != sha256:
            ev_uuid = str(uuid.uuid4())
            relative_path = (Path("evidence") / safe_case / ev_uuid / "original" / safe_name).as_posix()
            target_path = _resolve_within_storage(relative_path)
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(raw_bytes)
    else:
        target_path.write_bytes(raw_bytes)

    guessed_mime, _ = mimetypes.guess_type(safe_name)
    mime_type = guessed_mime or "application/octet-stream"

    return StoredEvidenceArtifact(
        evidence_uuid=ev_uuid,
        safe_filename=safe_name,
        sha256=sha256,
        size_bytes=len(raw_bytes),
        mime_type=mime_type,
        relative_path=relative_path,
    )


def save_derived_records(
    case_id: str,
    evidence_uuid: str,
    payload: dict[str, Any],
) -> str:
    """Save parser-derived structured JSON separately from original immutable bytes."""
    safe_case = _sanitize_segment(case_id)
    safe_ev = _sanitize_segment(evidence_uuid)
    rel_path = (Path("derived") / safe_case / safe_ev / "parsed.json").as_posix()
    target = _resolve_within_storage(rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return rel_path


def save_report_bytes(
    case_id: str,
    report_filename: str,
    pdf_bytes: bytes,
) -> tuple[str, str]:
    """Persist generated PDF report under backend/storage/reports/{case_id}/ and mirror to REPORTS_DIR."""
    safe_case = _sanitize_segment(case_id)
    safe_name = sanitize_filename(report_filename)
    rel_path = (Path("reports") / safe_case / safe_name).as_posix()
    target = _resolve_within_storage(rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(pdf_bytes)

    # Also mirror to legacy REPORTS_DIR for backwards compatibility with existing scripts
    settings.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (settings.REPORTS_DIR / safe_name).write_bytes(pdf_bytes)
    return rel_path, compute_sha256_bytes(pdf_bytes)


def load_stored_bytes(relative_path: str) -> bytes:
    """Read preserved bytes safely from a relative path within backend/storage/."""
    target = _resolve_within_storage(relative_path)
    return target.read_bytes()


def stored_file_exists(relative_path: str | None) -> bool:
    """Check whether a storage-relative path resolves inside storage and exists on disk."""
    if not relative_path:
        return False
    try:
        return _resolve_within_storage(relative_path).is_file()
    except ValueError:
        return False


def verify_stored_hash(relative_path: str, expected_sha256: str) -> bool:
    """Re-hash preserved original bytes on disk and compare with database SHA-256."""
    try:
        path = _resolve_within_storage(relative_path)
    except ValueError:
        return False
    if not path.is_file():
        return False
    return compute_sha256_file(path) == expected_sha256


def get_storage_path_for_internal_use(relative_path: str) -> Path:
    """Internal helper to resolve a storage-relative path into a local Path (never expose via API)."""
    return _resolve_within_storage(relative_path)


def create_isolated_whatsapp_workdir(case_id: str, run_tag: str | None = None) -> Path:
    """Allocate a clean temporary processing folder under backend/storage/temp/."""
    safe_case = _sanitize_segment(case_id)
    tag = _sanitize_segment(run_tag or str(uuid.uuid4()))
    rel = Path("temp") / f"wts_{safe_case}_{tag}"
    target = _resolve_within_storage(rel.as_posix())
    target.mkdir(parents=True, exist_ok=True)
    return target
