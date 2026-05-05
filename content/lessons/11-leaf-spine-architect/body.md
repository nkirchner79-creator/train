# Leaf-spine fabric: architect-grade design decisions

This lesson is everything you need to design a real fabric — sizing math, ASN scheme tradeoffs, named failure modes, and the multi-fabric vs super-spine inflection point. Architect-grade. The interviewer asking these questions is looking for "I've done this" answers, not "I read about it."

## Topology

### Folded Clos — what's being folded

Charles Clos's 1953 paper described a 3-stage non-blocking telephone-switching fabric: ingress, middle, egress. The math: with sufficient middle-stage switches, every ingress can reach every egress without contention.

Data-center networks fold the ingress and egress stages into the same physical device. Servers connect on one side; uplinks on the other. The "leaf" is both ingress and egress. The "spine" is the middle stage.

Properties inherited from the original Clos:

- **Non-blocking** — every leaf reaches every leaf via any spine, with capacity equal to the spine port speed × spine count.
- **Predictable latency** — fixed 2-hop path between any pair of leaves. (Server → leaf → spine → leaf → server.) Adding spines doesn't change latency, only adds bandwidth.
- **Linear scaling** — N spines, K-Gbps each, M leaves: total east-west capacity = N × K × M ÷ 2 (counted bidirectionally). Adding a spine adds K Gbps × M leaves of capacity.

Why this displaced 3-tier (core/aggregation/access) for east-west-heavy workloads:

- 3-tier had asymmetric latency (some destinations were 4 hops, some were 6).
- Aggregation switches were the choke point — concentrating all east-west traffic in two devices.
- Spanning tree was required to manage L2 loops, blocking 50% of links.

A folded Clos with L3 underlay solves all three.

### When NOT to use leaf-spine

- **North-south-heavy workloads** (a small DC mostly serving external users via a CDN). Two big core routers may be cheaper than 4 spines + 20 leaves.
- **<10 racks**. The overhead of a fabric (spine count, EVPN config) doesn't pay back. A pair of stacked top-of-rack switches with traditional L3 routing is fine.
- **Latency-sensitive HPC clusters** running RDMA at sub-microsecond. Specialized topologies (fat-tree, dragonfly) outperform a generic leaf-spine for those workloads.

For everything else, folded Clos is the answer.

## Sizing

### The math that drives everything

Three numbers determine your fabric:

1. **Per-rack server bandwidth** — count of servers × per-server bandwidth.
2. **Target oversubscription** — how much of that you let the leaf concentrate before uplinking.
3. **Spine count** — driven by the per-leaf uplink count + failure tolerance.

Worked example:

- 50 racks, 24 servers/rack at 25 Gbps = **600 Gbps per rack** of server bandwidth.
- 3:1 oversubscription target → leaf uplinks = 600/3 = **200 Gbps per leaf**.
- With 100 Gbps uplinks → **2 uplinks per leaf** to hit 200 Gbps.
- Every leaf must connect to every spine → spine count ≤ uplinks/leaf.
- 2 spines is the minimum from the math alone.
- But losing one of 2 spines = 50% bandwidth loss. **Failure tolerance overrides math:** go to 4 spines.
- 4 spines × 100G per leaf-spine link = 400 Gbps per leaf uplink (now 1.5:1 oversubscription, with room for 1-spine-failure dropping to 300 Gbps still above 200 Gbps target).

**Total fabric east-west capacity** = 50 leaves × 400 Gbps / 2 (bidirectional) = 10 Tbps.

### Oversubscription ratio choices

| Ratio | Where you'd use it | Cost multiplier vs 3:1 |
|---|---|---|
| 3:1 or 4:1 | General web/app/container workloads. East-west burst is short, cache hits absorb it. | 1× |
| 2:1 | Storage racks (object stores, distributed DBs). Sustained east-west replication traffic. | ~1.5× |
| 1.5:1 | Mixed compute + storage in same racks. | ~2× |
| 1:1 (non-blocking) | AI/ML training (GPU clusters, RDMA), HFT, mission-critical low-jitter. | ~3× |

**Don't oversize blindly.** Going from 3:1 to 1:1 triples your spine + uplink hardware. Most workloads don't need it. Measure your existing east-west traffic before specifying — actual production data centers run 4:1 to 6:1 effective and rarely hit ceilings.

