# EVPN multi-homing: ESI, DF election, ESI-LAG

This lesson is the deepest EVPN topic and the highest-leverage interview question if you're targeting senior DC roles. It replaces vendor-specific MLAG/vPC with a standards-based mechanism (RFC 7432 + RFC 8584) and is the only multi-homing model that makes sense in modern multi-vendor fabrics. Architect-grade.

## ESI

### What it is

The **Ethernet Segment Identifier** is a 10-byte fabric-wide value that names "the same logical attachment" across multiple PEs. Two leaves connected to the same multi-homed CE share the same ESI on their CE-facing logical interfaces.

10 bytes = 80 bits, plenty of room. The first byte is the ESI Type, which determines how the remaining 9 bytes are populated:

| Type | Derivation | Usage |
|---|---|---|
| 0 | Manually configured | **Most common in production.** Operator picks a value; explicit, auditable. |
| 1 | LACP-derived (CE's LACP system MAC + key) | Auto-configures from the CE; no operator touch needed |
| 2 | Bridge-protocol (STP) derived | Rare; legacy STP-aware deployments |
| 3 | MAC-based (router system MAC + 4-byte config) | Per-router ESIs |
| 4 | Router-ID + 4-byte config | Similar to Type 3 |
| 5 | ASN + 4-byte config | Multi-AS fabrics |

In a Cisco/Arista/Juniper DC, you'll see Type 0 or Type 1. AVD (Arista's automation framework) generates Type 0 ESIs from a deterministic algorithm based on the rack ID. Juniper defaults to Type 0 with operator-supplied values.

### Configuration

```
! Arista EOS
interface Port-Channel1
  switchport
  evpn ethernet-segment
    identifier 0011:2233:4455:6677:8899
    route-target import 00:11:22:33:44:55
    redundancy all-active
    designated-forwarder election algorithm preference 1
```

```
! Cisco NX-OS
interface port-channel1
  evpn ethernet-segment 1
    esi 0011.2233.4455.6677.8899
    redundancy single-active
    df-election alg preference 100
```

```
! Juniper Junos
set interfaces ae0 esi 00:11:22:33:44:55:66:77:88:99
set interfaces ae0 esi all-active
set interfaces ae0 esi df-election-type preference 200
```

The ESI must be **identical** on both members. A mismatch is the most common configuration bug; symptom is duplicate frames at the CE and BUM loops.

### When ESI doesn't apply

Single-homed servers don't need ESI. Each leaf is just a leaf, EVPN works as you'd expect for a single-homed attachment. ESI complexity only enters when a CE connects to two or more leaves.

## DF election

### Why it's necessary

When a multi-homed CE is connected to PE-1 and PE-2, both PEs see the CE in the EVPN ESI list. When the **fabric** sends a BUM (broadcast/unknown-unicast/multicast) frame destined for the CE's VLAN, both PE-1 and PE-2 receive it (via ingress replication or multicast). Without coordination, both forward to the CE — the CE sees duplicate frames.

DF election picks **one PE per (ESI, EVI) pair** as the Designated Forwarder. The DF forwards BUM toward the CE; the non-DF drops BUM frames toward the CE.

Election is per-EVI (per-VLAN), so different VLANs on the same ESI can have different DFs. This distributes BUM forwarding load across the multi-homed PEs.

### The mechanism — Type 4 routes

Each PE on an ESI advertises a **Type 4 (Ethernet Segment) route** carrying:

- The ESI value
- The PE's loopback IP (in the route's NLRI)
- An ES-Import route-target derived from the ESI (so other PEs on the same ESI auto-import these routes)

Each PE collects all Type 4 routes for its ESIs and runs the DF election algorithm independently. Because every PE has the same input (the BGP-learned Type 4 list), they all compute the same answer.

### The default algorithm (RFC 7432, modulo)

1. Sort PEs in the ESI by loopback IP, ascending.
2. For each (ESI, EVI/VLAN-ID), compute `index = VLAN-ID mod N` where N is the PE count.
3. The PE at position `index` in the sorted list is the DF for that EVI.

Two PEs (IPs `10.0.0.1`, `10.0.0.2`):
- VLAN 100 → 100 mod 2 = 0 → PE at index 0 = `10.0.0.1` → PE-1 is DF
- VLAN 101 → 101 mod 2 = 1 → PE-2 is DF
- VLAN 200 → PE-1; VLAN 201 → PE-2

Distributes BUM forwarding: ~half the VLANs on each PE.

### Why RFC 8584 added new algorithms

The default modulo algorithm has two flaws:

1. **Reshuffling on PE membership change.** Adding or removing a PE renumbers the index list, causing every (ESI, EVI) pair to potentially move DF. Brief BUM forwarding gaps during the re-election window.
2. **Poor balancing with few EVIs.** If you have 2 PEs and only 4 VLANs, the modulo gives an exact 50/50 split, which is fine. But with 2 PEs and 1000 VLANs, statistical variance can put 600 on one PE.

**RFC 8584** added:

