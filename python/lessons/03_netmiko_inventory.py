"""
Lesson 3 — Netmiko + a YAML inventory + threading.

Bridge between Lesson 1 (one device) and Lesson 6 (Nornir orchestrator).
Same idea: load inventory from YAML, hit every device in parallel, return
structured results. This is what you build BEFORE you reach for Nornir,
to understand what Nornir is doing for you.

What you'll learn:
  - YAML → list[dict] inventory loading
  - concurrent.futures.ThreadPoolExecutor — Python's stdlib parallelism
  - Per-host result aggregation
  - Why a real orchestrator (Nornir/Ansible) wins past ~20 devices

After this lesson runs, look at lesson 06 (Nornir) and notice how much
of this boilerplate disappears.
"""
from __future__ import annotations

import concurrent.futures
from pathlib import Path

import yaml
from netmiko import ConnectHandler

REPO = Path(__file__).resolve().parents[2]
INV = REPO / "ansible" / "inventory" / "hosts.yml"


def load_devices() -> list[dict]:
    inv = yaml.safe_load(INV.read_text())
    leaves = inv["all"]["children"]["leaves"]["hosts"]
    out = []
    for hostname, hv in leaves.items():
        out.append({
            "name": hostname,
            "device_type": "linux",
            "host": hv["ansible_host"],
            "username": hv.get("ansible_user", "root"),
            "password": hv.get("ansible_password", ""),
            "timeout": 15,
        })
    return out


def query_one(device: dict) -> tuple[str, str, str]:
    """Returns (hostname, status, output_or_error)."""
    name = device.pop("name")
    try:
        with ConnectHandler(**device) as conn:
            output = conn.send_command("ip -br address", read_timeout=10)
        return name, "ok", output
    except Exception as exc:  # broad on purpose — we want every failure mode visible
        return name, "fail", f"{type(exc).__name__}: {exc}"


def main() -> None:
    devices = load_devices()
    print(f"querying {len(devices)} devices in parallel…\n")

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(query_one, devices))

    print("── summary ──")
    for name, status, _ in results:
        print(f"  {status.upper():4s}  {name}")
    print("\n── outputs ──")
    for name, status, body in results:
        print(f"\n{'='*60}\n{name} [{status}]\n{'='*60}")
        print(body[:600])


if __name__ == "__main__":
    main()
