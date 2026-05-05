# Jinja2 cheat sheet — for network config generation

Jinja2 is a template engine. You give it a template file with placeholders
+ a context (a dict of variables); it produces text. For network config,
the text is config you push to a device.

## Always use StrictUndefined

```python
from jinja2 import Environment, FileSystemLoader, StrictUndefined

env = Environment(
    loader=FileSystemLoader("templates/"),
    undefined=StrictUndefined,   # raises on missing var instead of silently rendering ""
    trim_blocks=True,
    lstrip_blocks=True,
)
```

Without `StrictUndefined`, `{{ vrf_name }}` with no `vrf_name` in context
renders as empty string. You push `ip vrf` (no name) to the device. Device
does something unexpected. You debug for an hour. Set strict from day one.

## Common patterns

### Conditionals
```jinja
{% if vrf_name %}
ip vrf forwarding {{ vrf_name }}
{% endif %}
```

### Loops
```jinja
{% for prefix in advertised_prefixes %}
 network {{ prefix }}
{% endfor %}
```

### Filters
```jinja
description "{{ description | upper }}"
mtu {{ mtu | default(1500) }}
{{ ips | join(' ') }}
{{ name | replace('Gi', 'GigabitEthernet') }}
```

### Loop with index / first / last
```jinja
{% for nbr in neighbors %}
neighbor {{ nbr.ip }} remote-as {{ nbr.asn }}
neighbor {{ nbr.ip }} description "peer-{{ loop.index }}"
{% if loop.last %}
! end of neighbor list
{% endif %}
{% endfor %}
```

### Whitespace control

`trim_blocks=True` drops the newline AFTER a block tag.
`lstrip_blocks=True` strips leading whitespace from block tag lines.

You almost always want both. Without them you get extra blank lines all
over the rendered config.

## Custom filters (when filters aren't enough)

```python
def to_wildcard_mask(prefix_len: int) -> str:
    """30 → '0.0.0.3'"""
    bits = 32 - int(prefix_len)
    inv = (1 << bits) - 1
    return ".".join(str((inv >> shift) & 0xFF) for shift in (24, 16, 8, 0))

env.filters["wildcard"] = to_wildcard_mask
```
Then in template: `permit ip {{ network }} {{ prefix_len | wildcard }}`.

## Including / extending

### include — drop another template inline
```jinja
{% include 'partials/banner.j2' %}
```

### macro — function-like reusable block
```jinja
{% macro acl_entry(seq, action, src, dst) %}
 {{ seq }} {{ action }} ip {{ src }} {{ dst }}
{% endmacro %}

{{ acl_entry(10, 'permit', '10.0.0.0/8', 'any') }}
```

### extend — base + child template
`base.j2`:
```jinja
hostname {{ inventory_hostname }}
{% block interfaces %}{% endblock %}
{% block routing %}{% endblock %}
```
`leaf.j2`:
```jinja
{% extends 'base.j2' %}
{% block routing %}
router bgp {{ asn }}
 bgp router-id {{ loopback }}
{% endblock %}
```

## Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| Mysterious blank lines | `trim_blocks` / `lstrip_blocks` not set | set both to True |
| Variable rendering as `""` | `Undefined` instead of `StrictUndefined` | switch to strict; let it raise |
| Indentation off by one space | leading whitespace before `{%` | use `{%-` and `-%}` for whitespace strip |
| Loop produces extra commas | `{% if not loop.last %},{% endif %}` is ugly but works | or use `{{ items \| join(', ') }}` instead |
| Special chars in description | not quoted | always wrap free-form strings in template: `"{{ desc }}"` |

## When NOT to use Jinja2

- For YAML/JSON output: use Python's `yaml.safe_dump` / `json.dumps`. Templating structured data invites quoting bugs.
- For complex per-host logic: move it into Python, hand the template a clean dict.
- When the template gets `{% if %}` chains 5 deep: that's a sign the data model is wrong, not that you need a smarter template.
