# Nornir: inventory + filtered tasks

## Inventory

The `SimpleInventory` plugin reads three YAML files:

```
hosts.yaml      # per-device: hostname, port, username, groups, data, connection_options
groups.yaml     # group-level shared config
defaults.yaml   # final fallback
```

Resolution is host → groups (in order) → defaults. A host can list multiple groups; the first wins by attribute.

```yaml
# hosts.yaml
r1:
  hostname: 192.0.2.1
  groups: [edge, ios]
  data:
    site: dc1
```

## Tasks

A task is any callable `(task: Task) -> Result`. Run it across the inventory:

```python
from nornir import InitNornir
from nornir.core.filter import F
from nornir_netmiko.tasks import netmiko_send_command

nr = InitNornir(config_file="config.yaml")
edge = nr.filter(F(groups__contains="edge"))
res = edge.run(task=netmiko_send_command, command_string="show version")
```

`res` is a `AggregatedResult` keyed by host. Each value is a `MultiResult`; each child is a `Result` with `.result`, `.exception`, `.changed`.
