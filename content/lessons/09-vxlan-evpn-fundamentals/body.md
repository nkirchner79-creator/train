# VXLAN encapsulation + EVPN control plane

This lesson covers everything an interviewer expects you to answer without reaching for a doc: how VXLAN frames are built, why EVPN replaced flood-and-learn, what each route type does on the wire, how RD/RT schemes work, and the failure modes you'd diagnose in production. Architect-grade depth, with vendor specifics where they matter.

## Data plane

### The encapsulation, byte by byte

VXLAN wraps an Ethernet frame in this stack (outer to inner):

| Header | Bytes | What it carries |
|---|---|---|
| Outer Ethernet | 14 (or 18 with 802.1Q) | Hop-by-hop physical addressing |
| Outer IPv4 (or IPv6) | 20 (40 IPv6) | Source = ingress VTEP loopback; Destination = egress VTEP loopback |
| UDP | 8 | dst port 4789 (RFC 7348); src port = hash of inner 5-tuple for ECMP entropy |
| VXLAN | 8 | Flags byte + reserved + 24-bit VNI + reserved |
| Original Ethernet frame | … | Inner src/dst MAC, optional 802.1Q, Ethertype, payload |

**Total overhead: 50 bytes** (54 with outer 802.1Q, 70 with IPv6 outer). Memorize 50.

The 24-bit VNI is the segment ID — 16,777,216 distinct overlay domains. The flags byte's only bit you care about is the I-flag (bit 4) which MUST be 1; everything else is reserved.

### Why fabric MTU is 9216, not 9000

Inner jumbo frames are 9000-byte payloads plus 14-byte inner Ethernet = 9014 inner total. Add 50 bytes of VXLAN overhead = 9064. Round up for safety + future extensions (security tags, MPLSoUDP segmentation, possible 802.1ad on outer) and the vendor convention is **9216**. Configure 9216 on every fabric link without exception.

The failure mode if you don't: a single 1500-MTU link in the underlay path silently black-holes large flows when the DF bit is set. Symptom — TCP works for `<1450`-byte data, breaks at large bulk transfers (vMotion, iSCSI, DB replication). Diagnosis — `ping <remote-vtep> df-bit size 8000 source <local-vtep>`. If that fails, you've found your link. PMTUD typically can't help because tunnel-encapsulated traffic doesn't return ICMP unreachable cleanly through ECMP.

### UDP source-port entropy

The egress VTEP's UDP source port is hashed from the **inner** 5-tuple (src/dst MAC + src/dst IP + L4 ports). This is the key property: two flows between the same VTEP pair land on different UDP source ports, which means the underlay's ECMP hash sees them as different flows and load-balances them across spines.

Failure mode you may inherit: older Trident2-based switches had poor entropy on certain inner protocol types (notably IPv6 with extension headers). Symptom: spine X carries 80% of the fabric traffic while spines Y and Z carry 10% each. **ECMP polarization.** Fix: enable per-flow ECMP hash, verify the platform handles inner-IP entropy correctly, sometimes enable layer-4 hashing explicitly.

### VTEP placement: leaf-only is the right answer

A VTEP is anything that encaps/decaps. In a clean Clos fabric:

- **Leaves are VTEPs.** Always.
- **Spines are NOT VTEPs.** They route the underlay only. This makes spine replacement trivial and keeps their config minimal — they don't care about tenants.
- **Servers are sometimes VTEPs.** NSX, OVS, Linux kernel VXLAN module — soft VTEPs in the hypervisor. Useful if you don't trust the leaf to keep up with VM mobility cadence.

The exception: **service leaves** that host firewalls, load balancers, or external connectivity. These are still leaves, just dedicated to non-server functions. Border leaves are also leaves. Don't put any VTEP function on a spine.

### BUM: multicast vs head-end (ingress) replication

Broadcast, unknown-unicast, multicast — frames that one leaf receives but doesn't know which remote VTEP owns. Two ways to deliver them:

**1. PIM-SM with multicast groups in the underlay.** Each VNI maps to a multicast group. Underlay runs PIM-SM with an RP. Source leaf encaps and sends to the multicast group; PIM delivers to all interested leaves.

- Pros: efficient (one packet, replicated by spine).
- Cons: PIM-SM operational complexity (RP placement, anycast-RP redundancy, RPF), state explodes with VNI count, RP failure has hard-to-diagnose blast radius.

**2. Ingress (head-end) replication.** EVPN Type 3 routes tell each VTEP which other VTEPs share each VNI. The source leaf does N-1 unicast copies — one per remote VTEP — and sends them as ordinary VXLAN packets.

- Pros: no underlay multicast, no PIM, every BUM frame is just unicast packets.
- Cons: O(N) fanout per BUM frame; in a 200-leaf fabric, every BUM frame becomes 199 packets at the source.

