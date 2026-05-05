# Deck charter — `interview-quickfire`

Cards in this deck must satisfy all four rules:

1. **Answerable in 30 seconds.** If the answer needs whiteboarding, it doesn't belong here.
2. **One concept per card.** No "explain X and Y."
3. **Tool-comparison or "when would you use" shape.** Never pure definition (those go in per-lesson decks).
4. **Phrased as a phone-screen interview answer**, not a textbook entry.

Examples that pass:
- "When async vs sync httpx?" → "Sync for sequential scripts; async (`AsyncClient` + `asyncio.gather`) when fanning out to many controllers."
- "Why pyATS over textfsm?" → "pyATS gives parse + learn + diff in one toolchain with vendor-agnostic feature abstractions; textfsm is parsing only."
- "Why NetBox over a spreadsheet?" → "API-first, enforces relational integrity, change log, integrates with webhooks/Ansible/Nornir."

Examples that **fail** (belong in lesson-owned decks):
- "What does Netmiko's `device_type` map to internally?" — definition
- "What's a custom field in NetBox?" — internal-modeling detail
- "What does `parse()` return?" — implementation specifics

## Membership

Add a card to this deck by setting `deck = "interview-quickfire"` in its `[[cards]]` block in any lesson.toml. The deck is virtual — it spans lessons via the `deck` field; there's no separate file.

Target deck size: **one card per lesson** (currently lessons 06, 07, 08). When deck exceeds ~20 cards, split by track (`interview-quickfire-netauto`, `interview-quickfire-sdwan`).
