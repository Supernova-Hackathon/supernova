#!/usr/bin/env bash
# C2.6: the fresh-clone test. A new clone, no .env, one command, and the hero path works.
#
# Usage (from anywhere): bash scripts/fresh_clone_test.sh [branch]
#   branch   the branch to clone (default: main)
#   REPO     the repository URL (default: the origin URL of this checkout)
#   PORT     the host port for the test stack (default: 8090, so a running stack on 8080 is not touched)
#   KEEP=1   keep the test stack and the clone at the end, to look at http://localhost:$PORT by hand
# Needs: git, docker (with compose) and curl. Python runs inside the backend container only.
#
# What it does:
#   1. Clone the repository into a new empty folder. No .env file.
#   2. docker compose up --build, as its own compose project (khata-fresh) with its own volume.
#   3. Check that nginx serves the React app.
#   4. Type the Ramesh sentence (POST /api/turn), then save it (POST /api/commit, "tap:save").
#   5. "Refresh": read the balance again, then again after a restart of the stack.
#   PASS: Ramesh Bhai is ₹4,500 (450000 paise) and oil is 18 peti (270000 ml).
#   Exit 0 = PASS, 1 = FAIL, 2 = BLOCKED (a route of another task is not merged yet).
#
# At the end it runs `down -v` on the khata-fresh project only. That removes the volume this test made,
# never the volume of your own stack.

set -euo pipefail

BRANCH="${1:-main}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
REPO="${REPO:-$(git -C "${HERE}" remote get-url origin)}"
PORT="${PORT:-8090}"
PROJECT="khata-fresh"
API="http://localhost:${PORT}/api"
SENTENCE="Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"
WORK="$(mktemp -d)"
CLONE="${WORK}/supernova"

fail() {
  echo "FAIL: $*" >&2
  echo "If this fails, stop all other work and tell the team (C2.6)." >&2
  exit 1
}

# A route of another task is not merged yet. Not a defect of the build: exit 2, not 1.
blocked() {
  echo "BLOCKED: $*" >&2
  exit 2
}

dc() {
  (cd "${CLONE}" && PORT="${PORT}" docker compose -p "${PROJECT}" "$@")
}

cleanup() {
  if [ "${KEEP:-0}" = "1" ]; then
    echo "KEEP=1: the stack runs on http://localhost:${PORT}. Clone: ${CLONE}"
    echo "Stop it with: (cd '${CLONE}' && docker compose -p ${PROJECT} down -v)"
    return
  fi
  if [ -d "${CLONE}" ]; then
    dc down -v --remove-orphans >/dev/null 2>&1 || true
  fi
  rm -rf "${WORK}"
}
trap cleanup EXIT

# Read one value from JSON on stdin with Python inside the backend container.
json() {
  dc exec -T backend python -c "import json, sys; d = json.load(sys.stdin); print($1)"
}

wait_for_api() {
  for _ in $(seq 1 120); do
    if curl -fsS "${API}/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  fail "the API did not answer on ${API}/health within 120 s"
}

check_values() {
  local label="$1" balance oil
  balance="$(curl -fsS "${API}/customers" | json "next(c['balance_paise'] for c in d if c['id'] == 'c_ramesh')")"
  oil="$(curl -fsS "${API}/products" | json "next(p['stock_base'] for p in d if p['id'] == 'p_oil')")"
  echo "   ${label}: Ramesh ${balance} paise, oil ${oil} ml"
  [ "${balance}" = "450000" ] || fail "${label}: Ramesh Bhai is ${balance} paise, expected 450000 (₹4,500)"
  [ "${oil}" = "270000" ] || fail "${label}: oil is ${oil} ml, expected 270000 (18 peti)"
}

echo "== 1. clone ${REPO} (${BRANCH}) into ${CLONE}"
git clone --quiet --depth 1 --branch "${BRANCH}" "${REPO}" "${CLONE}"
[ ! -e "${CLONE}/.env" ] || fail "the clone has a .env file; the test needs none"

echo "== 2. docker compose up --build (project ${PROJECT}, port ${PORT}, no .env)"
if curl -fsS "${API}/health" >/dev/null 2>&1; then
  fail "port ${PORT} is already in use. Set PORT to a free port."
fi
dc up -d --build
wait_for_api

echo "== 3. nginx serves the React app"
curl -fsS "http://localhost:${PORT}/" | grep -q "<title>Hands-Free Khata</title>" ||
  fail "http://localhost:${PORT}/ is not the React app"

echo "== 4. type the Ramesh sentence and save it"
status="$(curl -sS -o "${WORK}/turn.json" -w '%{http_code}' -X POST "${API}/turn" \
  -H 'Content-Type: application/json' \
  -d "{\"text\": \"${SENTENCE}\", \"language_hint\": \"gu\", \"source\": \"typed\", \"stt_provider\": \"typed\"}")"
[ "${status}" != "404" ] || blocked "POST /api/turn does not exist yet. Run this again after B2.5 is merged."
[ "${status}" = "200" ] || fail "POST /api/turn returned HTTP ${status}: $(cat "${WORK}/turn.json")"
action="$(json "d['action']" <"${WORK}/turn.json")"
[ "${action}" = "confirm" ] || fail "the turn answered '${action}', expected 'confirm': $(cat "${WORK}/turn.json")"
draft_id="$(json "d['draft']['draft_id']" <"${WORK}/turn.json")"
after="$(json "d['draft']['balance_after_paise']" <"${WORK}/turn.json")"
echo "   draft ${draft_id}: balance after ${after} paise"
[ "${after}" = "450000" ] || fail "the confirm card would show ${after} paise, expected 450000"

status="$(curl -sS -o "${WORK}/commit.json" -w '%{http_code}' -X POST "${API}/commit" \
  -H 'Content-Type: application/json' \
  -d "{\"draft_id\": \"${draft_id}\", \"confirm_text\": \"tap:save\", \"source\": \"typed\"}")"
[ "${status}" = "200" ] || fail "POST /api/commit returned HTTP ${status}: $(cat "${WORK}/commit.json")"

echo "== 5. refresh, then restart the stack"
check_values "after save"
dc restart
wait_for_api
check_values "after restart"

echo "PASS: fresh clone of ${BRANCH} with no .env. Ramesh Bhai is ₹4,500 and oil is 18 peti after save and restart."