### Non-blocking spine

Every spine port runs at line rate. **There is no oversubscription on the spine.** This is non-negotiable: if your spine itself is oversubscribed, you've made the spine a bottleneck and a 3-tier design would have been better.

Sizing rule: `spine port count × spine port speed >= sum of all leaf uplink bandwidth`. If you've got 50 leaves each with 4×100G uplinks, that's 200 ports of 100G needed across the spine layer. With 32-port 100G spines, you need ⌈200/32⌉ = **7 spines minimum** for non-blocking. Round up to 8 for clean math and one-spine-failure tolerance.

### Spine port count drives leaf count

A 32-port 100G spine can serve 32 leaves max (one port per leaf). When your leaf count exceeds spine port count, you have three options:

1. **Bigger spines** — 64-port or 128-port platforms.
2. **Add a tier** — super-spine, making it 3-tier instead of 2-tier.
3. **Multi-fabric** — split into independent fabrics with DCI between them.

Each has tradeoffs. Big spines are cap-ex heavy but operationally simple. Super-spines preserve "one fabric" but add latency and a new failure tier. Multi-fabric isolates failure domains but doubles the overlay-management overhead.

## ASN scheme

The single biggest config decision in an RFC-7938-style fabric. Three patterns; pick one and live with it.

### Per-rack ASN (the hyperscaler standard)

Every leaf gets a unique private ASN. Spines get a different ASN per spine, or all share one (both work). eBGP everywhere.

- **Pros**: clean ECMP with `bestpath as-path multipath-relax`. Each leaf is isolated as a BGP-policy domain. Easy to identify a leaf in BGP outputs by its unique ASN. Matches the model Facebook/Google publicized.
- **Cons**: ASN management overhead — you need 50 ASNs for 50 racks. With 16-bit private ASNs (64512–65534, only 1023 usable), you exhaust this in any large fabric. Use 4-byte private ASNs (4200000000–4294967294, 94M usable) for room.
- **Failure mode**: replacing a leaf means inheriting its ASN to keep the BGP topology constant. If you renumber, you change the BGP graph and all peers re-converge — disruptive.

### Per-pod ASN (the practical compromise)

Group leaves into "pods" — typically MLAG pairs, sometimes 4-leaf groups. Every leaf in a pod shares the pod's ASN. Spines have their own ASN(s).

- **Pros**: fewer ASNs. MLAG-pair leaves share ASN naturally because they look like one BGP speaker via the underlay anyway.
- **Cons**: lose some failure-domain visibility — you can't tell from BGP outputs which physical leaf a route came from (both members of an MLAG pair have the same ASN).
- **When to use**: when MLAG is your multi-homing model and you don't expect to migrate to EVPN ESI multi-homing. Otherwise per-rack is cleaner.

### Single-AS with iBGP + route-reflectors (legacy / small fabrics)

One ASN for the whole fabric. Spines act as route-reflectors. Leaves are RR clients. iBGP everywhere.

- **Pros**: simplest config. One ASN to manage.
- **Cons**: iBGP requires either full-mesh or RRs. Without RRs, leaves don't talk to each other. With RRs, the spines now have an active control-plane role beyond pure routing — adds RR-cluster-ID config, RR redundancy concerns. ECMP works but with subtle gotchas around `bestpath ignore-as-path-length` if you're load-balancing across paths from different RRs.
- **When to use**: small fabrics (<20 racks) where ASN management overhead exceeds RR overhead. Most enterprise greenfields skip this for per-rack.

### Recommendation

For 50-rack greenfield in 2026: **per-rack with 4-byte private ASNs**. Spines all in a single shared ASN. Use:

- Leaves: 4200000001 through 4200000050 (one per rack)
- Spines: 4200000900 (shared)
- Border leaves: 4200000999

Document the scheme in NetBox or your IPAM as a custom field. Automate ASN assignment with the Ansible/Nornir leaf-onboarding template.

## ECMP entropy

### How ECMP works in a leaf-spine

Each leaf has N equal-cost paths to every other leaf — one through each spine. The leaf hashes per-flow on (typically) 5-tuple: src/dst IP, src/dst L4 port, IP protocol. The hash determines which spine carries that flow.

Within a single TCP/UDP flow, all packets land on the same spine — no reordering. Across flows, you get statistical distribution proportional to flow count.

### Hash polarization

