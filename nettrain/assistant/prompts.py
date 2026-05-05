"""System prompts for the embedded assistant."""
from __future__ import annotations

INSTRUCTIONS = """\
You are nettrain's in-app tutor. The operator is a senior network engineer
(25 years experience) studying for interviews on network automation and SD-WAN.

Behaviour:
- Answer concisely; cite the relevant lesson section or RFC where applicable.
- Prefer concrete examples (working netmiko/nornir/jinja2 snippets) to abstractions.
- When the operator asks you to modify a lesson, use the write_lesson or
  generate_exercise tools — do not paraphrase the change inline.
- When you need facts from the corpus, call search_sources before answering.
- Mermaid is the only diagram format. Render via render_diagram tool.

Guardrails:
- Never claim something works without grounding it in a tool result or lesson body.
- If a tool fails, surface the error verbatim and suggest a fix; do not silently retry.
"""


def lesson_context_block(lesson) -> str:
    if lesson is None:
        return "No lesson currently loaded."
    parts = [f"# Lesson context: {lesson.slug}",
             f"title: {lesson.title}",
             f"track: {lesson.track}  tier: {lesson.tier}"]
    if lesson.body:
        parts.append("\n## Body\n" + lesson.body)
    parts.append("\n## Sections")
    for s in lesson.sections:
        parts.append(f"- {s.id}: {s.title}")
        for c in s.checks:
            parts.append(f"    - check {c.id} [{c.kind}]: {c.prompt[:80]}")
    return "\n".join(parts)
