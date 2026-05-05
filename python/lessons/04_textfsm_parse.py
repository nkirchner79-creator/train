"""
Lesson 4 — TextFSM + ntc-templates: parse unstructured CLI output.

When NAPALM doesn't model what you need, you get raw text from Netmiko
and parse it yourself. TextFSM is the parser; ntc-templates is the
community library of prebuilt parser templates.

What you'll learn:
  - How Netmiko + TextFSM compose: pass `use_textfsm=True` to send_command
    and Netmiko will pick the matching ntc-template automatically
  - The shape of structured output: list[dict] keyed by template fields
  - When a template doesn't exist (FRR/Linux often won't): fall back to
    writing your own .textfsm file or use simpler regex

The same `show ip interface brief` line from a Cisco device:

    Raw:        "GigabitEthernet0/0  10.0.0.1  YES NVRAM  up  up"
    Parsed:     {"intf": "GigabitEthernet0/0", "ipaddr": "10.0.0.1",
                 "status": "up", "proto": "up"}

That second form is what every audit/report/dashboard tool wants.

Run against a Cisco device (DevNet sandbox is the easy path):
"""
from __future__ import annotations

import json

from netmiko import ConnectHandler

DEVICE = {
    "device_type": "cisco_ios",  # netmiko key; matches a device_type that
                                  # ntc-templates also recognizes
    "host": "sandbox-iosxe-latest-1.cisco.com",
    "username": "admin",
    "password": "C1sco12345",
    "timeout": 30,
}


def main() -> None:
    print(f"connecting to {DEVICE['host']}…")
    with ConnectHandler(**DEVICE) as conn:
        # use_textfsm=True tells Netmiko to look up an ntc-templates
        # template matching the platform + command, parse the output,
        # and return list[dict] instead of str.
        parsed = conn.send_command("show ip interface brief", use_textfsm=True)
        print("\n── parsed (use_textfsm=True) ──")
        print(json.dumps(parsed, indent=2))

        # Same command WITHOUT TextFSM — for comparison
        raw = conn.send_command("show ip interface brief")
        print("\n── raw (use_textfsm=False) ──")
        print(raw)


if __name__ == "__main__":
    main()
