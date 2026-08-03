from pathlib import Path

import duckdb
import pytest

from ab_test_lab.storage.schema import CURRENT_SCHEMA_VERSION, initialize_database


def test_initialize_is_idempotent_and_creates_schema(tmp_path: Path) -> None:
    database = tmp_path / "registry.duckdb"
    initialize_database(database)
    initialize_database(database)
    with duckdb.connect(str(database)) as connection:
        assert (
            connection.execute("SELECT MAX(version) FROM schema_versions").fetchone()[0]
            == CURRENT_SCHEMA_VERSION
        )
        tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
    assert {"experiments", "datasets", "analysis_runs", "artifacts"} <= tables


def test_newer_schema_is_rejected(tmp_path: Path) -> None:
    database = tmp_path / "newer.duckdb"
    initialize_database(database)
    with duckdb.connect(str(database)) as connection:
        connection.execute("INSERT INTO schema_versions VALUES (99, CURRENT_TIMESTAMP)")
    with pytest.raises(RuntimeError, match="newer"):
        initialize_database(database)