**Pick ingress replication for greenfield.** The underlay multicast complexity is never worth the bandwidth save in modern fabrics — you size for east-west traffic anyway. Hyperscalers all use ingress replication. Multicast is a legacy choice maintained for deployments that pre-date EVPN.

### Hardware vs software VTEPs

Hardware VTEPs do encap/decap at line rate via merchant silicon (Broadcom Tomahawk/Trident, Cisco-Cloud Scale ASIC, Juniper Trio). Latency: 1-2 µs added.

Software VTEPs (kernel VXLAN, OVS, NSX-T transport node) run in the hypervisor. They're flexible and integrate with VM scheduling but add 5-30 µs and consume CPU. Use them when:

- You need per-VM granularity that the leaf doesn't see (NSX security groups)
- The hypervisor is already there and the leaf hardware is older
- You want to skip the leaf's MAC table entirely (everything is one big anycast loopback per server-rack)

Mixed deployments are common: hardware VTEP on the leaf for legacy bare-metal, software VTEP on the hypervisor for new VMs. Both export Type 2 routes; the EVPN control plane doesn't care.

## Control plane

### BGP l2vpn evpn — the family

EVPN routes ride on a new BGP address family: `l2vpn evpn`. Configure it as you would any other AFI/SAFI:

```
router bgp 65001
  address-family evpn                          # Arista EOS
    neighbor 10.0.0.2 activate
  !
  router bgp 65001                             # Cisco NX-OS
    address-family l2vpn evpn
      send-community extended
```

Spines run as **route reflectors** for the overlay. Every leaf iBGP-peers with both spines (sourced from loopback); spines reflect EVPN routes between leaves. Without RRs, you'd full-mesh — quadratic in leaf count.

### Route Distinguisher (RD) and Route Target (RT)

The RD makes a route globally unique across BGP — two leaves can each advertise MAC `aa:bb:cc:dd:ee:ff` in VNI 10100, and the RDs differentiate them. Format: `<router-id>:<VNI>` is the auto-derived default. Manually overridable.

The RT controls **import/export filtering**. A leaf imports routes with matching RTs; routes with non-matching RTs are ignored. Format: `<AS>:<VNI>` auto-derived.

**When to override defaults:**

- **Cross-fabric stitching.** Two fabrics use VNI 10100 but different ASNs — auto-derived RTs are `65001:10100` and `65002:10100`, mismatched, no import on the boundary. Override to a static RT (e.g., `1:10100`) on both sides.
- **Per-rack ASNs (RFC 7938).** Auto-RTs differ per leaf — every leaf has a different ASN. Use static RTs to pin imports.
- **Migration from MPLS-VPN.** You inherit a customer-RT scheme; preserve it.
- **Tenant policy.** Different RTs for L2VNI vs L3VNI per tenant let you control which leaves install which routes.

### The five route types

| Type | Name | Carries | Used for |
|---|---|---|---|
| 1 | Ethernet Auto-Discovery (EAD) | ESI, Ethernet Tag, sequence | Multi-homing — mass withdrawal, aliasing |
| 2 | MAC/IP Advertisement | MAC, IP, VNI, ESI, sequence | Host learning + ARP suppression |
| 3 | Inclusive Multicast Ethernet Tag (IMET) | Originating router IP, VNI | Ingress-replication peer list per VNI |
| 4 | Ethernet Segment | ESI, originating router IP | DF election among multi-homed peers |
| 5 | IP Prefix | Subnet/prefix, gateway IP, VNI (L3VNI) | External / inter-subnet routes |

**Type 2 is the workhorse.** For each host:

- Local leaf sees a frame from MAC X
- Snoops the source ARP/GARP/ND for IP↔MAC binding
- Originates Type 2: `RD=router-id:VNI`, `RT=AS:VNI`, payload = `(VNI, ESI=0, ethernet-tag=0, MAC=X, IP=Y, MAC-mob seq=0)`
- Spine RR reflects to all leaves
- Remote leaves with matching RT install MAC↔VTEP into VXLAN forwarding, IP↔MAC into ARP suppression cache
- When that host sends to a remote MAC, the lookup is now a unicast forward — no flood

**Type 3** is the bootstrap for ingress replication: each leaf advertises "I'm present in VNI 10100." When a leaf has BUM to send for VNI 10100, it iterates the IMET list and unicasts to each remote VTEP.

**Type 5** is how routed traffic crosses subnet boundaries inside the fabric, and how external prefixes (default route from a border leaf, customer prefixes from a service leaf) reach every other leaf. The Type 5 carries an **L3VNI** (the per-tenant VRF VNI), the prefix, and the gateway-MAC encoding.

