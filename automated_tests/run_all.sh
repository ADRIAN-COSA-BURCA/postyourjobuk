#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
COMPOSE_FILE="$SCRIPT_DIR/docker-compose.test.yml"

cleanup() {
    echo ""
    echo ">>> Tearing down isolated Docker test containers..."
    docker compose -f "$COMPOSE_FILE" down -v >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "========================================================================"
echo "  PostYourJobUK — Isolated Automated Test Suite (AT01–AT24)"
echo "========================================================================"
echo "Started: $(date -u +"%Y-%m-%dT%H:%M:%SZ")"

echo ""
echo ">>> [Setup] Building & starting isolated test-db + test-web containers..."
docker compose -f "$COMPOSE_FILE" up -d --build

echo ">>> [Setup] Waiting for test-web (http://127.0.0.1:18080/api/health)..."
for i in $(seq 1 30); do
    if curl -sf http://127.0.0.1:18080/api/health >/dev/null 2>&1; then
        echo ">>> [Setup] test-web is healthy!"
        break
    fi
    sleep 1
done

echo ""
echo ">>> [Layer 1] Running Python AI Pipeline & Grounding Gate (AT01–AT08)..."
T1_START=$(date +%s.%N)
python3 -m pytest "$SCRIPT_DIR/python/test_ai_pipeline.py" -v
T1_END=$(date +%s.%N)

echo ""
echo ">>> [Layer 2] Running PHPUnit Core, Security & Model Integration (AT09–AT18)..."
T2_START=$(date +%s.%N)
docker exec pyj_test_web phpunit --bootstrap /var/www/html/automated_tests/php/bootstrap_test.php /var/www/html/automated_tests/php/SecurityAndModelTest.php
T2_END=$(date +%s.%N)

echo ""
echo ">>> [Layer 3A] Running HTTP REST API Security & BOLA Suite (AT19–AT23)..."
T3_START=$(date +%s.%N)
TEST_WEB_URL="http://127.0.0.1:18080" python3 -m pytest "$SCRIPT_DIR/api/test_http_endpoints.py" -v
T3_END=$(date +%s.%N)

echo ""
echo ">>> [Layer 3B] Running Client ES6 JS Syntax Verification (AT24)..."
T4_START=$(date +%s.%N)
for f in "$ROOT_DIR"/client/assets/js/*.js; do
    node --check "$f"
    echo "  PASS: $(basename "$f")"
done
T4_END=$(date +%s.%N)

echo ""
echo "========================================================================"
echo "  SUMMARY: 24/24 AUTOMATED TESTS PASSED (AT01–AT24)"
echo "========================================================================"
