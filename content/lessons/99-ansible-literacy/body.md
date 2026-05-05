# Ansible network automation: literacy only

## Context

Ivan Pepelnjak published *Ansible abandoned for network automation* on **December 16, 2025** (revised January 16, 2026). The thesis: the community-maintained Ansible network module ecosystem regressed in 2025, particularly the resource-module pattern (`ios_interfaces`, `ios_ospfv2`, etc.). `ansible-core 2.19` is the release that surfaced the breakage; many resource modules now ship deprecation warnings, others crash.

This lesson is **literacy only** — no hands-on playbooks. The goal is interview vocabulary, not skill investment in a tool you'd defer to lower-cost alternatives in 2026.

## Interview

When a senior interviewer asks **"why aren't you using Ansible?"** you need to be able to answer credibly:

1. **State the regression**: community resource-modules regressed in 2025; `ansible-core 2.19` is the inflection point. The full-config push modules (`ios_config`, `junos_config`) still work.
2. **Name the structural reason**: idempotency on running-config strings requires per-vendor parsing. NAPALM solved that with `replace+commit`. Resource modules tried to abstract it per feature and couldn't keep up across vendors.
3. **Name where Ansible still wins**: cross-system orchestration (network + hosts + cloud + ITSM), AWX/Tower governance, teams already Ansible-skilled. Don't trash-talk it; trash-talking signals immaturity.

The 2026 alternatives you reach for instead:

| Tool | Use for |
|---|---|
| Netmiko | Imperative SSH primitives |
| NAPALM | Multi-vendor replace+commit |
| Nornir | Python orchestration of multi-host tasks |
| scrapli | Modern SSH, faster than Netmiko |
| pyATS / Genie | Test framework for show-output state |
| Batfish | Pre-change validation |
| Terraform | Cloud + some network providers (NSX, Panorama) |

## Reference

- ipspace post (Dec 2025): the canonical statement of the abandonment thesis
- ansible-core 2.19 release notes: the actual breakage
- Ansible network module collections on Galaxy: see which still receive maintenance
