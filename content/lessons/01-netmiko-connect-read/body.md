# Netmiko: connect and read

## Intro

Raw paramiko gives you an SSH transport and a shell, nothing more. On a network device you also need:

- per-platform prompt detection (`R1#` vs `switch(config)#` vs `MX#`)
- paging suppression (`terminal length 0` on Cisco, `set cli screen-length 0` on Junos)
- timing tolerance for slow commands (`show tech-support` can take a minute)

Netmiko wraps paramiko with a per-vendor driver that handles those concerns. You pick the driver via `device_type`.

## Hands-on

```python
from netmiko import ConnectHandler

dev = {
    "device_type": "cisco_ios",   # picks CiscoIosSSH driver
    "host": "192.0.2.1",
    "username": "admin",
    "password": "redacted",
}
with ConnectHandler(**dev) as conn:
    out = conn.send_command("show version")
    print(out)
```

Two important behaviours:

1. On connect Netmiko sends `terminal length 0` so output isn't paused with `--More--`.
2. `send_command` polls until it sees the device prompt regex, then returns. If the device pauses (rare on `show` commands), you can switch to `send_command_timing` which uses inter-output silence as a stop signal.

## Reference

- `python/lessons/01_netmiko_show.py` in this repo (legacy script form)
- ipspace post `netmiko-overview`
