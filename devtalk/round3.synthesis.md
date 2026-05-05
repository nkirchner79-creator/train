# Round 3 — Synthesis

## Apply (consensus)

### Content fixes (one per lesson)
- **06 REST**: split vManage auth out from DNAC/NetBox shape — vManage uses JSESSIONID + X-XSRF-TOKEN (codex). Add rate-limiting note (supergrok).
- **07 pyATS**: distinguish "no parser coverage" from "parser exists, output empty" (codex).
- **08 NetBox**: remove "BGP neighbors (custom field)" as default SoT pattern — present as extension only (codex). Align `08-c4` drift type names with body.md table verbatim (claude_code).

### Grader fragility (claude_code, critical)
- `06 pagination:2` answer "429" with kind=short fails on "429 Too Many Requests" → switch to **regex** with pattern `429`.
- `07 testbed:2` answer "load" with kind=short fails on "genie.testbed.load" → switch to **regex** with pattern `\\bload\\b`.

### Card rebalance for lesson 08 (unanimous)
Drop `08-c2` (custom fields) and `08-c6` (Device vs VM). Add:
- "What does drift cost an organization?" → outage windows + compliance failures + automation tool failures
- "Name 3 SoT failure modes" → stale / incomplete / schema mismatch

### Citations (one per lesson)
- 06: `tenacity` (claude_code) + Catalyst Center auth doc (codex)
- 07: Genie feature browser (claude_code) + pyATS parsing doc (codex)
- 08: RFC 8345 (claude_code) + NetBox REST API doc (codex)

### Drill design (unanimous)
- Cycle order: **progressive** (easy→hard) then round-robin once exhausted
- Fixture text: one-liner; allow 2-3 lines if scenario requires
- `validate_lesson`: enforce `len(fixtures) >= 2` if drill declares fixtures

### Quickfire charter (unanimous)
Add `content/decks/interview-quickfire.md` — every card is a 30-second interview answer; tool-comparison or "when would you use X" shape; no pure definitions.

### Behavior bug codex flagged
**`fixtures` is dead code today** — declared in TOML/model but neither runner nor CLI nor SRS consumes it. Fix: pass fixture as additional context to grader; track `fixture_index` per drill row.

## Disagreements — ruling
- **Tier 05**: codex + claude_code keep Tier 1 (foundational vocabulary, not implementation); supergrok wants Tier 2. Side with majority.
- **Fixture text length**: codex 2-4 line, claude_code one-line. Compromise: one-line default, allow up to 3 lines.

## Skipped
- Round 4 — operator directive to proceed straight to commit/tag.
