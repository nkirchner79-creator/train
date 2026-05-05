# Round 2 — Synthesis

## Apply (consensus)

1. **Fix `_generate_exercise` deck hardcode bug** — add optional `deck` arg, default to slug. (codex + claude_code).
2. **Strengthen `validate_lesson`** with: slug/path match, duplicate section/check IDs, prereq existence, missing `deck` on cards, malformed `"""` (codex + claude_code).
3. **Drop external-deck import path** in `cli.py:_bootstrap_lessons` and `lesson_loader.load_cards_decks`. Cards live in lesson.toml only (codex).
4. **Drill schema gains `fixtures: list[str]`** for parameterized re-runs (codex + claude_code).
5. **Rename deck `sdwan-acronyms` → `sdwan-fundamentals`** (claude_code).
6. **Add `validate_lesson` step to `modify_lesson` flow** so failed validation rolls back / surfaces (codex's "transactional write" — partial implementation).
7. **Tool surface stays at 7** — no `lint_lesson` (codex + claude_code; supergrok overruled).

## Tier-2 next 3 — final order

Two of three (codex + claude_code) picked REST first; two of three picked pyATS second. NetBox vs scrapli: codex picked NetBox third, claude_code picked scrapli third with explicit "drop scrapli if forced." Going with **REST → pyATS → NetBox** because NetBox's interview-frequency exceeds scrapli's, and scrapli is too close to lesson 01 (Netmiko).

- `06-rest-api-httpx` (Tier 2, netauto)
- `07-pyats-genie-parse` (Tier 2, netauto)
- `08-netbox-source-of-truth` (Tier 2, netauto)

## SD-WAN second lesson

App-aware routing wins; codex concedes. Adding 2 cards: SLA inputs (codex) and fallback behaviour (claude_code/supergrok).

- `06-sdwan-app-aware-routing` (Tier 1, sdwan) — write in Round 3 phase

## Card density

Don't split deck `sdwan-fundamentals`. claude_code's argument: 12 cards is one coherent study unit; splitting fragments scheduling.

## Drill design

(b) parameterized fixtures becomes the default for parser/tool lessons. (c) "fix broken config" reserved for Tier-3+ config/policy lessons.
