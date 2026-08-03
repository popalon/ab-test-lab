#!/usr/bin/env bash
set -euo pipefail

IMAGE="ab-test-lab:1.0.0"
CONTAINER="ab-test-lab-smoke-$$"
DATA_VOLUME="ab-test-lab-smoke-data-$$"
REPORTS_VOLUME="ab-test-lab-smoke-reports-$$"

cleanup() {
    docker rm --force "${CONTAINER}" >/dev/null 2>&1 || true
    docker volume rm "${DATA_VOLUME}" "${REPORTS_VOLUME}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker build -t "${IMAGE}" .
docker volume create "${DATA_VOLUME}" >/dev/null
docker volume create "${REPORTS_VOLUME}" >/dev/null
docker run --detach --init \
    --name "${CONTAINER}" \
    --publish 8502:8501 \
    --env AB_TEST_LAB_DATABASE=/app/data/smoke.duckdb \
    --mount "type=volume,source=${DATA_VOLUME},target=/app/data" \
    --mount "type=volume,source=${REPORTS_VOLUME},target=/app/reports" \
    "${IMAGE}" >/dev/null

for _attempt in $(seq 1 60); do
    status=$(docker inspect --format '{{.State.Health.Status}}' "${CONTAINER}")
    if [[ "${status}" == "healthy" ]]; then
        break
    fi
    if [[ "${status}" == "unhealthy" ]]; then
        docker logs "${CONTAINER}"
        exit 1
    fi
    sleep 1
done

[[ "$(docker inspect --format '{{.State.Health.Status}}' "${CONTAINER}")" == "healthy" ]]
[[ "$(docker exec "${CONTAINER}" id -u)" != "0" ]]
docker exec "${CONTAINER}" sh -c 'touch /app/data/write-test /app/reports/write-test'
docker exec "${CONTAINER}" python -c \
    'from pathlib import Path; from ab_test_lab.storage.schema import initialize_database; initialize_database(Path("/app/data/smoke.duckdb"))'
docker exec "${CONTAINER}" test -s /app/data/smoke.duckdb

HEALTH_BODY=$(curl --fail --silent http://127.0.0.1:8502/_stcore/health)
[[ "${HEALTH_BODY}" == *ok* ]]
HEALTH_STATUS=$(curl --silent --output /dev/null --write-out '%{http_code}' http://127.0.0.1:8502/_stcore/health)
ROOT_STATUS=$(curl --silent --output /dev/null --write-out '%{http_code}' http://127.0.0.1:8502/)
[[ "${HEALTH_STATUS}" == "200" ]]
[[ "${ROOT_STATUS}" == "200" ]]

echo "Docker smoke PASSED"
echo "Container UID: $(docker exec "${CONTAINER}" id -u)"
echo "Health HTTP status: ${HEALTH_STATUS}"
echo "Root HTTP status: ${ROOT_STATUS}"
echo "DuckDB created: /app/data/smoke.duckdb"
