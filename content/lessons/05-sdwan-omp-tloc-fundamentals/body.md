# SD-WAN: OMP, TLOC, vSmart fundamentals

## Control-plane

Cisco SD-WAN (née Viptela) splits the network into four control/management roles:

| Role     | Function |
|----------|----------|
| vBond    | Orchestrator. First contact for any vEdge/cEdge — authenticates, NAT-pierces, hands off the controller list. |
| vSmart   | Control plane. Speaks OMP to every fabric router, distributes routes/TLOCs/policies. Stateless re: data plane. |
| vManage  | NMS / GUI. Templates, policies, monitoring, software management. |
| vEdge / cEdge | Data plane. Terminate IPsec or GRE overlay tunnels with peers. |

OMP (Overlay Management Protocol) is the lingua franca between vSmart and routers. It's a TLV-based control protocol carrying:

- **vRoutes** (prefix → next-hop TLOC)
- **TLOCs** (transport endpoints)
- **Services** (firewall, IPS, etc.)
- **Policy** (data, app-aware, control)

## Data-plane

A **TLOC** is the triple `(system-ip, color, encap)`. It uniquely identifies an overlay-tunnel endpoint.

- **color** — the transport classification: `mpls`, `biz-internet`, `public-internet`, `lte`, `3g`, `private1`…`private6`. Color enforces "stay on MPLS" vs "go over internet" path selection.
- **restrict** — when set, a TLOC will *only* form tunnels with peers of the same color. This is how you prevent a `mpls` TLOC from ever forming a tunnel over `biz-internet`.
- **preference** — tiebreaker integer (0…4294967295, higher wins) when multiple equal-cost TLOCs advertise the same prefix.

BFD runs on every TLOC pair, providing sub-second liveness *and* per-tunnel SLA stats (loss, latency, jitter). Application-aware routing policies key off those stats.

## OMP admin distance

OMP-derived routes carry AD 251 by default — below static, OSPF, EIGRP, BGP. This means legacy routing wins by default; you opt-in to OMP routing per prefix via OMP redistribution and policy.
