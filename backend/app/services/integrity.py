"""Evidence integrity hashing and immutable file preservation utilities."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

CHUNK_SIZE = 65536
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]")


def compute_sha256_bytes(data: bytes) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def compute_sha256_file(file_path: Path) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of a file without loading it all into memory."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def sanitize_filename(filename: str) -> str:
    """Return a safe basename without path traversal characters."""
    base = Path(filename).name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned or "evidence_file.txt"


def preserve_evidence_bytes(
    filename: str,
    raw_bytes: bytes,
    target_dir: Path,
) -> tuple[Path, str]:
    """
    Persist uploaded evidence bytes untouched into target_dir and return (saved_path, sha256).
    If a file with the same name already exists in target_dir, disambiguate with a numeric suffix
    so existing evidence is never overwritten.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = sanitize_filename(filename)
    dest_path = target_dir / safe_name

    if dest_path.exists():
        stem = dest_path.stem
        suffix = dest_path.suffix
        counter = 1
        while dest_path.exists():
            dest_path = target_dir / f"{stem}_{counter}{suffix}"
            counter += 1

    dest_path.write_bytes(raw_bytes)
    sha256 = compute_sha256_bytes(raw_bytes)
    return dest_path, sha256


def verify_file_integrity(file_path: Path, expected_sha256: str) -> bool:
    """Verify that file_path on disk still matches expected_sha256."""
    if not file_path.exists() or not file_path.is_file():
        return False
    return compute_sha256_file(file_path) == expected_sha256.lower()
