#!/usr/bin/env python3
"""
CI gate: load the EVPN-fabric snapshot into Batfish and assert that:
  - every device's configs parsed
  - every BGP session has Configured_Status == UNIQUE_MATCH
  - every spine ↔ leaf cable is recognized as a layer-3 edge

Exit 0 → green. Exit 1 → block the PR with a precise summary.
"""

import os
import sys
from pybatfish.client.session import Session

SNAPSHOT_PATH = os.environ.get(
    "BATFISH_SNAPSHOT_PATH",
    "automation/batfish/snapshots/evpn-fabric",
)
HOST = os.environ.get("BATFISH_HOST", "localhost")
NETWORK = os.environ.get("BATFISH_NETWORK", "evpn-lab")
EXPECTED_DEVICES = {"spine1", "spine2", "leaf1", "leaf2"}
EXPECTED_BGP_SESSIONS = 8  # 4 leaf-spine pairs × 2 directions
EXPECTED_L3_EDGES = 8  # same, but reported per direction


def fail(msg: str) -> None:
    print(f"::error::{msg}", file=sys.stderr)
    sys.exit(1)


def warn(msg: str) -> None:
    print(f"::warning::{msg}", file=sys.stderr)


print(f"connecting to batfish at {HOST}…")
bf = Session(host=HOST)
bf.set_network(NETWORK)
bf.init_snapshot(SNAPSHOT_PATH, name="ci", overwrite=True)

# 1. Parse status — accept PASSED and PARTIALLY_UNRECOGNIZED
# (Batfish flags EVPN address-family syntax as unrecognized but underlay parses cleanly)
parse = bf.q.fileParseStatus().answer().frame()
ok_status = {"PASSED", "PARTIALLY_UNRECOGNIZED"}
parsed_devices: set[str] = set()
for nodes in parse[parse["Status"].isin(ok_status)]["Nodes"]:
    parsed_devices.update(nodes or [])
missing = EXPECTED_DEVICES - parsed_devices
if missing:
    fail(f"devices failed to parse: {sorted(missing)}")
print(f"  ✓ all {len(EXPECTED_DEVICES)} devices parsed")

# 2. BGP session compatibility
bgp = bf.q.bgpSessionCompatibility().answer().frame()
if len(bgp) < EXPECTED_BGP_SESSIONS:
    fail(f"expected {EXPECTED_BGP_SESSIONS} BGP sessions, got {len(bgp)}")

bad = bgp[bgp["Configured_Status"] != "UNIQUE_MATCH"]
if not bad.empty:
    rows = bad[["Node", "Remote_Node", "Local_AS", "Remote_AS", "Configured_Status"]].to_string(index=False)
    fail(f"non-compatible BGP sessions:\n{rows}")
print(f"  ✓ all {len(bgp)} BGP sessions UNIQUE_MATCH")

# 3. L3 topology edges
edges = bf.q.layer3Edges().answer().frame()
if len(edges) < EXPECTED_L3_EDGES:
    fail(f"expected {EXPECTED_L3_EDGES} L3 edges, got {len(edges)}")
print(f"  ✓ {len(edges)} L3 edges recognized")

print("\nbatfish CI gate: GREEN")
