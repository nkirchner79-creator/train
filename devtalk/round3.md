## DevTalk Round 3 — content review of lessons 06/07/08

Round 2 synthesis applied (`devtalk/round2.synthesis.md`). 3 new Tier-2 lessons shipped: REST/httpx, pyATS/Genie, NetBox SoT. Plus structural fixes from Round 2 (`validate_lesson` hardened, `generate_exercise` deck param, drill `fixtures` schema, `sdwan-acronyms`→`sdwan-fundamentals` rename, external-deck path removed). 9 lessons live; 18 tests pass; doctor green.

### What's actually shipped (read these before responding)

`content/lessons/06-rest-api-httpx/{lesson.toml,body.md}` — auth/pagination/errors, 7 cards (1 in `interview-quickfire`), parameterized drill with 3 fixtures, `assets/diagrams/06-rest-flow.mmd`.

`content/lessons/07-pyats-genie-parse/{lesson.toml,body.md}` — testbed/parse/learn-and-diff, 7 cards (1 in `interview-quickfire`), parameterized drill, `assets/diagrams/07-pyats-flow.mmd`.

`content/lessons/08-netbox-source-of-truth/{lesson.toml,body.md}` — concept/modeling/drift, 7 cards (1 in `interview-quickfire`), parameterized drill, `assets/diagrams/08-netbox-sot.mmd`.

Vendor submodules added (Apache-2.0): `vendor/cisco-pyats-workshop`, `vendor/cisco-dnac-pyats`, `vendor/netbox-learning`. Lesson bodies cite specific files in those repos as references.

### Asks for Round 3 (be ruthless)

1. **One concrete content fix per lesson.** Read each lesson's TOML + body.md. Name the single most impactful improvement — a wrong fact, a missing edge case, a check that doesn't earn its weight. Don't be generous; one fix per lesson.

2. **One missing citation per lesson.** What canonical source (RFC, vendor design guide, blog post you'd cite in an interview) is each lesson missing? Be specific: include the URL pattern.

3. **Tier verdict for lesson 05 (`05-sdwan-omp-tloc-fundamentals`).** I marked it Tier 1, panel previously didn't push back. After seeing lessons 06-08 land at Tier 2, is lesson 05 actually a Tier-2 lesson masquerading as Tier 1? Argue.

4. **Drill design — validate the parameterized-fixture pattern.** Each new drill has 2-3 fixtures. The fixture is a string passed to the LLM grader as additional context for the same `source_check`. Concrete questions:
   - Should fixtures cycle round-robin, randomly, or progressively (easy → hard)?
   - Should fixture text be richer (multi-line scenario) or stay one-liner?
   - Should `validate_lesson` enforce `len(fixtures) >= 2`?

5. **Card density check.** Lesson 07 has 7 cards covering 6 distinct concepts. Lesson 08 has 7 cards but 4 of them are about NetBox-internal model details (custom fields, webhooks, Device-vs-VM, pynetbox quirks). Is that ratio right, or should I trade 2 of those for higher-leverage interview cards (e.g., "what does drift cost an org?", "name 3 SoT failure modes")?

6. **The `interview-quickfire` cross-lesson deck.** Each new lesson ships 1 card tagged `deck = "interview-quickfire"`. Is this a useful pattern (build a 9-12 card "rapid-fire" deck across lessons) or is it noise? Should the deck have an explicit charter (e.g., "every card here is a 30-second interview answer") or stay loose?

### Constraints unchanged

- Solo learner, batch overnight build, 5-min poll cadence.
- Round 4 is the final acceptance round; bring big-picture concerns there.
- Round 3 is content-fidelity review.