- **Algorithm 1 (HRW — Highest Random Weight, also called "rendezvous hashing")**: hashes (ESI, VLAN) with each PE's IP, picks the PE with highest hash. Adding/removing a PE only re-elects ~1/N of the EVIs (the ones that hashed to the leaving PE), instead of all of them.
- **Algorithm 2 (Preference)**: each PE advertises a preference value in its Type 4 route. Highest preference wins per EVI. Useful for operator-controlled DF (maintenance windows: lower the preference of the PE you want to drain).

In production, configure the algorithm explicitly. Don't rely on default. Cisco and Arista default to algorithm 0 (modulo); Juniper has historically defaulted to preference; standardize across vendors before they cause trouble.

### ES-DF-Wait timer

When a PE comes online and starts advertising Type 4 routes, the BGP routes from existing peers may take seconds to converge into its RIB. If the PE elected immediately, it would elect against an incomplete view, then re-elect when more peers showed up — flapping.

The **ES-DF-Wait timer** (default 3 seconds, configurable) holds election off for this window. Set it conservatively (5-10s) for a large fabric where BGP convergence takes longer. Set it lower (1-2s) for fast-failover designs.

## Active modes

### All-active

All PEs in the ESI forward unicast for the CE. The CE runs LACP across both PE-facing ports and sees them as one logical link. This is **ESI-LAG** — the EVPN-native equivalent of MLAG/vPC.

For unicast traffic from CE to fabric:
- LACP hash on the CE picks one of its uplink ports → frame arrives at one of PE-1, PE-2
- Receiving PE encaps and forwards into the fabric

For unicast traffic from fabric to CE:
- Remote PE has Type 1 EAD per-EVI routes from both PE-1 and PE-2 for the destination MAC's ESI
- Remote PE ECMPs across both → traffic distributes naturally
- The PE that receives forwards locally to the CE via its own CE-facing port

This is the standard mode for DC server multi-homing. Every modern hypervisor and OS supports LACP across NICs.

### Single-active

One PE in the ESI is active for unicast; others are standby. Failover happens via BGP withdrawal/announcement when the active PE's link goes down.

Use cases (mostly historical):
- Service-provider VPLS migrations where the CE doesn't support LACP across two providers
- Some L3VPN edge-attachment patterns
- Legacy CE devices

In a modern DC, single-active is rare. ESI-LAG (all-active) is the default.

## Type 1 routes — the convergence engine

Two flavors. Both important.

### Type 1 EAD per-ES (Ethernet Segment)

One per (PE, ESI) pair. Carries: PE's loopback IP, the ESI, and a sequence number.

Purpose: **mass withdrawal**. When a PE's CE-facing link goes down, the PE withdraws this single Type 1 EAD per-ES. Remote PEs immediately invalidate **all** MAC entries learned via that (PE, ESI) — typically thousands, sometimes more.

Without per-ES mass withdrawal, you'd send N individual Type 2 withdrawals (one per affected MAC). For a leaf with 10,000 hosts, that's 10,000 BGP UPDATE messages, propagating one by one. Convergence takes minutes. Mass withdrawal collapses this to seconds.

### Type 1 EAD per-EVI (Ethernet VPN Instance)

One per (PE, ESI, EVI/VNI) tuple — much finer granularity. Carries the same as per-ES, plus the EVI/VNI.

Purpose: **aliasing**. When PE-1 advertises a Type 2 for MAC X (multi-homed via ESI Z), PE-2 (also on ESI Z) doesn't advertise a separate Type 2 for X — it relies on PE-1's advertisement. Without further signaling, remote PEs would only forward unicast to MAC X via PE-1, ignoring PE-2 — losing half the multi-homing's bandwidth.

The Type 1 EAD per-EVI route from PE-2 confirms "I also serve EVI Y on ESI Z." Remote PEs ECMP unicast to MAC X across both PE-1 and PE-2 because they see Type 1 EAD per-EVI from both.

Result: bidirectional load distribution. From the CE, LACP hashes outbound across both uplinks. To the CE, remote PEs ECMP across both PEs.

## Split-horizon

The mechanism that prevents BUM loops in multi-homing.