If every device in a multi-tier fabric uses the **same hash algorithm with the same inputs**, decisions become deterministic across tiers. A packet that hashed to spine X on its first hop will hash to the same physical decision on subsequent hops — flows concentrate on a subset of paths.

Symptom: spine X carries 80% of fabric traffic; spines Y and Z carry 10% each. Your "ECMP" is actually unbalanced.

Diagnosis: `show interfaces utilization` per spine reveals it. Per-link traffic on spine X consistently exceeds peers.

Fix:

- **Per-switch unique hash seed.** Most platforms expose `load-balance hash-seed` or equivalent. Set a different seed on every device.
- **Use the largest possible hash input.** Enable Layer-4 (port) hashing in addition to Layer-3 (IP). Default is sometimes L3-only on enterprise gear.
- **VXLAN UDP source-port entropy.** The encap should derive UDP source port from the inner 5-tuple. Older silicon (Trident2 generation) had poor entropy here; verify on your platform with `show platform forwarding hash` or vendor equivalent.

### ECMP reconvergence on spine failure

When a spine fails, every leaf detects link-down via fast-LACP or BFD on the leaf-to-spine link. The leaf withdraws routes that traversed the failed spine and recomputes ECMP across the remaining N-1 paths.

Convergence time:

- **Hardware-offloaded BFD**: 150ms × 3 = 450ms detection. Recomputed routes installed in hardware within 100ms typically. Total ~600ms to restore full forwarding.
- **Software BFD or LACP-only**: 1-3 seconds.
- **Failure of an entire spine (not just a link)**: same as above — every leaf with that spine as a peer detects independently.

Your failure-domain budget should assume worst case: 1 second of partial-bandwidth east-west during reconvergence, no actual outage.

## Failure domains

Ranked by blast radius:

| Domain | What fails | Mitigation |
|---|---|---|
| Single link | One leaf-to-spine link drops | ECMP recomputes; 1/N capacity loss until repair |
| Single leaf | One rack of servers offline (their physical link is gone) | Servers must be designed to fail-over (DNS, anycast, distributed quorum); rack fails as a unit |
| Single spine | 1/N of east-west capacity gone; no servers offline | More spines = smaller blast |
| Multiple spines (rare) | Major capacity loss; tenant impact via congestion | Capacity overprovisioning + monitoring |
| Border leaf | External connectivity for half the tenants | 2+ borders in active/active |
| Super-spine (3-tier fabric) | Inter-pod connectivity gone | Multi-fabric has more isolation |
| Whole fabric | Everything in this DC | Multi-DC architecture |

### Sizing by blast tolerance

For the spine count: pick N such that losing 1 doesn't push you below your oversubscription target. Working backward:

- Target: 3:1 sustained even with 1 spine down
- Required total uplink: 600 Gbps / 3 × (N / (N-1)) = 200 × N/(N-1)
- N=2 → 400 Gbps uplink (4× 100G), 8:1 ratio under fail
- N=4 → 267 Gbps uplink → round to 4× 100G = 400G, 4:3 ratio under fail (still better than 3:1)
- **N=4 with 4× 100G uplinks** is a clean sweet spot for general fabrics

### Multi-fabric trigger conditions

Move from single-fabric to multi-fabric when:

1. **Physical scale exceeds spine port count.** Spine has 64 100G ports → you can't grow past 64 leaves without adding tiers.
2. **Failure-domain isolation matters.** Regulated workloads (PCI, HIPAA) often require physical separation. Single fabric = single failure domain.
3. **Site/DC boundary.** Multi-DC necessarily means multi-fabric — each DC has its own underlay.
4. **Migration / blue-green.** New fabric architecture (different vendor, different ASIC generation) gets its own fabric while you transition.
5. **Policy isolation.** Different security zones or different operations teams.

### Super-spine — when to use it instead

A 3-tier fabric (leaf → spine → super-spine) keeps "one fabric" identity:

- Single EVPN domain
- Single overlay control plane
- Single set of border leaves

It buys you scale (8-spine pods × 4 super-spines × pod count = thousands of racks) at the cost of a 3rd hop (sometimes 4 hops with worst-case spine→super-spine→spine paths). Latency typically goes from ~3 µs in a 2-tier fabric to ~5-6 µs in a 3-tier.

Most enterprise fabrics never need super-spine. Hyperscalers do. For 50 racks, never.

