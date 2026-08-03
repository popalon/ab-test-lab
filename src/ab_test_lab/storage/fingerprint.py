"""Streaming file and deterministic configuration fingerprints."""

import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    """Return SHA-256 for a file read in bounded chunks."""
    if not path.is_file():
        raise FileNotFoundError(f"file does not exist: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(data: dict[str, object]) -> str:
    """Return deterministic strict JSON for persistence and hashing."""
    return json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def canonical_json_sha256(data: dict[str, object]) -> str:
    """Hash a dictionary using canonical UTF-8 JSON."""
    return hashlib.sha256(canonical_json(data).encode("utf-8")).hexdigest()


def parse_json_object(value: str) -> dict[str, object]:
    """Parse persisted JSON and require an object root."""
    parsed = json.loads(value)
    if not isinstance(parsed, dict):
        raise ValueError("persisted JSON root must be an object")
    return parsed
