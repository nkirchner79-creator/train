"""
Lesson 7 — NAPALM config replace with diff + commit/discard.

NAPALM gives you a transactional config-push API on supported drivers
(Cisco IOS, NX-OS, Junos, EOS). The lifecycle:

    load_replace_candidate(filename=...)   # stages new config
    diff = compare_config()                 # text diff
    if want_to_apply: commit_config()       # atomic apply
    else:             discard_config()      # roll back staging

This is what production change pipelines actually look like. Render config
via Jinja2, stage via NAPALM, post the diff to a PR/Slack/ticket for human
review, commit only after approval. NAPALM's `compare_config()` is what
makes the human review step trustworthy.

NAPALM doesn't have a stable open-source FRR driver, so this lesson uses
a Cisco DevNet sandbox by default. If you've imported cEOS-lab, you can
swap to driver="eos".
"""
from __future__ import annotations

import sys
from contextlib import contextmanager

from napalm import get_network_driver

DEVICE = {
    "driver": "ios",
    "hostname": "sandbox-iosxe-latest-1.cisco.com",
    "username": "admin",
    "password": "C1sco12345",
}

NEW_CONFIG = """\
hostname devnet-lab-router
!
interface Loopback99
 description "lab loopback — added by lesson 7"
 ip address 10.99.99.1 255.255.255.255
!
"""


@contextmanager
def open_device(cfg: dict):
    drv = get_network_driver(cfg["driver"])
    dev = drv(cfg["hostname"], cfg["username"], cfg["password"])
    dev.open()
    try:
        yield dev
    finally:
        dev.close()


def main(do_commit: bool = False) -> None:
    print(f"connecting to {DEVICE['hostname']}…")
    with open_device(DEVICE) as dev:
        # MERGE = additive; REPLACE = full config swap. Pick consciously.
        dev.load_merge_candidate(config=NEW_CONFIG)

        diff = dev.compare_config()
        if not diff:
            print("no diff — already in desired state. Nothing to do.")
            dev.discard_config()
            return

        print("── proposed diff ──")
        print(diff)
        print("───────────────────")

        if do_commit:
            print("committing…")
            dev.commit_config()
            print("committed.")
        else:
            print("discarding (run with --commit to actually apply)")
            dev.discard_config()


if __name__ == "__main__":
    main(do_commit="--commit" in sys.argv)
