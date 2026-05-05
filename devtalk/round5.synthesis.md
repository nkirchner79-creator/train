# Round 5 — Synthesis (validation review)

## Verdict on v0.1.0

**Ship** — codex + claude_code agree (audio-trace bug already fixed in-flight; 429 is environmental). supergrok dissented but was overruled.

## v0.1.1 fixes (apply now, post-tag)

1. **Graceful 429 handling in assistant** (HIGHEST PRIORITY — codex + claude_code).
   `client.py` now wraps `messages.create` in `_create_with_retry` with 3 attempts, `Retry-After` header respect, exponential backoff + jitter, and surfaces a clear `AssistantError` instead of stack trace. `cmd_ask` catches and returns exit 2.

2. **`--trace-audio PATH` CLI flag on `lessons run`** (claude_code). Adds explicit per-invocation trace path; doesn't require shell env. Implies `--no-sound`.

3. **`tests/test_lesson_walkthrough.py` with `walkthrough` marker** (consensus). End-to-end lesson 01 walkthrough: subprocess + DB assertion + audio trace assertion. `pytest.ini` defaults `-m "not walkthrough"` so it's opt-in.

4. **Two silent-fallback fixes** (claude_code, CLAUDE.md compliance).
   - `sounds.py`: simpleaudio import failure now prints to stderr.
   - `config.py`: TOML parse failure narrows to `TOMLDecodeError` and prints to stderr.

5. **Self-validate clears stale audio trace** (codex). `scripts/self_validate.py` unlinks the trace file before each run.

## Disagreements — ruling

- **Highest-leverage fix**: codex/claude_code say 429 retry; supergrok says audio-trace. **Going with majority** — audio fix already shipped; 429 affects mid-lesson grading flow.
- **Should walkthrough land in CI?**: codex says yes (offline-only assertions); supergrok says yes; claude_code says yes scoped to lesson 01. **Implemented as opt-in marker** — runs on demand, not every commit, satisfies all three positions.
- **Pacing of lesson 01**: claude_code says estimate is high; supergrok says it's accurate for seniors. **No change** — operator can adjust per their pace.
