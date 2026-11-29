#!/usr/bin/env bash
# A2.7: the ledger data stays after `docker compose restart` and after `down` + `up` (no -v).
#
# Usage (from the repo root): bash scripts/check_persistence.sh
# Needs: docker (with compose) and curl. Python runs inside the backend container only.
#
# It commits fixture #1 (PLAN.md section 6.2) through POST /api/commit, then reads the balance of
# Ramesh Bhai again after each restart. On a freshly seeded volume the balance is 450000 paise.
# It never runs `down -v`, so the existing data of the volume is kept.

set -euo pipefail

cd "$(dirname "$0")/.."

PORT="${PORT:-8080}"
API="http://localhost:${PORT}/api"
DRAFT_ID="d_persist_$(date +%s)"
HERO_DELTA=325000 # +370000 credit (2 peti oil) - 45000 cash

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

wait_for_api() {
  for _ in $(seq 1 60); do
    if curl -fsS "${API}/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  fail "the API did not answer on ${API}/health within 60 s"
}

ramesh_balance() {
  curl -fsS "${API}/customers" | docker compose exec -T backend python -c \
    "import json, sys; print(next(c['balance_paise'] for c in json.load(sys.stdin) if c['id'] == 'c_ramesh'))"
}

echo "== start the stack"
docker compose up -d --build
wait_for_api

echo "== store fixture #1 as draft ${DRAFT_ID}"
docker compose exec -T backend python - "${DRAFT_ID}" <<'PY'
import sys
from pathlib import Path

from app.contracts.models import Draft
from app.ledger import repo

hero = Draft.model_validate_json(Path("app/fixtures/hero_draft.json").read_text(encoding="utf-8"))
repo.put_draft(hero.model_copy(update={"draft_id": sys.argv[1]}))
PY

before="$(ramesh_balance)"
echo "   balance before the commit: ${before}"

echo "== commit through POST /api/commit"
status="$(curl -sS -o /tmp/khata_commit.json -w '%{http_code}' -X POST "${API}/commit" \
  -H 'Content-Type: application/json' \
  -d "{\"draft_id\": \"${DRAFT_ID}\", \"confirm_text\": \"haan\", \"source\": \"typed\"}")"
[ "${status}" = "200" ] || fail "commit returned HTTP ${status}: $(cat /tmp/khata_commit.json)"

expected=$((before + HERO_DELTA))
after_commit="$(ramesh_balance)"
echo "   balance after the commit:  ${after_commit} (expected ${expected})"
[ "${after_commit}" = "${expected}" ] || fail "the commit did not change the balance as expected"

echo "== docker compose restart"
docker compose restart
wait_for_api
after_restart="$(ramesh_balance)"
echo "   balance after restart:     ${after_restart}"
[ "${after_restart}" = "${expected}" ] || fail "the balance changed after restart"

echo "== docker compose down, then up -d (no -v)"
docker compose down
docker compose up -d
wait_for_api
after_down_up="$(ramesh_balance)"
echo "   balance after down + up:   ${after_down_up}"
[ "${after_down_up}" = "${expected}" ] || fail "the balance changed after down + up (check the volume and -sharedDb)"

echo "PASS: the balance is ${expected} paise after the commit, the restart and down + up."
