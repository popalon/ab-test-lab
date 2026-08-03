# Deployment

## Local installation

Clone or unpack the repository, enter its root, and create an isolated virtual
environment. The application is designed for local analyst use.

## Python requirements

Python 3.12 or newer is supported. CI covers 3.12, 3.13, and 3.14. Docker uses
Python 3.14 slim.

## Development installation

```bash
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[dev,ui]'
```

## Running Streamlit

```bash
.venv/bin/python -m streamlit run src/ab_test_lab/ui/app.py
```

The default address is `http://localhost:8501`.

## Running CLI

```bash
.venv/bin/python -m ab_test_lab --help
.venv/bin/python -m ab_test_lab validate data/demo/experiment.csv
```

CLI and UI use the same Python validation, analysis, and registry APIs.

## Docker build

```bash
docker build -t ab-test-lab:1.0.0 .
```

The image installs runtime and UI dependencies, not development tools. It does
not copy the host virtual environment or runtime database.

## Docker Compose

```bash
docker compose up --build
```

Compose binds port 8501 and mounts `./data` plus `./reports` into the container.

## Healthcheck

```bash
curl --fail http://localhost:8501/_stcore/health
```

Docker and Compose use the same endpoint. A healthy response has HTTP 200 and
body `ok`.

## Data volumes

`./data:/app/data` contains the local registry, uploads, processed JSON, and demo
CSV. These bind-mounted files are user data; review filesystem permissions and
backup policy before use.

## Database persistence

Compose sets `AB_TEST_LAB_DATABASE=/app/data/ab_test_lab.duckdb`. The file
survives container replacement because `/app/data` is bind-mounted. DuckDB stores
metadata and analysis JSON, not source CSV rows.

## Reports persistence

Standalone HTML reports are written under `/app/reports`, mapped to `./reports`.
They survive container replacement and can be opened without a running server.

## Stopping the application

```bash
docker compose down
```

This removes the container/network but not bind-mounted local data.

## Rebuilding

```bash
docker compose build --no-cache
docker compose up
```

Use a clean build when checking dependency or packaging changes. Back up the
database first when moving between application versions.

## Changing host port

Change only the host side in `compose.yaml`, for example `8502:8501`. The
container and healthcheck remain on 8501.

## AB_TEST_LAB_DATABASE

For a local process:

```bash
AB_TEST_LAB_DATABASE=/absolute/local/path/registry.duckdb \
  .venv/bin/python -m streamlit run src/ab_test_lab/ui/app.py
```

The application does not load `.env` automatically. Do not expose environment
values in screenshots or issue reports.

## Linux permissions and UID 1000

The container runs as `appuser` with UID 1000. Bind-mounted `data` and `reports`
must be writable by that UID. On hosts using another ownership model, prepare
directories with an appropriate group/ACL rather than running the container as
root.

## Backing up DuckDB

Stop writers first, then copy the database and any adjacent WAL file together:

```bash
docker compose down
cp data/ab_test_lab.duckdb /secure/backup/location/
```

Do not commit backups to Git. Preserve source CSV separately if future
recalculation is required.

## Restoring DuckDB

Stop the application, retain a copy of the current file, restore the backup to
the configured path, confirm UID 1000 can read/write it, then start and inspect
history. Do not combine files from different snapshots.

## Troubleshooting

- **Permission denied:** verify host ownership/ACL for `data` and `reports`.
- **Port in use:** change the host-side Compose port.
- **Unhealthy container:** inspect `docker compose logs` and query the health URL.
- **Database locked:** stop other local processes; no multi-user concurrency is
  guaranteed.
- **Missing source CSV:** saved JSON/HTML remains reviewable, but recalculation
  needs the original bytes.
- **Missing template:** rebuild the wheel/image and verify package resources.

## Container limitations

The image is a convenience for reproducible local execution, not a hardened
production image. It has no process supervisor beyond Docker init, horizontal
scaling contract, remote storage integration, or automated database migration
backup.

## Security limitations

There is no authentication or authorization. Do not publish the Streamlit port
directly. A public deployment would require a reverse proxy, TLS, authentication,
access control, rate limits, monitoring, patching, and a reviewed threat model.
Docker socket access is neither required nor mounted. The application requires
no secrets, and CSV/DuckDB files remain local user data.
