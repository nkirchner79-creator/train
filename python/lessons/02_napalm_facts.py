"""
Lesson 2 — NAPALM: vendor-neutral structured facts.

NAPALM sits on top of Netmiko/ncclient. Same Python call, vendor-portable
output. Trade-off: less flexibility than raw Netmiko (you only get what
NAPALM models), but for common queries it's a huge time-saver.

What you'll learn:
  - get_network_driver() picks the vendor adapter
  - device.open() / device.close() (use a context manager)
  - get_facts(), get_interfaces(), get_bgp_neighbors() — model-driven
  - structured output (dicts) vs raw text (Netmiko)

NAPALM doesn't have a first-class FRR driver in the open-source distribution.
This lesson uses the placeholder approach — for FRR you'd reach for raw
Netmiko + TextFSM. NAPALM's strength shows on Cisco IOS, NX-OS, Junos, EOS.

When you bring in a Cisco DevNet sandbox or import cEOS-lab, you can use
this same script with `iosxe` / `eos` driver and see structured output
without writing a parser. That's the value proposition.
"""
from __future__ import annotations

from contextlib import contextmanager
from pprint import pprint

from napalm import get_network_driver

# Swap this block for a Cisco DevNet sandbox or cEOS to see NAPALM's full power:
DEVICE = {
    "driver": "ios",       # use 'iosxe' or 'eos' or 'junos' depending on target
    "hostname": "sandbox-iosxe-latest-1.cisco.com",  # public Cisco DevNet
    "username": "admin",
    "password": "C1sco12345",  # public sandbox credentials, intentionally
    "optional_args": {"port": 22},
}


@contextmanager
def open_device(cfg: dict):
    driver_cls = get_network_driver(cfg["driver"])
    dev = driver_cls(
        hostname=cfg["hostname"],
        username=cfg["username"],
        password=cfg["password"],
        optional_args=cfg.get("optional_args", {}),
    )
    dev.open()
    try:
        yield dev
    finally:
        dev.close()


def main() -> None:
    print(f"connecting to {DEVICE['hostname']} via NAPALM ({DEVICE['driver']})…")
    with open_device(DEVICE) as dev:
        print("\n── facts ──")
        pprint(dev.get_facts())
        print("\n── interfaces (top-3) ──")
        ifaces = dev.get_interfaces()
        for name in list(ifaces)[:3]:
            print(f"{name}: {ifaces[name]}")
        print("\n── bgp neighbors ──")
        pprint(dev.get_bgp_neighbors())


if __name__ == "__main__":
    main()
