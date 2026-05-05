"""
Lesson 5 — Jinja2: render config from a template + per-host data.

This is the "generate config" half of every push pipeline. The push half
(Netmiko/Ansible) takes the rendered config and applies it; the render
half is what the team actually owns.

What you'll learn:
  - Loading a template from a file (FileSystemLoader)
  - Render context: a flat dict of variables the template references
  - Filters: |upper, |default, |join, plus custom filters you can register
  - The pattern: data lives in inventory (YAML/dicts); rendering is mechanical

Read templates/leaf_loopback.j2 first to see what variables it expects.
"""
from __future__ import annotations

from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

REPO = Path(__file__).resolve().parents[2]
TEMPLATES = REPO / "templates"
INVENTORY = REPO / "ansible" / "inventory" / "hosts.yml"


def main() -> None:
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        # StrictUndefined makes the renderer raise instead of silently
        # producing "" when a variable is missing. ALWAYS use this; the
        # default behavior masks bugs and produces broken configs at scale.
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )

    inv = yaml.safe_load(INVENTORY.read_text())
    leaves = inv["all"]["children"]["leaves"]["hosts"]

    template = env.get_template("leaf_loopback.j2")

    for hostname, hostvars in leaves.items():
        ctx = {
            "inventory_hostname": hostname,
            "loopback": hostvars["loopback"],
            "asn": hostvars["asn"],
            "advertised_prefix": hostvars["advertised_prefix"],
        }
        rendered = template.render(**ctx)
        print(f"\n── rendered config for {hostname} ──")
        print(rendered)


if __name__ == "__main__":
    main()