Scenario: CE-X is multi-homed to PE-1 and PE-2 with ESI Z. CE-X sends a broadcast frame. The frame hits PE-1 (LACP hash). PE-1 floods into the fabric (encaps, sends to all VTEPs in the EVI). PE-2 also receives the flood (it's a VTEP in the same EVI).

Without split-horizon, PE-2 would forward the broadcast to CE-X. CE-X sees the same broadcast twice. Worse, in some scenarios the second broadcast loops back into the fabric.

**Split-horizon rule**: a PE drops BUM frames received from the fabric if those frames originated from an ESI it shares. The PE inspects the encap header to detect "this came from my own ESI."

Implementation in VXLAN-EVPN:
- The ESI is implied by the source-VTEP IP plus the per-EVI ESI knowledge from Type 1 EAD per-EVI routes
- PE-2, on receiving a flood from PE-1's loopback, knows PE-1 is on ESI Z (from Type 1 EAD per-EVI), and PE-2 is also on ESI Z
- PE-2 drops the BUM toward the CE on ports associated with ESI Z

Implementation in MPLS-EVPN:
- An explicit ESI label is carried in the MPLS stack. PE-2 reads the ESI label, recognizes "this frame originated from my own ESI," drops.

In VXLAN, no explicit ESI label exists in the encap; split-horizon is signaled via the source-IP-plus-Type-1-table mapping. Most implementations handle this transparently if Type 1 EAD per-EVI routes are advertised correctly.

## Failure modes you'd diagnose

### ESI mismatch on members

PE-1 has ESI configured as `0011:...:99`; PE-2 has `0011:...:88` (typo). Each PE thinks it's single-homed. No DF election. No split-horizon. CE sees duplicates and BUM loops. ARP storms ensue.

Diagnosis: `show evpn ethernet-segment` on both PEs. Compare ESI values. Should be identical.

### DF stuck or flapping

Symptom: CE on a multi-homed link reports duplicate frames or no BUM at all. Cause: DF election state is inconsistent — either both PEs think they're DF (duplicates) or neither does (no BUM forwarded). Often caused by:

- Type 4 routes not propagating (BGP filter misconfigured, RT mismatch)
- ES-DF-Wait timer set too low; election ran on incomplete view
- Algorithm mismatch between vendors (Cisco running modulo, Juniper running preference, on the same ESI)

Diagnosis: `show evpn df` on both PEs should show the same DF for each EVI. If they disagree, look at Type 4 propagation.

### Aliasing not working — half bandwidth

Symptom: traffic to a multi-homed MAC arrives only via PE-1; PE-2 sees idle CE-facing port. Cause: PE-2 isn't advertising Type 1 EAD per-EVI for the EVI in question, or remote PEs aren't installing the alias.

Diagnosis: `show bgp l2vpn evpn route-type 1` on remote PEs — should show Type 1 EAD per-EVI from both PE-1 and PE-2 for the ESI. If only one, check PE-2's `evpn ethernet-segment` config; ensure RT export is correct.

### Convergence longer than expected

Symptom: failover from PE-1 to PE-2 on link failure takes 30+ seconds instead of <5 seconds. Cause: Type 1 EAD per-ES isn't being advertised, or BGP withdrawal is slow.

Diagnosis: confirm `route-target import` matches the ES-Import RT on both PEs (auto-derived from the ESI in most implementations but verify). Check BGP convergence with `show bgp l2vpn evpn` after simulating a link failure.

## Vendor implementations

| | Arista EOS | Cisco NX-OS | Juniper Junos | Cumulus FRR |
|---|---|---|---|---|
| ESI config | `evpn ethernet-segment / identifier <esi>` under interface | `evpn esi multihoming` global; per-port `esi <id>` | `set interfaces ae0 esi <esi> all-active` | `evpn mh es-id <id>` |
| DF election default | Modulo (algo 0) | Modulo | Preference (algo 2) | Modulo |
| RFC 8584 support | Yes (algo 0, 1, 2 selectable) | Yes | Yes | Yes |
| MLAG-EVPN coexistence | Can run MLAG + EVPN-MH simultaneously | vPC + EVPN-MH supported with caveats | Native ESI-LAG, no peer-link | Native ESI-LAG |
| Standard-LACP across PEs | Yes | Yes | Yes | Yes |

In a multi-vendor fabric, **standardize on the DF election algorithm**. Set it explicitly via config; don't rely on defaults. Algorithm 1 (HRW) is the modern recommendation for new deployments.

## What MLAG/vPC bought you that ESI doesn't

To be honest: a few things.

- **Lower convergence time on link failure** in some scenarios — MLAG peer-link can carry data while BGP re-converges.
- **Single management view** on some platforms (one config-as-pair instead of per-member).
- **Tooling maturity** — vendor-specific MLAG dashboards and error messages are 10+ years old; ESI tooling is still maturing.

What ESI buys you:

- **Standards-based** — works across vendors.
- **Scales beyond 2** — MLAG is intrinsically a pair; ESI supports N-way multi-homing (though most deployments are still 2-way).
- **No peer-link** — saves the dedicated bandwidth and the "what if the peer-link fails" failure mode.
- **Cleaner conceptual model** — one mechanism (EVPN signaling) instead of MLAG-state-machine + EVPN-state-machine running side-by-side.

In greenfield 2026, choose ESI. In brownfield where MLAG works, leave it; don't migrate without a real reason.

## References

- **RFC 7432 §8** — EVPN multi-homing baseline
- **RFC 8584** — DF election algorithms (HRW, preference)
- **Arista AVD multi-homing patterns** — search "EVPN ESI" in arista.com docs and the AVD GitHub repo's molecule tests
- **Juniper EVPN ESI-LAG Reference Architecture** — Juniper has the deepest production-deployment guides for ESI-LAG since they shipped it first
- **Cisco NX-OS VXLAN BGP EVPN Configuration Guide §"Configuring EVPN Multihoming"** — practical CLI reference
- **Dinesh Dutt, "EVPN in the Data Center"** ch. 8 — multi-homing history and design tradeoffs
- **Cisco Live BRKDCN-2125** ("EVPN Multi-Homing in the Data Center") — operational session, named failure modes, traceback diagnosis examples
