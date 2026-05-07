#!/usr/bin/env python3
"""
Idempotent NetBox seed for the 4-node EVPN/VXLAN containerlab fabric.

Source of truth:
  ~/train/topology/evpn-fabric.clab.yml
  ~/train/topology/configs/{spine1,spine2,leaf1,leaf2}.cfg

Run:
  source ~/train/.venv/bin/activate
  python scripts/netbox_seed.py

Re-run safely — every object is created via get_or_create.
"""

import os
import sys
import pynetbox

NETBOX_URL = os.environ.get("NETBOX_URL", "http://localhost:8000")
NETBOX_TOKEN = os.environ.get("NETBOX_TOKEN")
if not NETBOX_TOKEN:
    sys.exit(
        "NETBOX_TOKEN not set. Export it from a NetBox v2 token in the UI "
        "(format: nbt_<key>.<plaintext>) before running this script."
    )

nb = pynetbox.api(NETBOX_URL, token=NETBOX_TOKEN)


def upsert(endpoint, lookup, defaults=None, create_overrides=None):
    obj = endpoint.get(**lookup)
    if obj:
        return obj, False
    payload = {**lookup, **(defaults or {})}
    if create_overrides:
        for k in create_overrides:
            payload.pop(k, None)
        payload.update(create_overrides)
    return endpoint.create(payload), True


def log(prefix, obj, created):
    tag = "CREATED" if created else "exists"
    name = getattr(obj, "name", None) or getattr(obj, "display", str(obj))
    print(f"  [{tag}] {prefix}: {name}")


# --- 1. Site, Manufacturer, Device Type, Roles ---------------------------------
print("== Sites / Manufacturers / Device Types / Roles ==")
site, c = upsert(nb.dcim.sites, {"slug": "evpn-lab"}, {"name": "EVPN Lab", "status": "active"})
log("site", site, c)

mfr, c = upsert(nb.dcim.manufacturers, {"slug": "arista"}, {"name": "Arista"})
log("manufacturer", mfr, c)

devtype, c = upsert(
    nb.dcim.device_types,
    {"slug": "ceos-lab"},
    {"manufacturer": mfr.id, "model": "cEOS-lab", "u_height": 1, "is_full_depth": False},
)
log("device-type", devtype, c)

role_spine, c = upsert(
    nb.dcim.device_roles, {"slug": "spine"}, {"name": "Spine", "color": "0d6efd"}
)
log("role", role_spine, c)
role_leaf, c = upsert(
    nb.dcim.device_roles, {"slug": "leaf"}, {"name": "Leaf", "color": "198754"}
)
log("role", role_leaf, c)

# --- 2. RIR + ASNs --------------------------------------------------------------
print("\n== RIR / ASNs ==")
rir, c = upsert(
    nb.ipam.rirs, {"slug": "rfc6996"}, {"name": "RFC 6996 (private)", "is_private": True}
)
log("rir", rir, c)

asns = {}
for asn_num in (65000, 65101, 65102):
    a, c = upsert(nb.ipam.asns, {"asn": asn_num}, {"rir": rir.id})
    log("asn", a, c)
    asns[asn_num] = a

# Attach AS 65000 to the site so spines have an ASN at the site level
if asns[65000].id not in [a.id for a in (site.asns or [])]:
    site.update({"asns": [asns[65000].id]})
    print("  [linked] site EVPN Lab → asn 65000")

# --- 3. Prefixes ---------------------------------------------------------------
print("\n== Prefixes ==")
for prefix, descr in [
    ("10.0.0.0/24", "loopbacks"),
    ("10.10.0.0/16", "underlay p2p"),
    ("192.168.100.0/24", "tenant SVI"),
    ("172.31.10.0/24", "containerlab mgmt"),
]:
    p, c = upsert(
        nb.ipam.prefixes,
        {"prefix": prefix},
        {"site": site.id, "description": descr, "status": "active"},
    )
    log("prefix", p, c)

# --- 4. VRF + VLAN -------------------------------------------------------------
print("\n== VRF / VLAN ==")
vrf, c = upsert(nb.ipam.vrfs, {"name": "TENANT-A"}, {"description": "Tenant A overlay"})
log("vrf", vrf, c)

vlan, c = upsert(
    nb.ipam.vlans, {"vid": 100, "name": "TENANT-A-VLAN100"}, {"site": site.id, "status": "active"}
)
log("vlan", vlan, c)

# --- 5. Devices ----------------------------------------------------------------
print("\n== Devices ==")
DEVICES = {
    "spine1": {"role": role_spine, "asn": 65000, "mgmt": "172.31.10.11/24"},
    "spine2": {"role": role_spine, "asn": 65000, "mgmt": "172.31.10.12/24"},
    "leaf1":  {"role": role_leaf,  "asn": 65101, "mgmt": "172.31.10.21/24"},
    "leaf2":  {"role": role_leaf,  "asn": 65102, "mgmt": "172.31.10.22/24"},
}
device_objs = {}
for name, meta in DEVICES.items():
    d, c = upsert(
        nb.dcim.devices,
        {"name": name},
        {
            "site": site.id,
            "device_type": devtype.id,
            "role": meta["role"].id,
            "status": "active",
        },
    )
    log("device", d, c)
    device_objs[name] = d

