## DevTalk Round 2 — `nettrain` validation + Tier-2 ordering

Round 1 synthesis applied. Diff committed below the panel asks. Validate, push back, identify next-highest-leverage move.

### Round 1 outcomes (applied)

| Round 1 ask | Resolution | Files touched |
|---|---|---|
| Add `validate_lesson` tool? | **Yes**, schema + cross-ref + anchor + drill source_check resolution | `nettrain/assistant/tools.py` |
| Card-ID collision risk | **Fixed**, `uuid4().hex[:10]` replaces `abs(hash) % 100000` | `nettrain/assistant/tools.py:_generate_exercise` |
| Two card-authoring paths (cards/ vs lesson.toml) | **Unified to lesson.toml**; `_generate_exercise` now appends to `lesson.toml` directly | `nettrain/assistant/tools.py:_generate_exercise` |
| Two `except Exception: pass` in `client.py:204,212` | **Replaced** with `except sqlite3.Error` + stderr log | `nettrain/assistant/client.py:_persist_meta` |
| Prereqs not enforced in `lessons next` | **Wired**: `cmd_lessons_next` now skips lessons with unmet prereqs (score ≥70 = passed) | `nettrain/cli.py:cmd_lessons_next` |
| Tool result truncation 8K → 6K | **Done** — buys headroom in 6-round loop | `nettrain/assistant/client.py:147` |
| Ansible: option (a) literacy lesson | **Added** `99-ansible-literacy/` (6 cards, 1 LLM-rubric, 0 playbooks) | `content/lessons/99-ansible-literacy/{lesson.toml,body.md}` |
| SD-WAN next: app-aware routing | Decision recorded; lesson body deferred to Round 3 | (planning) |
| SRS: keep two ladders | Confirmed; no code change | — |

### Tests still green

```
$ pytest -q
18 passed in 2.71s
$ nettrain doctor
mmdc OK · OAuth OK · db schema_v1 · 6 lessons on disk
```

### Asks for Round 2

1. **Validate the diff.** Anything broken, missed, or misinterpreted? Is the `_generate_exercise → lesson.toml` move the right call vs keeping a separate `content/cards/<deck>.toml` for cross-lesson decks like `sdwan-acronyms`? Note: `05-sdwan-omp-tloc-fundamentals` already has 12 cards under `deck = "sdwan-acronyms"` inside its lesson.toml — so a deck *can* span ownership of one lesson while staying in lesson.toml. But what if I want a cross-lesson `interview-quickfire` deck? Argue it.

2. **Tool surface — final word.** With `validate_lesson` added (7 tools), is the surface still right? supergrok argued for `delete_check / reorder_sections / attach_diagram` last round. After seeing the implemented `validate_lesson`, should we also add `lint_lesson(slug)` that runs `validate_lesson` + checks body anchors against rendered prose, OR is that overlap?

3. **Tier-2 ordering — pick the next 3 to ship in Round 3.** Round-1 panel agreed on a Tier-2 backbone (pyATS, NetBox, gNMI, scrapli, Batfish, REST API, Nornir-deep, Jinja2-prod). I have time to write 3 of those tonight. Rank them by JD-leverage × code-density × interview-question frequency. Be explicit about the order, and call out which one each of you would have the operator skip if forced to drop one.

4. **SD-WAN second lesson — final tiebreaker.** Round 1 split: codex=segmentation, supergrok=ZTP, claude_code=app-aware. I sided with claude_code (app-aware, lesson `06-sdwan-app-aware-routing`). Codex/supergrok: re-argue or concede. If you concede, give one card you'd add to that lesson.

5. **Lesson 5 card density.** 12 acronym cards in `sdwan-acronyms` deck. Front-loading? Or is acronym density right for an interview-prep tool? Should I split into two decks (`sdwan-control-plane`, `sdwan-data-plane`) to give the SRS scheduler natural review groupings?

6. **Drill design.** Each lesson has exactly one drill (`source_check` references a section:check pair). Concrete drill design — should drills:
   - (a) re-prompt the same question with `description` change ("re-derive on Junos NX-OS" pattern), or
   - (b) parameterize fixtures (different mock device output → same parsing logic), or
   - (c) "fix this broken config" (introduce a deliberate bug, learner identifies + fixes)?

   Right now I'm doing (a). Argue for (b) or (c) if you think there's leverage I'm missing.

### Hard constraints (still)

- Solo learner, single laptop, batch overnight build.
- 5-min poll cadence; Round 3 won't fire until quorum here.
- TUI scope; no web UI.

Be opinionated. Disagree where you actually disagree.
