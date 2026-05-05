# TextFSM + ntc-templates

## Intro

`show ip interface brief` returns text. You can regex it by hand for one platform, or you can use TextFSM, which is a tiny state machine that runs templated regex patterns and produces structured rows. The community curates a library of these templates as **ntc-templates**, indexed by (platform, command).

Netmiko ships built-in support: pass `use_textfsm=True` and you get list-of-dicts back instead of a string.

```python
out = conn.send_command("show ip int brief", use_textfsm=True)
# [{'intf': 'Gi0/0', 'ipaddr': '10.0.0.1', 'status': 'up', ...}, ...]
```

## Authoring

A template has two halves: `Value` declarations and a `Start` state with regex transitions.

```
Value HOSTNAME ([A-Za-z0-9\-]+)

Start
  ^Hostname:\s+${HOSTNAME}\s*$$ -> Record
```

The pair lookup is driven by the `index` file in `ntc_templates/templates/index`:

```
Template, Hostname, Platform, Command
cisco_ios_show_version.textfsm, .*, cisco_ios, sh[[ow]] ver[[sion]]
```

## When templates miss

If `use_textfsm=True` finds no match, Netmiko returns the raw string. Always type-check the response.
