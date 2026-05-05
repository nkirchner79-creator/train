"""
Lesson 1 — Netmiko: connect to one device, run a command, print the output.

This is the lowest-level building block. Every other tool wraps this idea.

What you'll learn:
  - Netmiko's ConnectHandler context manager (always use `with` — it
    closes the SSH session even if your script crashes mid-run)
  - device_type strings — "linux", "arista_eos", "cisco_ios", etc.
  - send_command vs send_config_set (read-only vs config-mode)
  - Why timeouts matter (the default is 100s; set lower for fast feedback)

Run this AFTER the lab is up:
    cd ~/network-automation-training
    source .venv/bin/activate
    python python/lessons/01_netmiko_show.py

Expected output: a wall of text that looks like raw "show" output. Notice
that's all you get — raw text. Lesson 4 (TextFSM) is what turns that into
JSON. Lesson 2 (NAPALM) is what turns it into JSON for free.
"""
from __future__ import annotations

from netmiko import ConnectHandler

DEVICE = {
    "device_type": "linux",
    "host": "172.31.10.21",  # leaf1
    "username": "admin",     # network-multitool default
    "password": "admin",
    "port": 22,
    "timeout": 30,
}

COMMANDS = [
    "uname -a",
    "ip -br address",
    "vtysh -c 'show ip route'",
]


def main() -> None:
    print(f"connecting to {DEVICE['host']}…")
    with ConnectHandler(**DEVICE) as conn:
        prompt = conn.find_prompt()
        print(f"connected. prompt = {prompt!r}\n")
        for cmd in COMMANDS:
            print(f">>> {cmd}")
            output = conn.send_command(cmd, read_timeout=15)
            print(output)
            print("─" * 60)


if __name__ == "__main__":
    main()
