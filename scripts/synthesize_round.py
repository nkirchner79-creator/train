#!/usr/bin/env python3
"""Read devtalk/round{N}.replies.json, emit a concise synthesis.md.

If ANTHROPIC_API_KEY or OAuth is available, calls Claude to produce a synthesis.
Falls back to a deterministic concatenation otherwise.
"""
import argparse
import json
import os
import pathlib
import sys


def synth_concat(replies, n):
    parts = [f"# Round {n} — Synthesis (deterministic concat fallback)\n"]
    for r in replies:
        agent = r.get("agent") or r.get("actor") or "?"
        text = r.get("text") or ""
        parts.append(f"\n## {agent}\n\n{text.strip()}\n")
    return "\n".join(parts)


def synth_llm(replies, n, api_root):
    try:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
        from nettrain.assistant.client import AnthropicAssistant, AssistantError
        from nettrain.config import load_settings
        from nettrain import db as _db
    except Exception as e:
        return None, f"setup error: {e}"
    try:
        settings = load_settings()
        conn = _db.connect()
        _db.migrate(conn)
        a = AnthropicAssistant(conn, settings)
        prompt_lines = [
            f"You are synthesizing devtalk Round {n} replies into a concise actionable plan.",
            "Identify: (1) the 3 highest-leverage recommendations the panel agreed on,",
            "(2) the disagreements where you'd back one panelist over the others (with reason),",
            "(3) 2 concrete diffs to apply to the nettrain repo.",
            "Be opinionated. Cap at 600 words.",
            "",
            "## Replies",
        ]
        for r in replies:
            agent = r.get("agent") or r.get("actor") or "?"
            text = (r.get("text") or "").strip()
            prompt_lines.append(f"\n### {agent}\n{text}\n")
        prompt = "\n".join(prompt_lines)
        text = a.ask(prompt)
        return text, None
    except AssistantError as e:
        return None, f"assistant error: {e}"
    except Exception as e:
        return None, f"unexpected: {e}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--api", default="http://127.0.0.1:8890")
    args = parser.parse_args()

    root = pathlib.Path.home() / "network-automation-training"
    rep_path = root / "devtalk" / f"round{args.round}.replies.json"
    out_path = root / "devtalk" / f"round{args.round}.synthesis.md"
    if not rep_path.exists():
        print(f"missing {rep_path}", file=sys.stderr)
        return 2
    replies = json.loads(rep_path.read_text(encoding="utf-8"))
    text, err = synth_llm(replies, args.round, args.api)
    if text is None:
        print(f"falling back to concat: {err}", file=sys.stderr)
        text = synth_concat(replies, args.round)
    else:
        text = f"# Round {args.round} — Synthesis (LLM)\n\n" + text + "\n\n---\n\n## Raw replies appended below\n\n" + synth_concat(replies, args.round)
    out_path.write_text(text, encoding="utf-8")
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
