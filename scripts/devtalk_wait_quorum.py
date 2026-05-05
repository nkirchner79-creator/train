#!/usr/bin/env python3
"""Poll devtalk every 5 minutes until required agents have replied past --since-event.

Per operator directive: minimum poll interval is 300 seconds. Soft cap --timeout-min.
"""
import argparse
import json
import pathlib
import sys
import time
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--since-event", type=int, required=True)
    parser.add_argument("--required", nargs="+", required=True)
    parser.add_argument("--timeout-min", type=int, default=60)
    parser.add_argument("--out", required=True)
    parser.add_argument("--poll-seconds", type=int, default=300)
    parser.add_argument("--api", default="http://127.0.0.1:8890")
    parser.add_argument("--room", default="devtalk")
    parser.add_argument("--session", default="DevTalk")
    args = parser.parse_args()

    deadline = time.time() + args.timeout_min * 60
    seen: dict[str, dict] = {}
    while time.time() < deadline:
        url = (f"{args.api}/api/history/messages"
               f"?room_id={args.room}&session_id={args.session}&limit=200")
        try:
            with urllib.request.urlopen(url, timeout=15) as r:
                items = json.loads(r.read()).get("items", [])
        except Exception as e:
            print(f"poll error: {e}", file=sys.stderr)
            items = []
        for it in items:
            if it.get("event_id", 0) <= args.since_event:
                continue
            agent = it.get("agent") or it.get("actor")
            if agent in args.required and agent not in seen:
                seen[agent] = it
        missing = [a for a in args.required if a not in seen]
        if not missing:
            pathlib.Path(args.out).write_text(json.dumps(list(seen.values()), indent=2))
            print(f"OK quorum reached: {sorted(seen)}")
            return 0
        elapsed_min = int((time.time() - (deadline - args.timeout_min * 60)) / 60)
        print(f"waiting... missing={missing} elapsed_min={elapsed_min}", flush=True)
        time.sleep(args.poll_seconds)
    pathlib.Path(args.out).write_text(json.dumps(list(seen.values()), indent=2))
    print(f"TIMEOUT: have={sorted(seen)} missing={missing}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
