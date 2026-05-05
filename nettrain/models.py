"""Dataclasses + (de)serializers for nettrain domain objects."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Check:
    id: str
    kind: str  # mcq | short | regex | pytest | llm
    prompt: str
    choices: list[str] = field(default_factory=list)
    answer: str | None = None
    pattern: str | None = None
    file: str | None = None
    rubric: str | None = None
    hint: str | None = None
    sound_correct: str = "correct"
    sound_incorrect: str = "incorrect"


@dataclass
class Section:
    id: str
    title: str
    body_anchor: str | None = None
    checks: list[Check] = field(default_factory=list)


@dataclass
class Card:
    id: str
    deck: str
    front: str
    back: str
    tags: list[str] = field(default_factory=list)


@dataclass
class Drill:
    id: str
    source_lesson: str
    source_check: str
    description: str = ""
    fixtures: list[str] = field(default_factory=list)


@dataclass
class Lesson:
    slug: str
    title: str
    track: str  # netauto | sdwan
    tier: int
    prereqs: list[str] = field(default_factory=list)
    estimated_minutes: int = 20
    sources: list[str] = field(default_factory=list)
    diagrams: list[str] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    cards: list[Card] = field(default_factory=list)
    drills: list[Drill] = field(default_factory=list)
    body: str = ""
    body_path: str | None = None
    toml_path: str | None = None
    content_hash: str = ""

    def all_checks(self) -> list[tuple[Section, Check]]:
        return [(s, c) for s in self.sections for c in s.checks]


@dataclass
class Attempt:
    session_id: int
    check_id: str
    given: str
    grade: int  # 0..5 (SM-2 scale)
    elapsed_ms: int


@dataclass
class Session:
    id: int | None
    started_at: str
    ended_at: str | None
    lesson_slug: str
    score: float | None
    notes: str | None


def lesson_from_dict(data: dict[str, Any], *, body: str = "", body_path: str | None = None,
                     toml_path: str | None = None, content_hash: str = "") -> Lesson:
    sections = []
    for s in data.get("sections", []) or []:
        checks = []
        for c in s.get("checks", []) or []:
            checks.append(Check(
                id=str(c["id"]),
                kind=c["kind"],
                prompt=c.get("prompt", ""),
                choices=list(c.get("choices", []) or []),
                answer=c.get("answer"),
                pattern=c.get("pattern"),
                file=c.get("file"),
                rubric=c.get("rubric"),
                hint=c.get("hint"),
                sound_correct=c.get("sound_correct", "correct"),
                sound_incorrect=c.get("sound_incorrect", "incorrect"),
            ))
        sections.append(Section(
            id=s["id"], title=s["title"],
            body_anchor=s.get("body_anchor"),
            checks=checks,
        ))
    cards = [Card(id=str(c["id"]), deck=c.get("deck", data["slug"]),
                  front=c["front"], back=c["back"],
                  tags=list(c.get("tags", []) or []))
             for c in data.get("cards", []) or []]
    drills = [Drill(id=str(d["id"]), source_lesson=data["slug"],
                    source_check=d["source_check"],
                    description=d.get("description", ""),
                    fixtures=list(d.get("fixtures", []) or []))
              for d in data.get("drills", []) or []]
    return Lesson(
        slug=data["slug"], title=data["title"],
        track=data["track"], tier=int(data["tier"]),
        prereqs=list(data.get("prereqs", []) or []),
        estimated_minutes=int(data.get("estimated_minutes", 20)),
        sources=list(data.get("sources", []) or []),
        diagrams=list(data.get("diagrams", []) or []),
        sections=sections, cards=cards, drills=drills,
        body=body, body_path=body_path, toml_path=toml_path,
        content_hash=content_hash,
    )