# --- 6. Interfaces -------------------------------------------------------------
print("\n== Interfaces ==")
INTERFACES = {
    "spine1": [
        ("Loopback0",   "virtual",      "10.0.0.11/32"),
        ("Ethernet1",   "10gbase-x-sfpp", "10.10.11.1/31"),
        ("Ethernet2",   "10gbase-x-sfpp", "10.10.21.1/31"),
        ("Management0", "1000base-t",   "172.31.10.11/24"),
    ],
    "spine2": [
        ("Loopback0",   "virtual",      "10.0.0.12/32"),
        ("Ethernet1",   "10gbase-x-sfpp", "10.10.12.1/31"),
        ("Ethernet2",   "10gbase-x-sfpp", "10.10.22.1/31"),
        ("Management0", "1000base-t",   "172.31.10.12/24"),
    ],
    "leaf1": [
        ("Loopback0",   "virtual",      "10.0.0.21/32"),
        ("Loopback1",   "virtual",      "10.1.1.21/32"),
        ("Ethernet1",   "10gbase-x-sfpp", "10.10.11.0/31"),
        ("Ethernet2",   "10gbase-x-sfpp", "10.10.12.0/31"),
        ("Ethernet3",   "10gbase-x-sfpp", None),  # access vlan 100
        ("Management0", "1000base-t",   "172.31.10.21/24"),
    ],
    "leaf2": [
        ("Loopback0",   "virtual",      "10.0.0.22/32"),
        ("Loopback1",   "virtual",      "10.1.1.22/32"),
        ("Ethernet1",   "10gbase-x-sfpp", "10.10.21.0/31"),
        ("Ethernet2",   "10gbase-x-sfpp", "10.10.22.0/31"),
        ("Ethernet3",   "10gbase-x-sfpp", None),
        ("Management0", "1000base-t",   "172.31.10.22/24"),
    ],
}

iface_objs = {}
ip_objs = {}
for dname, ifaces in INTERFACES.items():
    dev = device_objs[dname]
    for iname, itype, ip in ifaces:
        iface, c = upsert(
            nb.dcim.interfaces,
            {"device_id": dev.id, "name": iname},
            {"type": itype, "enabled": True},
            create_overrides={"device": dev.id},
        )
        log(f"iface {dname}", iface, c)
        iface_objs[(dname, iname)] = iface
        if ip:
            addr, c = upsert(
                nb.ipam.ip_addresses,
                {"address": ip},
                {
                    "assigned_object_type": "dcim.interface",
                    "assigned_object_id": iface.id,
                    "status": "active",
                },
            )
            # Ensure assignment if it pre-existed unassigned
            if not addr.assigned_object_id:
                addr.update(
                    {
                        "assigned_object_type": "dcim.interface",
                        "assigned_object_id": iface.id,
                    }
                )
            log(f"  ip {dname}:{iname}", addr, c)
            ip_objs[ip] = addr

# Tag leaf Ethernet3 ports as access vlan 100
for dname in ("leaf1", "leaf2"):
    iface = iface_objs[(dname, "Ethernet3")]
    iface.update(
        {"mode": "access", "untagged_vlan": vlan.id, "description": "tenant host port"}
    )
    print(f"  [updated] {dname}:Ethernet3 mode=access vlan=100")

# Set primary IPs on devices to their Management0 address
print("\n== Primary IPs ==")
PRIMARY = {
    "spine1": "172.31.10.11/24",
    "spine2": "172.31.10.12/24",
    "leaf1":  "172.31.10.21/24",
    "leaf2":  "172.31.10.22/24",
}
for dname, addr in PRIMARY.items():
    dev = device_objs[dname]
    ip = ip_objs[addr]
    if dev.primary_ip4 is None or dev.primary_ip4.id != ip.id:
        dev.update({"primary_ip4": ip.id})
        print(f"  [set] {dname}.primary_ip4 = {addr}")

# --- 7. Cables -----------------------------------------------------------------
print("\n== Cables ==")
LINKS = [
    (("spine1", "Ethernet1"), ("leaf1",  "Ethernet1")),
    (("spine2", "Ethernet1"), ("leaf1",  "Ethernet2")),
    (("spine1", "Ethernet2"), ("leaf2",  "Ethernet1")),
    (("spine2", "Ethernet2"), ("leaf2",  "Ethernet2")),
]
for a, b in LINKS:
    a_if = iface_objs[a]
    b_if = iface_objs[b]
    if a_if.cable or b_if.cable:
        print(f"  [exists] {a[0]}:{a[1]} ↔ {b[0]}:{b[1]}")
        continue
    nb.dcim.cables.create(
        {
            "a_terminations": [
                {"object_type": "dcim.interface", "object_id": a_if.id}
            ],
            "b_terminations": [
                {"object_type": "dcim.interface", "object_id": b_if.id}
            ],
            "status": "connected",
            "type": "smf",
        }
    )
    print(f"  [CREATED] cable {a[0]}:{a[1]} ↔ {b[0]}:{b[1]}")

# --- 8. Bind ASNs to devices via custom field (or just use site.asns + per-device note) ---
# NetBox 4.x has dcim.devices.local_context_data — store BGP intent there for now.
print("\n== BGP intent (local_context_data) ==")
for dname, meta in DEVICES.items():
    dev = device_objs[dname]
    intent = {
        "bgp": {
            "asn": meta["asn"],
            "router_id": dev.name == "spine1" and "10.0.0.11"
                         or dev.name == "spine2" and "10.0.0.12"
                         or dev.name == "leaf1"  and "10.0.0.21"
                         or "10.0.0.22",
        }
    }
    dev.update({"local_context_data": intent})
    print(f"  [set] {dname}.local_context_data.bgp = {intent['bgp']}")

print("\n✅ done. Open http://localhost:8000/dcim/devices/ to view.")
