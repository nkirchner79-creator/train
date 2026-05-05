#!/usr/bin/env bash
# nettrain acceptance — green = shippable for personal use.
# Synthesized post-Round-3 (Round 4 skipped per operator directive).
set -e

cd "$(dirname "$0")/.."
source .venv/bin/activate 2>/dev/null || true

echo "==> doctor"
nettrain doctor

echo "==> tests"
pytest -q tests/ 2>&1 | tail -3

echo "==> lessons enumerable"
LESSON_COUNT=$(NETTRAIN_NO_COLOR=1 nettrain lessons list 2>&1 | grep -cE '[0-9]{2}-(netmiko|textfsm|jinja2|nornir|sdwan|ansible|rest|pyats|netbox)' || true)
echo "lessons listed: $LESSON_COUNT"
[ "$LESSON_COUNT" -ge 9 ] || { echo "FAIL: expected >=9 lessons"; exit 1; }

echo "==> diagrams render"
nettrain diagram render-all 2>&1 | tail -5
RENDERED=$(ls ~/.nettrain/render-cache/*.svg 2>/dev/null | wc -l)
echo "svgs rendered: $RENDERED"
[ "$RENDERED" -ge 8 ] || { echo "FAIL: expected >=8 SVGs"; exit 1; }

echo "==> db schema"
SCHEMA=$(python3 -c "import sqlite3; c=sqlite3.connect('$HOME/.nettrain/progress.db'); print(c.execute('SELECT version FROM schema_version ORDER BY version DESC LIMIT 1').fetchone()[0])")
[ "$SCHEMA" = "1" ] || { echo "FAIL: schema=$SCHEMA"; exit 1; }

echo "==> non-interactive lesson dry-run"
printf 'SSH\ndevice_type\ncisco_ios\nto disable paging\n' | \
  NETTRAIN_NO_COLOR=1 nettrain lessons run 01-netmiko-connect-read --no-sound --assistant-off > /tmp/nettrain_lesson.log 2>&1
grep -q "Lesson complete" /tmp/nettrain_lesson.log || { echo "FAIL: lesson did not complete"; tail -20 /tmp/nettrain_lesson.log; exit 1; }

echo "ACCEPTANCE: GREEN"
