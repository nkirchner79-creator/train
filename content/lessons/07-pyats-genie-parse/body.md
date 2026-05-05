# pyATS + Genie: testbed, parse, learn, diff

## Testbed

A pyATS testbed is a YAML file describing your inventory:

```yaml
# testbed.yaml
testbed:
  name: lab1
  credentials:
    default:
      username: admin
      password: "%ENV{LAB_PASSWORD}"

devices:
  r1:
    os: iosxe
    type: router
    connections:
      cli:
        protocol: ssh
        ip: 192.0.2.1
  r2:
    os: iosxe
    type: router
    connections:
      cli:
        protocol: ssh
        ip: 192.0.2.2
```

Load it:

```python
from genie.testbed import load
tb = load("testbed.yaml")
r1 = tb.devices["r1"]
r1.connect(log_stdout=False)
```

Validate before run:

```bash
pyats validate testbed --testbed-file testbed.yaml
```

## Parse

`device.parse(<show command>)` runs the command, looks up a registered parser, returns a dict:

```python
out = r1.parse("show version")
# {'version': {'platform': 'C9300', 'version': '17.6.4', ...}}
```

Two distinct failure classes to recognize:

1. **No parser registered** for that `(platform, command)` pair. The Genie library doesn't know how to translate the device's text output. Solution: check the **Genie feature browser** (https://pubhub.devnetcloud.com/media/genie-feature-browser/docs/#/parsers) for coverage; if missing, write your own parser with `@parser_metadata` and contribute upstream.

2. **Parser exists but device output is empty.** The command was understood but produced no data on this device (e.g., `show bgp summary` on a router with no BGP configured). `parse()` returns an empty dict or raises `SchemaEmptyParserError` depending on the parser's contract. Treat empty as a real signal — it usually means the feature isn't configured.

The parser library is **genielibs**: one parser per platform + show command pair, registered via `@parser_metadata`. Browse `genielibs/pkgs/sdk-pkg/src/genie/libs/parser/iosxe/show_*.py` to see what's covered.

## Learn

`device.learn("<feature>")` is the abstraction over `parse()`. Instead of one command, it runs the right *set* of commands for a feature (e.g. for `bgp`: `show bgp summary`, `show bgp neighbors`, `show bgp all`) and returns a unified state object:

```python
bgp_pre = r1.learn("bgp")
# Apply your change here...
bgp_post = r1.learn("bgp")

diff = bgp_post.diff(bgp_pre)
print(diff)
# Shows added/removed/modified neighbors, prefix counts, sessions
```

This is the **pre/post-change validation** pattern. It's the most-asked pyATS interview question because it directly maps to "how do you prove your change didn't break BGP?"

Available features include: `bgp`, `ospf`, `interface`, `vrf`, `routing`, `arp`, `mpls`, `vlan`, and others — `genie list features` shows them all.

## Reference

- `vendor/cisco-pyats-workshop/workshop.md` — Cisco Live DEVWKS-2808, full beginner walkthrough (Apache-2.0)
- `vendor/cisco-dnac-pyats/dnac_job.py` — pyATS Job structure example
- pyATS docs: https://pubhub.devnetcloud.com/media/pyats/docs/
- Genie docs: https://pubhub.devnetcloud.com/media/genie-docs/docs/
- **Genie feature browser** (parser coverage lookup): https://pubhub.devnetcloud.com/media/genie-feature-browser/docs/#/parsers
- pyATS parsing doc (Cisco DevNet): https://developer.cisco.com/docs/pyats/parsing-device-output/
