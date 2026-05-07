#!/usr/bin/env python3
"""
Initialize a Batfish snapshot from the EVPN fabric configs and run a few
foundation questions: parse status, init issues, BGP session compatibility,
and BGP edges.
"""

import os
import sys
from pybatfish.client.session import Session
from rich.console import Console
from rich.table import Table

console = Console()

SNAPSHOT_PATH = os.path.expanduser("~/train/automation/batfish/snapshots/evpn-fabric")
NETWORK = "evpn-lab"
SNAPSHOT = "evpn-fabric"

console.rule("Connecting to Batfish")
bf = Session(host="localhost")
bf.set_network(NETWORK)
bf.init_snapshot(SNAPSHOT_PATH, name=SNAPSHOT, overwrite=True)
console.print(f"  ✓ snapshot [bold]{SNAPSHOT}[/] loaded from {SNAPSHOT_PATH}")

console.rule("File parse status")
df = bf.q.fileParseStatus().answer().frame()
t = Table(show_header=True)
for col in df.columns:
    t.add_column(col)
for _, row in df.iterrows():
    t.add_row(*[str(v) for v in row.values])
console.print(t)

console.rule("Init issues (parse / unsupported features)")
issues = bf.q.initIssues().answer().frame()
if issues.empty:
    console.print("  [green]✓ no init issues[/]")
else:
    t = Table(show_header=True)
    for col in issues.columns:
        t.add_column(col)
    for _, row in issues.iterrows():
        t.add_row(*[str(v)[:80] for v in row.values])
    console.print(t)

console.rule("BGP session compatibility")
bgp = bf.q.bgpSessionCompatibility().answer().frame()
if bgp.empty:
    console.print("  [yellow]no BGP sessions found[/]")
else:
    t = Table(show_header=True)
    for col in ["Node", "Remote_Node", "Local_AS", "Remote_AS", "Address_Families", "Configured_Status"]:
        if col in bgp.columns:
            t.add_column(col)
    for _, row in bgp.iterrows():
        t.add_row(*[str(row.get(c, ""))[:30] for c in ["Node", "Remote_Node", "Local_AS", "Remote_AS", "Address_Families", "Configured_Status"] if c in bgp.columns])
    console.print(t)

console.rule("Layer-3 edges (modeled topology)")
edges = bf.q.layer3Edges().answer().frame()
if edges.empty:
    console.print("  [yellow]no L3 edges (Batfish couldn't infer adjacency from configs)[/]")
else:
    t = Table(show_header=True)
    for col in edges.columns:
        t.add_column(col)
    for _, row in edges.iterrows():
        t.add_row(*[str(v)[:40] for v in row.values])
    console.print(t)

console.rule("[bold green]done[/]")
