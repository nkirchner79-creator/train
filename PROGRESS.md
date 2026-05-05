# nettrain — Build Progress

Generated: 2026-05-05T15:25:36Z

## Built and working

| Component | State |
|---|---|
| nettrain CLI | installed (`pip install -e .`) |
| sqlite db    | schema_version=1 at `~/.nettrain/progress.db` |
| sounds       | 7 cue WAVs at `assets/sounds/` (Python-generated sine tones) |
| diagrams     | mermaid sources at `assets/diagrams/`, mmdc rendered |
| ipspace blog | submodule at `vendor/ipspace-blog/` |
| Anthropic    | OAuth-first via `~/.claude/.credentials.json`, env-key fallback |

## Lessons shipped

| slug | track | tier |
|---|---|---|
| 01-netmiko-connect-read | netauto | 1 |
| 02-textfsm-structured-output | netauto | 1 |
| 03-jinja2-render-and-push | netauto | 2 |
| 04-nornir-inventory | netauto | 2 |
| 05-sdwan-omp-tloc-fundamentals | sdwan | 1 |
| 06-rest-api-httpx | netauto | 2 |
| 07-pyats-genie-parse | netauto | 2 |
| 08-netbox-source-of-truth | netauto | 2 |
| 99-ansible-literacy | netauto | 1 |

## DB counts

```json
{
  "lessons": 9,
  "cards_total": 54,
  "cards_due_now": 54,
  "drills_total": 8,
  "sessions": 3,
  "attempts": 12,
  "conversations": 0,
  "source_docs": 0
}
```

## DevTalk iteration log

- Round 1: # Round 1 — Synthesis
- Round 2: # Round 2 — Synthesis
- Round 3: # Round 3 — Synthesis
- Round 5: # Round 5 — Synthesis (validation review)

## Self-validation summary

(see devtalk/validation_review.md, first 1500 chars below)

# Self-Validation Review — Lesson `01-netmiko-connect-read`

## Walkthrough outcome
- exit_code: 0
- elapsed_seconds: 2.6
- session_score: 100.0
- attempts_recorded: 4

## Per-check breakdown
| check_id | grade (0-5) | elapsed_ms |
|---|---|---|
| intro:1 | 5 | 0 |
| intro:2 | 5 | 0 |
| hands-on:1 | 5 | 0 |
| hands-on:2 | 5 | 0 |

## Audio cue firings (from NETTRAIN_AUDIO_TRACE)
```
2026-05-05T11:13:20.205 correct
2026-05-05T11:13:20.206 next_item
2026-05-05T11:13:20.822 correct
2026-05-05T11:13:20.823 next_item
2026-05-05T11:13:20.823 next_section
2026-05-05T11:13:20.840 correct
2026-05-05T11:13:20.840 next_item
2026-05-05T11:13:20.857 correct
2026-05-05T11:13:20.857 next_item
2026-05-05T11:13:20.857 next_section
2026-05-05T11:13:20.872 lesson_complete
2026-05-05T11:13:20.872 streak
2026-05-05T11:13:40.236 correct
2026-05-05T11:13:40.237 next_item
2026-05-05T11:13:40.252 correct
2026-05-05T11:13:40.253 next_item
2026-05-05T11:13:40.253 next_section
2026-05-05T11:13:40.867 correct
2026-05-05T11:13:40.867 next_item
2026-05-05T11:13:40.895 correct
2026-05-05T11:13:40.895 next_item
2026-05-05T11:13:40.895 next_section
2026-05-05T11:13:40.911 lesson_complete
2026-05-05T11:13:40.911 streak

```

## Embedded assistant probe
- query: "What does Netmiko's send_config_set return?"
- elapsed_seconds: 3.9
- exit_code: 1
- response_first_400_chars:
```

```
- stderr_tail:
```
e-packages/anthropic/_base_client.py", line 1146, in request
    raise self._make_status_error_from_response(err.

## Git state

```
tags: v0.1.0
v0.1.1
recent commits:
65a623e nettrain v0.1.1 — post-validation fixes
438ebf4 nettrain v0.1.0 — initial release after 3 devtalk iterations
```

## Backlog (explicit)

- SD-WAN lessons 6+ (segmentation, app-aware routing, policy)
- IETF SD-WAN draft ingestion (RFC 9543 + active drafts)
- NetClaw skill mapping for tiers 2–4 (currently 8 of ~112 covered)
- Replace placeholder sine-wave sounds with curated CC0 effects
- Containerlab integration tests (RUN_LAB=1)
- Anki export pipeline

## Next-morning action

Run `nettrain doctor` to confirm green state, then `nettrain lessons run 01-netmiko-connect-read` to step through the full flow with sound enabled.

## v0.2 borrow targets (researched, deferred)

After two GitHub research passes, `nettrain`'s combo of CLI + lesson DSL + multi-kind autograding + SRS + LLM tutor is genuinely novel — no wholesale-replacement candidate exists. But three projects have patterns worth lifting in v0.2:

- **HKUDS/DeepTutor** (Apache-2.0, 23.3k★): "tutorbot" interactive mode — 100% LLM-driven sessions where the assistant teaches a topic without a scripted TOML lesson. Operator explicitly wants this. Add as `nettrain tutor <topic>` command in v0.2. Skip their SKILL.md persona DSL — operator said no personas.
- **CAHLR/OATutor** (MIT, Berkeley): 3-tier autograder pattern (arithmetic / numeric / string). Already have regex/exact/pytest; add `numeric` kind in v0.2 if subnet-math lessons land.
- **open-spaced-repetition/py-fsrs** (MIT): FSRS is a measurably better algorithm than SM-2. Same interface shape; should be a near-drop-in swap.

## Next-morning action

```bash
cd ~/network-automation-training && source .venv/bin/activate
nettrain doctor                                       # confirm green
nettrain lessons run 01-netmiko-connect-read          # full UX with sound
nettrain lessons next                                 # auto-pick by prereq state
```

If `nettrain ask` hits a 429, wait ~30s and retry — v0.1.1's retry handler will surface a clean message. For long-term independent quota, set `ANTHROPIC_API_KEY` in your shell (the SDK will prefer it over OAuth).

## Known issues (post-v0.1.1)

- Lesson 01 `hands-on:2` still uses `kind = "short"` with a single canonical answer; learner may fail on phrasing. Convert to `regex` in a follow-up edit.
- DeprecationWarning on `datetime.utcnow()` in `srs.py` and `generate_progress_report.py` — Python 3.12 deprecated; switch to `datetime.now(UTC)` in v0.1.2.
- ffmpeg fallback in `setup.sh` was never installed by setup; sounds were synthesized via Python's `wave` module instead. Document or remove the ffmpeg path.
