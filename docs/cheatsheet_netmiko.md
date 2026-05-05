# Netmiko cheat sheet

The lowest-level lib in the stack. Use it when NAPALM/Ansible doesn't
cover what you need, or when you want to feel exactly what's happening
on the wire.

## Common device_types

| Vendor / OS | device_type |
|---|---|
| Cisco IOS / IOS-XE | `cisco_ios` |
| Cisco NX-OS | `cisco_nxos` |
| Cisco IOS-XR | `cisco_xr` |
| Cisco ASA | `cisco_asa` |
| Arista EOS | `arista_eos` |
| Juniper Junos | `juniper_junos` |
| Nokia SR Linux | `nokia_srl` |
| Palo Alto PAN-OS | `paloalto_panos` |
| F5 BIG-IP | `f5_tmsh` / `f5_linux` |
| Linux (generic SSH host, FRR) | `linux` |

Full list: `pip show netmiko` → look at PLATFORMS in source, or `python -c "from netmiko.ssh_dispatcher import CLASS_MAPPER; print(sorted(CLASS_MAPPER))"`.

## Patterns

### Always use a context manager
```python
from netmiko import ConnectHandler

with ConnectHandler(**device) as conn:
    ...
```
Without `with`, a crash in your code leaves the SSH session dangling. Some
devices have a small concurrent-session cap and you'll lock yourself out.

### Read-only
```python
out = conn.send_command("show version")
out = conn.send_command("show ip int br", use_textfsm=True)  # parsed list[dict]
out = conn.send_command_timing("write mem")                    # for prompts that don't return cleanly
```

### Write
```python
conn.config_mode()
conn.send_config_set([
    "interface Loopback99",
    " ip address 10.99.99.1 255.255.255.255",
])
conn.exit_config_mode()
conn.save_config()
```

### Long-running commands
```python
out = conn.send_command("show tech-support", read_timeout=300)
```

### Save a session log (gold for debugging)
```python
device["session_log"] = f"/tmp/{device['host']}.session.log"
```
You get a complete record of every byte sent and received. When something
weird happens, you grep this first.

### Detecting prompts manually
```python
prompt = conn.find_prompt()      # current prompt string
conn.set_base_prompt()           # reset internal prompt tracking
```

## Failure modes that bite

| Symptom | Cause | Fix |
|---|---|---|
| `NetmikoTimeoutException` on connect | port 22 unreachable / wrong IP | check `nc -zv host 22` first |
| `NetmikoAuthenticationException` | wrong creds, or device wants enable | `secret="..."` for IOS, `auth_timeout=20` |
| `OSError: Socket is closed` | session timed out mid-run | shorter `keepalive`, or use `with` block |
| Output truncated | `"more"` paging | `conn.send_command("terminal length 0")` first, or use `cmd_verify=False` |
| `device_type` not detected | trying autodetect on a custom platform | always specify explicitly |

## When to drop down from Ansible / NAPALM to Netmiko

- The command/feature you need isn't in NAPALM and there's no Ansible module
- You're debugging *why* a higher-level tool failed and need to see raw I/O
- You're writing a one-off audit / one-off cleanup that doesn't justify a playbook
- Performance: Netmiko + threading is faster than Ansible for read-only pulls at scale
