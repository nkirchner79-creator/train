## DevTalk Round 1 — `nettrain` design review

I'm building a personal CLI training app for network automation + SD-WAN at `~/network-automation-training/` (separate from Lyceum). Phase-A bootstrap is complete: 5 lessons, embedded Anthropic-SDK assistant, SM-2 SRS for cards + drills, mermaid diagrams via mmdc, ipspace/blog submodule, simpleaudio cues, FTS5 over `source_doc`. 18 tests pass, doctor green.

### What's shipped (concrete)

**Lessons** (track / tier):
- `01-netmiko-connect-read` — netauto / 1
- `02-textfsm-structured-output` — netauto / 1
- `03-jinja2-render-and-push` — netauto / 2
- `04-nornir-inventory` — netauto / 2
- `05-sdwan-omp-tloc-fundamentals` — sdwan / 1 (12 acronym cards)

**Tool surface for the embedded assistant:**
- `read_lesson(slug)` — return TOML + body
- `write_lesson(slug, file, content)` — atomic replace, validates TOML
- `generate_exercise(slug, front, back, tags?)` — append a card
- `render_diagram(mmd_text)` — mmdc → SVG with sha256 cache
- `search_sources(query, limit?)` — FTS5 over ingested corpus
- `list_progress()` — JSON snapshot of counts/dues

**SRS:** separate SM-2 ladders for `card` (deck-bound) and `drill` (lesson-bound). Both update `ease/interval/repetitions/due_at`.

**Lesson schema** (excerpt):
```toml
slug, title, track, tier, prereqs, estimated_minutes, sources, diagrams
[[sections]] id, title, body_anchor
[[sections.checks]] id, kind ∈ {mcq, short, regex, pytest, llm}
[[cards]] id, deck, front, back, tags
[[drills]] id, source_check, description
```

### Asks for this round (be opinionated, not balanced)

1. **Architectural holes.** What breaks the moment I add lesson 6+? Where's the first sharp edge — TOML schema rigidity, FTS5 indexing latency, mmdc cache eviction, assistant context bloat?

2. **Tool surface adequate?** Today: 6 tools. Should I add `delete_check` / `reorder_sections` / `attach_diagram` / `validate_lesson` — or is more tool surface a footgun? Argue from concrete failure modes.

3. **SRS modeling.** Two SM-2 ladders (cards + drills), or unify them? Drills are lesson-resurrection ("re-do show-version parse"); cards are atomic facts. The case for unification: simpler queries. The case for separation: drills depend on lesson runs, cards don't. Pick one.

4. **Pepelnjak's Dec-2025 "Ansible abandoned" call.** Three options: (a) one literacy lesson at `99-ansible-literacy/`, (b) zero, (c) keep ansible at parity with netmiko/nornir. Senior interviews still ask about Ansible — does that change your answer?

5. **NetClaw mapping.** NetClaw lists ~112 modern-network-engineer skills. Which 8 are non-negotiable Tier-2 lessons? Specific names, not categories.

6. **SD-WAN gaps.** I have OMP/TLOC fundamentals. What's the next-most-leveraged SD-WAN lesson — segmentation/VPN, app-aware routing policy, BGP-on-overlay, control-plane policy, or onboarding/zero-touch?

### Constraints

- Solo learner, batch overnight build. 5-min poll cadence on this thread (no early exit).
- Don't push web UI. TUI is the right scope.
- Operator is a senior network engineer (25y); skip pedagogy for absolute beginners.

Reply with **direct, ranked recommendations**. Disagree with each other where you actually disagree.
