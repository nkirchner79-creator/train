#!/usr/bin/env python3
"""Run 'show version' via scrapli on every device Nornir loaded from NetBox."""

from nornir import InitNornir
from nornir_scrapli.tasks import send_command
from rich.console import Console
from rich.table import Table

console = Console()
nr = InitNornir(config_file="automation/nornir/config.yaml")

result = nr.run(task=send_command, command="show version")

t = Table(title="show version — Nornir + Scrapli + NetBox inventory")
t.add_column("device")
t.add_column("hostname")
t.add_column("status")
t.add_column("version / model")

for host, multi in result.items():
    if multi.failed:
        err = str(multi.exception or multi[0].exception or "?").splitlines()[0][:60]
        t.add_row(host, str(nr.inventory.hosts[host].hostname), "[red]FAIL[/]", err)
        continue
    out = multi[0].result
    ver = "-"
    model = "-"
    for line in out.splitlines():
        l = line.strip()
        if l.startswith("Software image version:"):
            ver = l.split(":", 1)[1].strip()
        elif l.startswith("Hardware version:"):
            pass
        elif l.startswith("Arista"):
            model = l.strip()
    t.add_row(host, str(nr.inventory.hosts[host].hostname), "[green]OK[/]", f"{model} / {ver}")

console.print(t)
