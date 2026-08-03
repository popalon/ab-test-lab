"""Idempotent, non-destructive DuckDB schema initialization."""

from datetime import UTC, datetime
from pathlib import Path

import duckdb

CURRENT_SCHEMA_VERSION = 1

TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_versions(
 version INTEGER PRIMARY KEY, applied_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS experiments(
 experiment_id VARCHAR PRIMARY KEY, name VARCHAR NOT NULL, description VARCHAR,
 control_variant VARCHAR NOT NULL, treatment_variant VARCHAR NOT NULL,
 created_at TIMESTAMP NOT NULL, updated_at TIMESTAMP NOT NULL);
CREATE TABLE IF NOT EXISTS datasets(
 dataset_id VARCHAR PRIMARY KEY, experiment_id VARCHAR NOT NULL,
 source_path VARCHAR NOT NULL,
 file_name VARCHAR NOT NULL, sha256 VARCHAR NOT NULL, file_size_bytes BIGINT NOT NULL,
 row_count BIGINT NOT NULL, unique_users BIGINT,
 period_start TIMESTAMP, period_end TIMESTAMP,
 registered_at TIMESTAMP NOT NULL);
CREATE TABLE IF NOT EXISTS analysis_runs(
 run_id VARCHAR PRIMARY KEY, experiment_id VARCHAR NOT NULL,
 dataset_id VARCHAR NOT NULL, analysis_type VARCHAR NOT NULL,
 metric VARCHAR, metric_mode VARCHAR, status VARCHAR NOT NULL,
 decision VARCHAR, configuration_json VARCHAR NOT NULL, result_json VARCHAR,
 validation_status VARCHAR, started_at TIMESTAMP NOT NULL, completed_at TIMESTAMP,
 duration_ms BIGINT, error_message VARCHAR, code_version VARCHAR,
 python_version VARCHAR NOT NULL, platform VARCHAR NOT NULL,
 package_versions_json VARCHAR NOT NULL);
CREATE TABLE IF NOT EXISTS artifacts(
 artifact_id VARCHAR PRIMARY KEY, run_id VARCHAR NOT NULL,
 artifact_type VARCHAR NOT NULL,
 path VARCHAR NOT NULL, sha256 VARCHAR NOT NULL, created_at TIMESTAMP NOT NULL);
CREATE INDEX IF NOT EXISTS idx_datasets_experiment ON datasets(experiment_id);
CREATE INDEX IF NOT EXISTS idx_runs_experiment ON analysis_runs(experiment_id);
CREATE INDEX IF NOT EXISTS idx_runs_dataset ON analysis_runs(dataset_id);
CREATE INDEX IF NOT EXISTS idx_runs_started ON analysis_runs(started_at);
CREATE INDEX IF NOT EXISTS idx_artifacts_run ON artifacts(run_id);
"""


def initialize_database(path: Path) -> None:
    """Create schema version 1 or verify an existing compatible database."""
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(path))
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_versions"
            "(version INTEGER PRIMARY KEY, applied_at TIMESTAMP)"
        )
        row = connection.execute("SELECT MAX(version) FROM schema_versions").fetchone()
        existing = int(row[0]) if row and row[0] is not None else 0
        if existing > CURRENT_SCHEMA_VERSION:
            raise RuntimeError(
                f"database schema version {existing} is newer than supported "
                f"version {CURRENT_SCHEMA_VERSION}"
            )
        connection.begin()
        try:
            connection.execute(TABLE_SQL)
            if existing == 0:
                connection.execute(
                    "INSERT INTO schema_versions VALUES (?, ?)",
                    [CURRENT_SCHEMA_VERSION, datetime.now(UTC).replace(tzinfo=None)],
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
    finally:
        connection.close()