**Type 1 + Type 4** drive multi-homing. Type 4 elects a Designated Forwarder among the leaves sharing an Ethernet Segment (an MLAG pair from EVPN's perspective). Type 1 (per-EVI variant) carries the per-VLAN aliasing list. Lesson 12 covers multi-homing in depth.

### MAC mobility — sequence numbers and the race

When a VM moves from leaf-A to leaf-C:

1. Leaf-A's Type 2 has been in BGP for hours: `MAC=X, mob-seq=0`
2. Leaf-C learns MAC X locally, advertises Type 2 with `mob-seq=1`
3. RR floods Type 2/seq=1 to all leaves
4. Remote leaves see two routes for the same MAC; **higher seq wins** (RFC 7432 §15)
5. Leaf-A's stale Type 2 is preferred against, eventually withdrawn by leaf-A on local MAC age-out

The window between step 2 and step 4 is your **mobility convergence window** — typically 1-3 seconds in a healthy fabric. During this window, traffic to MAC X may flap between VTEPs. For most workloads this is acceptable; for high-frequency-trading or sub-second SLA workloads it's a concern.

**Failure mode you'll diagnose:** "MAC duplicate detection" alarms. EVPN counts how many times a MAC's mob-seq increments per unit time — too many, and the platform freezes the MAC at the current VTEP and alarms. Vendor knobs:

- Cisco NX-OS: `mac-mobility-domain` + `mac-mobility-seq-jump-limit`
- Arista EOS: `evpn duplicate-mac detection` + count/window thresholds
- Juniper Junos: `protocols evpn duplicate-mac-detection detection-threshold`

The most common cause is duplicate IPs (two hosts configured with the same address) — not real mobility. Treat the alarm as a misconfig signal, investigate before suppressing.

### ARP suppression

When Type 2 routes carry both MAC and IP, the local leaf builds a (VNI, IP) → MAC lookup table. When a host on that leaf ARPs for a remote IP, the leaf answers locally with the cached MAC instead of flooding the ARP request. Eliminates ARP broadcast traffic for known hosts.

Failure modes:

- **Cold start.** A host comes online and its first packet is to a destination whose Type 2 hasn't propagated yet. Local leaf has no ARP entry to suppress with — falls back to underlay BUM. If you've disabled BUM expecting suppression to handle everything, host stalls.
- **Stale entry on mobility.** During the mobility window, the local leaf may answer ARP with the old MAC. Until the new Type 2 lands, traffic goes to the wrong VTEP. Workaround: tune Type 2 advertisement timers, ensure GARP is sent on the new VTEP at migration time.
- **Duplicate IP.** Two hosts with the same IP in the same VNI — leaf cache flaps, ARP responses inconsistent. Same root as MAC duplicate detection alarm.

### Vendor differences worth interview attention

| Capability | Arista EOS | Cisco NX-OS | Juniper Junos |
|---|---|---|---|
| VTEP source | `interface Vxlan1 / source-interface Loopback0` | `interface nve1 / source-interface loopback0` | `set switch-options vtep-source-interface lo0.0` |
| Anycast gateway MAC | `ip virtual-router mac-address` | `fabric forwarding anycast-gateway-mac` | `set forwarding-options vxlan-routing overlay-ecmp` |
| EVPN config style | `service-routing protocols model multi-agent` (BGP daemon switch) | `feature nv overlay / feature vn-segment-vlan-based / feature bgp evpn` | `protocols evpn / extended-vni-list all` |
| MAC dup-detection | `evpn duplicate-mac detection` | `mac-mobility` extcomm + `seq-jump-limit` | `protocols evpn duplicate-mac-detection` |
| MLAG/multi-homing | MLAG (proprietary) OR EVPN ESI multi-homing | vPC + EVPN multi-homing | ESI-LAG (EVPN-native) |

Juniper has had EVPN multi-homing native since the start; Cisco and Arista bolted EVPN onto pre-existing MLAG/vPC plumbing. In greenfield deployments you'd likely use EVPN multi-homing on any vendor today and skip the vendor-MLAG layer entirely.

## References

- **Arista AVD**: https://avd.arista.com — production-grade Ansible role for EVPN/VXLAN fabric. The `evpn-deployment-guide` role is the canonical Arista reference.
- **Arista TOI** (Theory of Operation): per-feature internal docs at https://www.arista.com/en/support/product-documentation/eos-toi
- **Cisco NX-OS VXLAN BGP EVPN Configuration Guide**: https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/vxlan/configuration/guide/b-cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-93x.html
- **Juniper EVPN-VXLAN Solution Guide**: https://www.juniper.net/documentation/us/en/software/nce/sg-evpn-vxlan-fabric/
- **RFC 7348** — VXLAN base; **RFC 7432** — EVPN base; **RFC 8365** — EVPN extensions for VXLAN; **RFC 7938** — BGP for routing in large-scale data centers.
- **Dinesh Dutt, "EVPN in the Data Center"** (O'Reilly, 2018) — practical engineering perspective from the team that built EVPN at Cumulus.
