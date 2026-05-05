#!/usr/bin/env python3
"""Send a message to devtalk; print event_id of the admit."""
import argparse
import json
import pathlib
import sys
import urllib.request
import uuid


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--text-file", required=True)
    parser.add_argument("--room", default="devtalk")
    parser.add_argument("--session", default="DevTalk")
    parser.add_argument("--actor", default="operator")
    parser.add_argument("--api", default="http://127.0.0.1:8890")
    args = parser.parse_args()

    body = {
        "room_id": args.room,
        "session_id": args.session,
        "text": pathlib.Path(args.text_file).read_text(encoding="utf-8"),
        "actor": args.actor,
        "client_message_id": str(uuid.uuid4()),
    }
    req = urllib.request.Request(
        f"{args.api}/api/message?room_id={args.room}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Lyceum-Room": args.room},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        out = json.loads(r.read())
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
