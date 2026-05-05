# Jinja2 + NAPALM replace

## Render

Jinja2 separates "what data" from "what config". You write a template once and feed it inventory dicts.

```jinja
hostname {{ hostname }}
{% for i in interfaces %}
interface {{ i.name }}
 description {{ i.description }}
 ip address {{ i.ip }} {{ i.mask }}
 no shutdown
{% endfor %}
```

`{{ ... }}` prints; `{% ... %}` controls flow.

## Push

NAPALM gives you four primitives:

| Method | Effect |
|---|---|
| `load_replace_candidate(filename=...)` | Stage a full config replace |
| `load_merge_candidate(...)` | Stage a partial merge |
| `compare_config()` | Unified diff of running vs candidate |
| `commit_config()` / `discard_config()` | Activate or throw away |

Pattern:

```python
with napalm.get_network_driver("ios")(**dev) as nd:
    nd.load_replace_candidate(filename="render/r1.cfg")
    print(nd.compare_config())          # human review
    nd.commit_config()                  # or discard_config()
```

If commit fails mid-flight on platforms that support it (IOS-XR, Junos, EOS), NAPALM rolls back to the prior candidate. On IOS classic, replace is implemented via "configure replace" which is atomic from the device's view.

## Why replace+commit beats line-by-line

- **Atomic**: half-applied configs don't leave the device in a broken state.
- **Diffable**: you see exactly what's changing before activating.
- **Idempotent**: re-running with the same input produces zero diff.
- **Rollback**: commit-confirm windows on platforms that support it.
