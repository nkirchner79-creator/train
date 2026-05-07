#!/usr/bin/env python3
"""Load Nornir inventory from NetBox and dump per-host info — no SSH yet."""

from nornir import InitNornir
from rich.console import Console
from rich.table import Table

console = Console()

nr = InitNornir(config_file="automation/nornir/config.yaml")

t = Table(title="Nornir inventory (sourced from NetBox)")
t.add_column("name")
t.add_column("hostname")
t.add_column("platform")
t.add_column("groups")
t.add_column("role")
t.add_column("site")
t.add_column("BGP ASN (from local_context)")

for name, host in sorted(nr.inventory.hosts.items()):
    role = host.data.get("role", {}).get("name") if isinstance(host.data.get("role"), dict) else "-"
    site = host.data.get("site", {}).get("name") if isinstance(host.data.get("site"), dict) else "-"
    asn = (host.data.get("local_context_data") or {}).get("bgp", {}).get("asn", "-")
    t.add_row(
        name,
        host.hostname or "-",
        host.platform or "-",
        ", ".join(g.name for g in host.groups),
        str(role),
        str(site),
        str(asn),
    )

console.print(t)
console.print(f"\n[bold green]✓ {len(nr.inventory.hosts)} hosts loaded from NetBox.[/]")
