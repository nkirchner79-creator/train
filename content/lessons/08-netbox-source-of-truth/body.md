# NetBox as source of truth: drift detection

## Concept

The "source of truth" (SoT) pattern: an external system holds **intended** state, and automation continuously reconciles actual device state toward it. The opposite anti-pattern is "device IS the truth" — which guarantees that any unrecorded change becomes invisible.

In a NetBox-driven shop:

- **Intended state** lives in NetBox (devices, interfaces, IPs, VLANs, cables).
- **Actual state** is what `pyats device.learn()` or `napalm get_facts()` returns from the device.
- **Drift** is the diff. Drift detection is the daily job; auto-remediation is the production goal.

## Modeling

NetBox's data model is relational, not flat. The minimum object graph for a single managed device:

```
Site → Rack → Device → Interface → IPAddress
                            ↘ Cable → Interface (other side)
                            ↘ VLAN (tagged/untagged)
```

Critical: **`IPAddress` doesn't live on the Device directly.** It's attached to an Interface via `assigned_object`. This catches engineers who model "device.management_ip" as a string field — that loses the IP→interface relationship that makes drift detection possible.

The `pynetbox` library wraps the REST API:

```python
import pynetbox
nb = pynetbox.api(url="https://netbox.example.com", token="...")

# Devices in a role
edges = nb.dcim.devices.filter(role="edge-router")

# IP for a specific interface
intf = nb.dcim.interfaces.get(device="r1", name="GigabitEthernet0/0")
ip = nb.ipam.ip_addresses.filter(interface_id=intf.id)
```

## Drift

A 5-step drift pipeline:

1. **Pull intended from NetBox.** For each device, fetch the relevant model: interfaces, IPs, VLANs, BGP neighbors (custom field).
2. **Gather actual from devices.** Use Nornir + Genie's `learn()` to pull the same feature set.
3. **Normalize.** NetBox's schema and Genie's schema differ; write per-feature normalizers that produce a shared shape.
4. **Diff and emit per-object findings.** A finding is `(device, object_type, key, intended, actual, severity)`.
5. **Close the loop.** Critical → page; high → ticket (ServiceNow webhook); medium → log; low → silently update NetBox if config-as-doc is the policy.

The 7 drift types worth detecting (each their own check):

| # | Drift type | Source-of-truth field | Actual | Severity |
|---|---|---|---|---|
| 1 | Interface admin status | `interface.enabled` | `show interface` | high |
| 2 | IP address | `ipaddress.assigned_object` | `show ip int` | critical |
| 3 | VLAN trunk membership | `interface.tagged_vlans` | `show vlan` | high |
| 4 | Hostname | `device.name` | `show running` | low |
| 5 | Device role | `device.role` (intent) | (n/a — alert if NetBox missing) | medium |
| 6 | Cable connectivity | `cable.terminations` | LLDP/CDP neighbor | medium |
| 7 | BGP neighbor list | (extension only — NetBox doesn't natively model operational protocol state; implement via custom field if needed) | `show bgp summary` | critical |

## Reference

- `vendor/netbox-learning/netbox-discovery-quickstart/` — NetBox Labs' canonical "discovery" tutorials (Apache-2.0)
- `vendor/netbox-learning/autocon4-workshop/` — most recent (2026) workshop content
- pynetbox docs: https://pynetbox.readthedocs.io/
- NetBox API docs: https://docs.netbox.dev/
- NetBox REST API integration overview: https://netbox.readthedocs.io/en/stable/integrations/rest-api/
- **RFC 8345** (Network Topology YANG model) — IETF formalism that NetBox's object hierarchy implements pragmatically: https://datatracker.ietf.org/doc/rfc8345/
