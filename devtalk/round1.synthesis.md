# Round 1 — Synthesis

## Consensus picks (apply)

1. **Add `validate_lesson` tool** (codex + claude_code). Skip `delete_check` / `reorder_sections` / `attach_diagram` (footguns).
2. **Keep two SRS ladders** (codex + claude_code).
3. **Ansible: option (a) — one literacy lesson at `99-ansible-literacy/`** (codex + claude_code), no playbook exercises, 6-8 interview-answer cards.
4. **Tier-2 lesson backbone agreed across panel:** pyATS, NetBox, gNMI, REST API, scrapli, Batfish.

## Sharp edges to fix immediately

- **Card-ID collision** in `generate_exercise` (`tools.py:131`): `abs(hash(...)) % 100000` collides at ~600 cards. Switch to `uuid4().hex[:10]`.
- **Two `except Exception: pass` in `client.py:204,212`** violate CLAUDE.md hard rules and silently swallow DB persistence failures. Replace with narrow `except sqlite3.Error` + stderr log.
- **Two card-authoring paths** (codex): `lesson.toml [[cards]]` AND `content/cards/<slug>.toml`. Pick one. Decision: keep cards in `lesson.toml`; have `generate_exercise` append to `lesson.toml` instead of creating `cards/<slug>.toml`.
- **Prereqs not enforced** (claude_code): `cmd_lessons_next` doesn't check `prereqs`. Add a check.
- **First sharp edge: assistant context bloat** (claude_code) — `read_lesson` returns full body+TOML; tool results truncated at 8K. At lesson 6+ a single read_lesson dominates the budget. Mitigation: ensure `_persist_meta`/`_persist_turn` log nothing huge; for now just trim tool result to 6K.

## Disagreements — ruling

- **SRS unification** (supergrok dissents): two ladders win. Drills need lesson context; cards don't. Different scheduling primitive.
- **Tool surface size** (supergrok wants 4): one (validate_lesson) wins. Mutators on raw-file writes multiply corruption modes.
- **Ansible parity** (supergrok wants parity): one literacy lesson wins. Senior interviews ask vocabulary, not playbook depth.
- **Next SD-WAN lesson**: 3-way split (segmentation / ZTP / app-aware). claude_code's reasoning is strongest (Day-2 automation, REST cross-reference). Going with **app-aware routing policy** as `06-sdwan-app-aware-routing`.

## Round 2 will ask
- Validate the diff for round 1.
- Which Tier-2 next: pyATS, NetBox, gNMI, scrapli, Batfish, REST API — pick the order.
- Concrete drill design for lesson 5 (12 acronym cards may be too dense).
