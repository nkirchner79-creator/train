"""Embedded Anthropic-SDK assistant with tool-use loop, OAuth-first auth.

Mirrors the tool loop pattern from Lyceum's anthropic provider:
  call → for each tool_use block → dispatch → feed tool_result back → repeat.

Auth resolution order (no silent fallback after the chain is exhausted):
  1) ~/.claude/.credentials.json:claudeAiOauth.accessToken
  2) $ANTHROPIC_API_KEY
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

from .. import db as _db
from ..config import Settings, paths
from ..lesson_loader import load_one
from . import prompts as _prompts
from . import tools as _tools


CREDS_PATH = Path.home() / ".claude" / ".credentials.json"
DEFAULT_MODEL = "claude-sonnet-4-6"
ASSISTANT_BETA = ("claude-code-20250219",)


class AssistantError(Exception):
    pass


def _read_oauth_token() -> str | None:
    if not CREDS_PATH.exists():
        return None
    try:
        data = json.loads(CREDS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None
    cred = data.get("claudeAiOauth") or {}
    tok = cred.get("accessToken")
    if not tok:
        return None
    expires = cred.get("expiresAt")
    if expires and isinstance(expires, (int, float)) and expires < time.time() * 1000:
        return None  # caller falls through to env key
    return tok


class AnthropicAssistant:
    def __init__(self, conn, settings: Settings, *, model: str = DEFAULT_MODEL):
        self.conn = conn
        self.settings = settings
        self.model = settings.assistant_model_override or model
        self._client = None
        self._auth_mode: str | None = None
        self.conversation_id: str | None = None
        self._messages: list[dict] = []
        self._lesson = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        try:
            import anthropic  # type: ignore
        except ImportError as e:
            raise AssistantError(f"anthropic SDK not installed: {e}")
        token = _read_oauth_token()
        if token:
            self._client = anthropic.Anthropic(
                auth_token=token,
                default_headers={"anthropic-beta": ",".join(ASSISTANT_BETA)},
            )
            self._auth_mode = "oauth"
            return self._client
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if api_key:
            self._client = anthropic.Anthropic(api_key=api_key)
            self._auth_mode = "api_key"
            return self._client
        raise AssistantError(
            "no Anthropic credentials: ~/.claude/.credentials.json absent or expired, "
            "and ANTHROPIC_API_KEY unset"
        )

    def auth_mode(self) -> str:
        self._ensure_client()
        return self._auth_mode or "unknown"

    def start(self, lesson_slug: str | None = None) -> str:
        self.conversation_id = str(uuid.uuid4())
        self._messages = []
        if lesson_slug:
            try:
                self._lesson = load_one(lesson_slug)
            except Exception:
                self._lesson = None
        self._persist_meta(lesson_slug)
        return self.conversation_id

    def _system_blocks(self) -> list[dict]:
        ctx = _prompts.lesson_context_block(self._lesson)
        return [
            {"type": "text", "text": _prompts.INSTRUCTIONS,
             "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": ctx,
             "cache_control": {"type": "ephemeral"}},
        ]

    def _create_with_retry(self, client, **kwargs):
        """Wrap messages.create with retry on 429/5xx (3 attempts, exp backoff + jitter)."""
        import random
        import anthropic  # type: ignore
        last_exc = None
        for attempt in range(3):
            try:
                return client.messages.create(**kwargs)
            except anthropic.RateLimitError as e:
                last_exc = e
                # Honour Retry-After header if present
                retry_after = None
                resp = getattr(e, "response", None)
                if resp is not None:
                    try:
                        retry_after = int(resp.headers.get("retry-after", "0"))
                    except (ValueError, AttributeError):
                        retry_after = None
                wait = retry_after if retry_after else (2 ** attempt + random.uniform(0, 1))
                if attempt < 2:
                    time.sleep(wait)
                    continue
                raise AssistantError(
                    f"Anthropic rate-limited after 3 attempts. "
                    f"Try again in ~{int(wait)}s, or set ANTHROPIC_API_KEY for a dedicated quota."
                ) from e
            except anthropic.APIStatusError as e:
                if e.status_code in (502, 503, 504) and attempt < 2:
                    time.sleep(2 ** attempt + random.uniform(0, 1))
                    last_exc = e
                    continue
                raise
        if last_exc:
            raise last_exc

    def ask(self, question: str, *, lesson_slug: str | None = None,
            max_rounds: int = 6) -> str:
        if self.conversation_id is None:
            self.start(lesson_slug)
        elif lesson_slug and (self._lesson is None or self._lesson.slug != lesson_slug):
            try:
                self._lesson = load_one(lesson_slug)
            except Exception:
                pass
        client = self._ensure_client()
        self._messages.append({"role": "user", "content": question})
        text_out = ""
        for _ in range(max_rounds):
            resp = self._create_with_retry(
                client,
                model=self.model,
                max_tokens=2048,
                system=self._system_blocks(),
                tools=_tools.TOOLS,
                messages=self._messages,
            )
            blocks = resp.content
            assistant_blocks: list[dict] = []
            tool_uses: list[dict] = []
            for b in blocks:
                btype = getattr(b, "type", None)
                if btype == "text":
                    assistant_blocks.append({"type": "text", "text": b.text})
                    text_out += b.text
                elif btype == "tool_use":
                    assistant_blocks.append({
                        "type": "tool_use",
                        "id": b.id, "name": b.name, "input": b.input,
                    })
                    tool_uses.append({"id": b.id, "name": b.name, "input": b.input})
            self._messages.append({"role": "assistant", "content": assistant_blocks})
            if not tool_uses:
                break
            tool_results = []
            for tu in tool_uses:
                result = _tools.dispatch(tu["name"], tu["input"], db_conn=self.conn)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tu["id"],
                    "content": json.dumps(result)[:6000],
                })
            self._messages.append({"role": "user", "content": tool_results})
            if getattr(resp, "stop_reason", None) == "end_turn":
                break
        self._persist_turn(question, text_out)
        return text_out

    def grade_rubric(self, check, given: str) -> tuple[int, str]:
        client = self._ensure_client()
        rubric = check.rubric or "Score 0..5 where 5 = exact and complete."
        prompt = (
            f"Rubric: {rubric}\n\n"
            f"Question: {check.prompt}\n\n"
            f"Answer to grade:\n{given}\n\n"
            "Reply as JSON: {\"score\": int 0..5, \"detail\": str}."
        )
        resp = client.messages.create(
            model=self.model, max_tokens=400,
            system="You grade short answers strictly per the rubric. Reply only with the JSON object.",
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
        try:
            data = json.loads(text.strip().strip("`"))
            return int(data.get("score", 0)), str(data.get("detail", ""))
        except Exception:
            return 0, f"could not parse grade: {text[:200]}"

    def modify_lesson(self, slug: str, instruction: str) -> dict:
        ans = self.ask(
            f"Modify lesson {slug!r}: {instruction}\n\n"
            "Use the read_lesson tool first, then write_lesson or generate_exercise as needed.",
            lesson_slug=slug,
        )
        return {"ok": True, "summary": ans[:600]}

    def _persist_meta(self, lesson_slug: str | None) -> None:
        if self.conn is None or self.conversation_id is None:
            return
        import sqlite3 as _sqlite3
        import sys as _sys
        try:
            self.conn.execute(
                "INSERT INTO conversation (id, lesson_slug, summary) VALUES (?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET lesson_slug=excluded.lesson_slug",
                (self.conversation_id, lesson_slug, ""),
            )
            self.conn.commit()
        except _sqlite3.Error as e:
            print(f"nettrain: conversation row write failed: {e}", file=_sys.stderr)

    def _persist_turn(self, question: str, answer: str) -> None:
        if self.conversation_id is None:
            return
        out = paths().conversations_dir / f"{self.conversation_id}.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "ts": _dt.datetime.utcnow().isoformat(timespec="seconds"),
                "q": question, "a": answer,
            }) + "\n")