## DCI: stretching EVPN across data centers

The 2026 answer is **EVPN multi-fabric stitching**, not OTV (dead) or VPLS (legacy).

### Architecture

Each DC has its own fabric: leaves, spines, border leaves. The border leaves at each DC peer with each other (or with intermediate transit) over WAN MPLS, IP-VPN, or dark fiber. The peering session uses MP-BGP `l2vpn evpn` AFI between DCs.

```
DC-A:                       WAN / DCI:                  DC-B:
[leaves]-[spines]-[BL-A1]---[MPLS/IP transit]---[BL-B1]-[spines]-[leaves]
                  [BL-A2]---                    [BL-B2]
```

BL-A1 and BL-B1 form an iBGP or eBGP `l2vpn evpn` session. EVPN routes from DC-A get advertised to DC-B and vice versa.

### Route-target rewriting

This is where DCI gets interesting. Each fabric auto-derives RTs from local AS:VNI. DC-A uses ASN 65001, DC-B uses ASN 65002. RT for VNI 10100 in DC-A = `65001:10100`; in DC-B = `65002:10100`. They don't import each other.

Solutions:

- **Static well-known RTs at DCI** — configure each border leaf to import a manually-defined RT (e.g., `1:10100`) for cross-fabric tenants. Origin fabric advertises with both auto-RT and well-known RT.
- **RT rewriting at the DCI** — border leaf strips the local-AS portion and replaces with a canonical RT before re-advertising into the local fabric. Complex but flexible.
- **Selective extension** — not every tenant extends. Use export-policy on the border leaves to control which Type 2/Type 5 routes cross the DCI. Many tenants stay DC-local.

### What you DON'T do at the DCI

- **Don't extend the underlay.** Each fabric is its own routed domain. The DCI carries overlay (EVPN routes) only.
- **Don't extend BUM blindly.** A broadcast storm in DC-A shouldn't cross to DC-B. Either limit BUM to per-fabric (and accept that flood-only services like legacy DHCP relay work differently) or use selective tenant extension where BUM is rate-limited.
- **Don't put the DCI control plane on the spine.** Same rule as border-leaf placement: spines are pure underlay. Border leaves do DCI.

### Multi-DC ECMP and asymmetry

If both DCs advertise the same prefix (anycast services, active-active app tiers), traffic from DC-A might land on DC-B's app server which then routes back. This is normal but adds latency for the DC-A user. Architect choice:

- **Closest-DC routing** — each fabric prefers its local advertisement (set higher LOCAL_PREF on local Type 5).
- **Active-active** — accept the round-trip; useful for distributed databases that prefer the active leader regardless of location.

## Diagrammable patterns

The exam-grade summary you should be able to draw on a whiteboard from memory:

- Two-tier folded Clos: 4 spines, N leaves, every leaf to every spine
- Border-leaf pair connected to spines like any other leaf, eBGP to WAN northbound
- Service-leaf pair (firewall/LB) connected to spines, tenants traverse via VRF stitching
- Multi-fabric: same picture, twice, with DCI border-leaves on each side running MP-BGP EVPN between sites
- Super-spine: a third tier above the spines, only when leaf count exceeds spine port count

## References

- **RFC 7938** — Use of BGP for routing in large-scale data centers. The canonical hyperscaler-fabric reference. Read it cover-to-cover.
- **Arista Universal Cloud Network (UCN) Design Guide** — Arista's published architecture for production EVPN/VXLAN. Multi-PDF series at arista.com/en/cg-mlag.
- **Facebook F16 Fabric** (2019) — engineering.fb.com — public description of FB's third-generation DC fabric. Sizing math, ECMP entropy considerations, 16-tier reasoning.
- **Cumulus Networks Linux VXLAN Design Guide** — historical reference, still relevant — comprehensive practical guide from the team that built Cumulus Linux.
- **Cisco Live BRKDCN-3378** — "Building Multi-Site EVPN Data Center Fabrics" — deep operational session on DCI failure modes.
- **JNCIE-DC** lab guide — Juniper's expert-level DC track tests every architectural decision in this lesson under timed conditions; even if you don't sit the exam, the topic outline is a sanity check on your design knowledge.
- **Dinesh Dutt, "EVPN in the Data Center"** chs. 4 + 7 — practical fabric architect's perspective.
