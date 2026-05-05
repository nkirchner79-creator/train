"""
Lesson 6 — Nornir: orchestrator written in Python.

Nornir is the "Ansible written in Python" alternative. You write Python
functions; Nornir runs them in parallel against an inventory. Output is
a Result object you compose into reports / dashboards / Slack messages.

What you'll learn:
  - InitNornir() loads config + inventory
  - nr.run(task=fn) executes `fn` against every host in the filtered set
  - Tasks compose: a task can call other tasks and aggregate their results
  - Threading by default; switch to multiprocessing for I/O-bound work
  - Result objects carry success/failure per host, with diagnostic detail

The win over a raw `for device in inventory:` loop: parallelism, retry,
result aggregation, structured failure reporting. The win over Ansible:
real Python — conditionals, loops, libraries, dependency injection.

Run with the lab up:
    cd ~/network-automation-training
    source .venv/bin/activate
    python python/lessons/06_nornir_audit.py
"""
from __future__ import annotations

from pathlib import Path

from nornir import InitNornir
from nornir.core.task import Result, Task
from nornir_netmiko.tasks import netmiko_send_command
from nornir_utils.plugins.functions import print_result

REPO = Path(__file__).resolve().parents[2]
NORNIR_CFG = REPO / "python" / "nornir" / "config.yaml"


def audit_host(task: Task) -> Result:
    """Run a few diagnostic commands and return a structured result."""
    out = task.run(
        task=netmiko_send_command,
        command_string="ip -br address",
        name="interfaces",
    )
    # Nested tasks accumulate under task.results; aggregate into one Result.
    return Result(
        host=task.host,
        result={
            "interfaces": out[0].result,
            "summary": f"{task.host.name} ok",
        },
    )


def main() -> None:
    nr = InitNornir(config_file=str(NORNIR_CFG))
    print(f"loaded {len(nr.inventory.hosts)} hosts: {list(nr.inventory.hosts)}")

    leaves = nr.filter(role="leaf")
    print(f"\nrunning audit_host against {len(leaves.inventory.hosts)} leaves…\n")

    result = leaves.run(task=audit_host)
    print_result(result)

    # Programmatic shape (for downstream tooling):
    print("\n── machine-readable summary ──")
    for hostname, host_result in result.items():
        ok = not host_result.failed
        print(f"  {hostname}: {'OK' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
