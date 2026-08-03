import hashlib
from pathlib import Path

import pytest

from ab_test_lab.storage.fingerprint import canonical_json_sha256, sha256_file


def test_file_hashes_and_missing_path(tmp_path: Path) -> None:
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    first.write_bytes(b"hello")
    second.write_bytes(b"hello")
    assert sha256_file(first) == hashlib.sha256(b"hello").hexdigest()
    assert sha256_file(first) == sha256_file(second)
    second.write_bytes(b"changed")
    assert sha256_file(first) != sha256_file(second)
    empty = tmp_path / "empty"
    empty.write_bytes(b"")
    assert sha256_file(empty) == hashlib.sha256(b"").hexdigest()
    with pytest.raises(FileNotFoundError):
        sha256_file(tmp_path / "missing")


def test_canonical_json_hash_is_order_independent_and_strict() -> None:
    assert canonical_json_sha256({"a": 1, "b": 2}) == canonical_json_sha256(
        {"b": 2, "a": 1}
    )
    with pytest.raises(ValueError):
        canonical_json_sha256({"bad": float("nan")})
