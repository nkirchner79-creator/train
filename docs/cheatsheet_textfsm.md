# TextFSM + ntc-templates cheat sheet

Turn unstructured CLI output into structured Python data. The community
has already written ~600 templates; you reach for it before writing your own.

## Easy path — Netmiko + ntc-templates auto-pick

```python
parsed = conn.send_command("show ip interface brief", use_textfsm=True)
# returns list[dict] like:
# [{"intf": "GigabitEthernet0/0", "ipaddr": "10.0.0.1", "status": "up", "proto": "up"}]
```

Netmiko looks up a template matching `(device_type, command)` from
ntc-templates. If a template exists, you get list[dict]. If not, you get
the raw string back (silent fallback — set `use_textfsm=True` AND check
return type if you can't be sure).

## Find templates

```bash
python -c "import ntc_templates; print(ntc_templates.__file__)"
# → ~/.venv/lib/python3.12/site-packages/ntc_templates/__init__.py
ls ~/.venv/lib/python3.12/site-packages/ntc_templates/templates/ | head -20
```

Or browse online: https://github.com/networktocode/ntc-templates/tree/master/ntc_templates/templates

## Anatomy of a template

A `.textfsm` file:
```
Value INTF (\S+)
Value IP_ADDRESS (\S+)
Value STATUS (up|down|administratively\s+down)
Value PROTO (up|down)

Start
  ^${INTF}\s+${IP_ADDRESS}\s+\S+\s+\S+\s+${STATUS}\s+${PROTO} -> Record
```

- `Value` — capture groups, named, regex
- `Start` — initial state
- `Record` — emit a row, reset captures
- `->` — state transitions

## Writing your own (the FRR / Linux case)

```python
import textfsm
from io import StringIO

template_text = """
Value INTF (\\S+)
Value STATE (UP|DOWN|UNKNOWN)
Value IP (\\S+)

Start
  ^\\d+:\\s+${INTF}\\s+${STATE}\\s+${IP} -> Record
"""
template = textfsm.TextFSM(StringIO(template_text))

raw_output = """\
1: lo               UNKNOWN        127.0.0.1/8
2: eth0             UP             172.31.10.21/24
3: eth1             UP             10.0.1.1/24
"""

parsed = template.ParseTextToDicts(raw_output)
# [{"INTF": "lo", ...}, {"INTF": "eth0", ...}, {"INTF": "eth1", ...}]
```

## The pattern that comes up everywhere

```python
def get_interfaces_structured(conn, device_type):
    raw = conn.send_command("show ip int brief")
    parsed = conn.send_command("show ip int brief", use_textfsm=True)

    if isinstance(parsed, list):  # ntc-templates handled it
        return parsed

    # Fallback: parse it yourself or fail loud
    raise NotImplementedError(
        f"no ntc-template for ({device_type}, 'show ip int brief'); "
        f"raw output preview: {raw[:200]}"
    )
```

Don't silently degrade to raw text. Either you get structured data or you
fail loud — that's the contract.

## Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| `parsed` is a string, not a list | no template matched (device_type / command mismatch) | check the templates dir for the exact pair |
| Some rows missing | template's regex is too strict | run with `parser.error_state_action = 'continue'` and inspect what got dropped |
| Wrong field count | command output format differs by IOS version | parameterize the template or add an alternate `Value` |
| TextFSM template says "match" but values are blank | `Required` flag not set on a key field | add `Required` to the `Value` line |
