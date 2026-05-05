# Symmetric IRB + tenant routing across the fabric

This lesson is the most-asked EVPN interview territory. If you can articulate symmetric vs asymmetric IRB clearly, and walk a packet from server to internet through a multi-tenant fabric, you've passed the routing-design portion of any data-center role interview. Architect-grade depth here.

## IRB models

**IRB = Integrated Routing and Bridging** — the leaf does both within a single forwarding pipeline. EVPN defines two models. Pick wrong and your fabric doesn't scale.

### Asymmetric IRB

The ingress VTEP routes from source VLAN into destination VLAN, then encapsulates in the destination L2VNI. The egress VTEP just bridges.

Trace: server A (VLAN 100, leaf-A) → server B (VLAN 200, leaf-B), same tenant.

1. Frame arrives at leaf-A. Source = VLAN 100 SVI's MAC (because A's default gateway is leaf-A).
2. Leaf-A routes the packet from VLAN 100 into VLAN 200 **locally** — this requires VLAN 200 to exist on leaf-A.
3. Leaf-A encaps with **L2VNI 10200** (VLAN 200's overlay segment).
4. Underlay forwards to leaf-B.
5. Leaf-B decaps, sees L2VNI 10200 → bridges to local VLAN 200 → out to server B.

**The fatal flaw**: every leaf must have **every VLAN** configured locally because *any* leaf might receive routed traffic for *any* VLAN. In a 1000-VLAN fabric, every leaf carries 1000 VLAN entries even if it serves zero hosts in 999 of them. Platform VLAN tables aren't infinite (4094 max anyway, before VNI translation), and the operational sprawl — 1000 VLANs × 200 leaves of config — is unmanageable.

Asymmetric IRB exists in the standards (and Cisco shipped it first) but no real fabric uses it past day-one.

### Symmetric IRB

Routing happens twice: once on ingress (into a per-tenant L3VNI), once on egress (out of L3VNI into the destination L2VNI). The L3VNI is the transit.

Trace: server A (VLAN 100, leaf-A) → server B (VLAN 200, leaf-B), tenant-A VRF, L3VNI 50000.

1. Frame arrives at leaf-A. Source = VLAN 100 anycast SVI's MAC.
2. Leaf-A does L3 lookup in tenant-A VRF. Finds B's prefix advertised by leaf-B as Type 5 route, next-hop = leaf-B's loopback, L3VNI = 50000.
3. Leaf-A encaps with **VNI = 50000** (the L3VNI), inner Ethernet src = leaf-A's router-MAC, dst = leaf-B's router-MAC (carried in the Type 5's Router-MAC ext-community).
4. Underlay forwards to leaf-B.
5. Leaf-B decaps. Sees VNI 50000 → tenant-A VRF. Inner dst-MAC = own router-MAC, so it knows to route. Looks up B's IP in tenant-A VRF, finds it in local VLAN 200, ARP-resolves locally, bridges to B.

**Why this scales**: leaves only configure VLANs they actually serve. Leaf-A doesn't need VLAN 200; leaf-B doesn't need VLAN 100. Each leaf imports L2VNI RTs only for the VLANs that have local hosts. The L3VNI is the only thing every leaf in a tenant has in common.

Symmetric IRB is the EVPN-native model and the answer to virtually every "how would you design this" interview question.

### When you might see asymmetric

- Lab/POC fabrics
- Single-rack proofs of concept
- Cisco's pre-EVPN VXLAN (asymmetric was the early implementation)
- Niche: very simple fabrics with <10 VLANs and <5 leaves, where the operational simplicity of "every leaf has every VLAN" wins

In a job interview, if asked which IRB you'd deploy: symmetric, every time.

## Anycast gateway

In a traditional network, hosts use HSRP/VRRP/GLBP to elect a first-hop gateway among a pair of routers. In a leaf-spine EVPN fabric, **every leaf is the gateway for the VLANs it serves**, with the same SVI MAC and same SVI IP across all leaves. This is the **distributed anycast gateway**.

Configuration: define one MAC fabric-wide (e.g., `aa:bb:cc:dd:ee:ff`). Every leaf configures it on every tenant SVI. Hosts on the local rack ARP-resolve their default gateway to the local leaf — never see traffic leave the rack to find a gateway.

```
! Arista EOS — global config
ip virtual-router mac-address aa:bb:cc:dd:ee:ff

interface Vlan100
  vrf tenant-a
  ip address virtual 10.100.0.1/24    ! same on every leaf serving VLAN 100
```

```
! Cisco NX-OS
fabric forwarding anycast-gateway-mac aa:bb.ccdd.eeff

interface Vlan100
  vrf member tenant-a
  ip address 10.100.0.1/24
  fabric forwarding mode anycast-gateway
```

```
! Juniper Junos (default-gateway model)
set routing-instances tenant-a routing-options static route 0.0.0.0/0 next-hop ...
set vlans VLAN100 l3-interface irb.100
set interfaces irb unit 100 family inet address 10.100.0.1/24
```

### What anycast gateway eliminates

- **No FHRP at all.** No HSRP, no VRRP, no GLBP, no PBR for active-active.
- **No tromboning.** Pre-EVPN designs with a centralized routing pair forced every routed packet across the fabric to the gateway pair, then back. With anycast, routing happens at the rack — packet only crosses fabric if the destination is on a different rack.
- **No FHRP-state convergence.** When a leaf fails, hosts on that leaf are gone (they lost their link). Hosts on other leaves keep their local gateway. There's no FHRP failover event because there's no FHRP.

### What it doesn't solve

- **Inter-tenant security.** Hosts in tenant-A VRF can't reach tenant-B VRF unless you explicitly leak via Type 5 + RT policy. Useful default; sometimes a problem when tenants need shared services.
- **L3 ECMP within a single tenant.** Each leaf still sees only its directly-connected hosts; remote prefixes have a single VTEP next-hop per route. Multi-homing (lesson 12) provides aliasing for this.

## VRF and L3VNI design

The mental model: `1 tenant = 1 VRF = 1 L3VNI`. Many L2VNIs per tenant (one per VLAN), but exactly one L3VNI for routing within that tenant.

A 2-tenant, 5-VLAN-per-tenant fabric:

| Item | Count | What |
|---|---|---|
| L2VNI | 10 | One per (tenant, VLAN) — 5 for tenant-A, 5 for tenant-B |
| L3VNI | 2 | One per tenant — `tenant-a-vrf` (L3VNI 50000), `tenant-b-vrf` (L3VNI 50001) |
| Anycast gateway MAC | 1 | Fabric-wide singleton |

The L3VNI is per-tenant, not per-VLAN. All 5 VLANs of tenant-A share L3VNI 50000 as their inter-VLAN transit.

### Shared services

Most fabrics have at least one VRF that breaks the strict tenant-isolation rule:

- DNS / NTP / monitoring
- Jump hosts / bastion
- Service-discovery (etcd, Consul)

The pattern: a `shared-services` VRF with its own L3VNI. Routes leak between it and tenant VRFs via Type 5 + RT policy:

- `shared-services` exports prefixes with RT `100:99` (well-known shared RT)
- Each tenant VRF imports `100:99` (in addition to its own RT)
- Tenants see shared services; tenants don't see each other (different per-tenant RTs)

This is the EVPN equivalent of MPLS-VPN's classic "Internet VRF" or "common-services VRF" pattern.

### Naming convention

Pick one and use it consistently. Common scheme:

- VRFs: `tenant-{name}` (e.g., `tenant-finance`, `tenant-prod-app1`)
- L3VNI: `5xxxx` range (50000-59999, plenty of room)
- L2VNI: `1xxxx` range, with VLAN-ID embedded (`10100` for VLAN 100, `10200` for VLAN 200)
- Anycast gateway MAC: organizationally-administered, fabric-wide singleton

Inconsistency here causes operational pain at scale. AVD (Arista's automation framework) enforces a strict scheme; lift it even if you're not on Arista.

## External routes — the border leaf

The fabric is a closed system unless something connects it outside. That something is the **border leaf** (sometimes called gateway leaf, edge leaf, or service leaf).

### What it is

A leaf switch with two responsibilities:

- **Southbound**: standard EVPN/VXLAN leaf, peers with spines, hosts tenant VRFs.
- **Northbound**: traditional routed peering with WAN/DC-edge/cloud-router via eBGP, OSPF, or static routes. No EVPN northbound — that's fabric-internal.

External prefixes received via WAN-side BGP get re-originated as **Type 5** routes into the appropriate tenant VRF, with the L3VNI of that VRF. Every leaf in that VRF imports the Type 5 and installs the route via its VTEP-to-border-leaf tunnel.

### The packet trace, end-to-end

Server in tenant-A VLAN 100 wants 8.8.8.8:

1. Server's default gateway is `10.100.0.1` — anycast SVI on its local leaf.
2. Local leaf does L3 lookup in tenant-A VRF. Finds `0.0.0.0/0` via Type 5, next-hop = border-leaf-1 loopback, L3VNI = 50000.
3. Local leaf encaps in VNI 50000, inner src-MAC = own router-MAC, dst-MAC = border-leaf-1 router-MAC.
4. Underlay forwards to border-leaf-1 (via spines, ECMP).
5. Border-leaf-1 decaps. VNI 50000 → tenant-A VRF. Looks up `8.8.8.8` in that VRF, finds external default via WAN eBGP peer.
6. Forwards out the WAN-facing port (no encap — pure routed forwarding).
7. Return path: WAN router routes return packet back to border-leaf-1; border-leaf does L3 lookup, finds the originating server's prefix as Type 2 from local leaf, encaps in L3VNI, sends back via fabric.

The fabric only encaps when it crosses leaf-to-leaf. WAN traffic uses normal IP routing.

### Border-leaf placement rules

**Always two border leaves**, never one. Two for redundancy + ECMP.

**Never on a spine**. The temptation: spines have free ports and high port density. The cost: you've conflated underlay (spine's only job) and tenant-policy (border's only job) in one device. Spine maintenance now requires tenant-policy outage. Use dedicated leaves.

**Connected like any other leaf**. Border leaves uplink to spines via the same fabric links every other leaf uses. They're "leaves with WAN ports." Don't build a special tier for them.

**Symmetric tenant-route imports**. Both border leaves import the same set of tenant RTs and run the same WAN peering. Active/active via ECMP.

**Watch for asymmetric routing**. If only one of the two border leaves learns a particular external prefix (e.g., one peer is up, one is down), traffic from servers can ECMP onto the border leaf without that route — you get black-holing. Mitigation: synchronize WAN peering so both borders always learn the same prefixes, or accept transient asymmetry during convergence.

### Service leaves (firewalls, load balancers)

Same architecture as border leaves but for east-west traffic policy enforcement:

- Tenant traffic between specific VRFs is forced through a firewall via VRF-stitching or service-chain policy
- Load balancer is a "service" attached to a service leaf; tenant default routes can be policed to traverse it
- VPN concentrators, IDS/IPS

These are still leaves. Same rule: never collocate with spine; always pair for redundancy.

## Per-VRF route exchange — the failure modes

### Asymmetric route imports

Border-leaf-1 imports tenant-A RT `100:50000` and re-originates external prefixes. Border-leaf-2 imports the same RT but its WAN peer is broken. From the fabric's perspective, both border leaves are advertising the same default route, both look like valid next-hops via ECMP.

When fabric server traffic ECMPs onto border-leaf-2, packet goes nowhere — leaf-2's WAN peer is down. **Black-holed**.

Mitigations:
- Track WAN peer state and conditionally advertise the Type 5 default only when the WAN peer is up. (`route-map` with `match interface` in BGP advertisement; or vendor-specific BFD-track-conditional-advertise.)
- Use BFD on WAN peers to detect failure within seconds.
- Accept transient asymmetry (typically <5 sec) and rely on BGP withdrawal during reconvergence.

### Recursive next-hop loops

Border-leaf-1 advertises `0.0.0.0/0` as Type 5 with next-hop = its loopback. Border-leaf-1 also has a static route for its WAN peer's subnet pointing out the WAN port. Imagine a misconfig where the static route is wrong and the WAN-peer subnet falls under `0.0.0.0/0` itself — recursive lookup loops forever. Symptom: high CPU on the border leaf, packets dropped.

Mitigation: explicit, narrow route to WAN peer; never let the WAN-peer reachability traverse the default route.

### Tenant route leak in the wrong direction

You configure shared-services VRF to export to all tenants. You forget that tenant-A also exports `0.0.0.0/0` (because someone set the wrong route-map). Now tenant-B imports tenant-A's default — server-to-internet traffic from tenant-B traverses tenant-A's border leaf. Privacy violation, possibly compliance violation.

Mitigation: explicit RT design with "well-known" RTs (`100:99` shared, `100:1xxxx` per tenant). Audit Type 5 advertisements per tenant via `show bgp l2vpn evpn route-type 5` regularly.

## References

- **RFC 9135** — Integrated Routing and Bridging in EVPN (the symmetric/asymmetric formalization)
- **Arista EVPN Symmetric IRB Configuration Guide** — Arista TOI: search for "EVPN VXLAN Symmetric IRB" on arista.com support portal
- **Cisco NX-OS VXLAN BGP EVPN Configuration Guide §"Configuring Distributed Anycast Gateway"** and §"Configuring Symmetric IRB"
- **Juniper EVPN-VXLAN Design Guide §"Centrally Routed and Edge-Routed Bridging"** — Juniper's terminology for centralized vs symmetric IRB
- **Dinesh Dutt, "EVPN in the Data Center"** ch. 6 — practical multi-tenant routing patterns, the shared-services VRF pattern
