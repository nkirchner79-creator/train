# Ansible network cheat sheet

The collections you'll actually use, and what each is good for.

## Collections by vendor

| Vendor | Collection | Common modules |
|---|---|---|
| Cisco IOS / IOS-XE | `cisco.ios` | `ios_command`, `ios_config`, `ios_facts`, `ios_acls`, `ios_interfaces`, `ios_l3_interfaces`, `ios_bgp_global` |
| Cisco NX-OS | `cisco.nxos` | `nxos_command`, `nxos_config`, `nxos_facts`, `nxos_vlans`, `nxos_bgp_neighbor` |
| Cisco IOS-XR | `cisco.iosxr` | similar shape; `iosxr_*` |
| Arista EOS | `arista.eos` | `eos_command`, `eos_config`, `eos_facts`, `eos_acls`, `eos_l3_interfaces` |
| Juniper Junos | `juniper.junos` | `junos_command`, `junos_config`, `junos_facts`, `junos_l3_interfaces` |
| Nokia SR Linux | `nokia.srlinux` | `srlinux_command`, `srlinux_config`, `srlinux_get` |
| Generic NETCONF | `ansible.netcommon` | `netconf_get`, `netconf_config` |
| Generic CLI | `ansible.netcommon` | `cli_command`, `cli_config` (with `network_cli` connection) |

Install: `ansible-galaxy collection install cisco.ios arista.eos juniper.junos nokia.srlinux`.

## Two patterns: `*_command` vs `*_config` vs the resource modules

### `*_command` — read-only, raw text
```yaml
- cisco.ios.ios_command:
    commands:
      - show version
      - show ip int br
  register: result
```
Returns raw stdout. Use for facts gathering / verification / one-off probes.

### `*_config` — push raw config lines
```yaml
- cisco.ios.ios_config:
    lines:
      - interface Loopback99
      -  ip address 10.99.99.1 255.255.255.255
    parents: []
```
Closer to "send_config_set" in Netmiko. Idempotent in a coarse sense
(diffs the running config), but you're still writing CLI strings.

### Resource modules — declarative, idempotent, structured
```yaml
- cisco.ios.ios_l3_interfaces:
    config:
      - name: GigabitEthernet0/0
        ipv4:
          - address: 10.0.0.1/24
    state: replaced
```
This is what JDs mean by "idempotent network automation." The module
queries current state, computes the diff, applies only what's needed.
Resource modules exist for ACLs, BGP, OSPF, L2/L3 interfaces, VLANs, etc.

**Rule of thumb:** use resource modules when one exists. Fall back to
`*_config` only when it doesn't, fall back to `*_command` only for read.

## Connection setups

### `network_cli` — SSH-with-prompt-tracking
```yaml
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios     # full FQCN
ansible_user: admin
ansible_password: ...
ansible_become: true                  # for enable mode on Cisco
ansible_become_method: enable
ansible_become_password: ...
```

### `netconf` — for NETCONF-capable devices
```yaml
ansible_connection: ansible.netcommon.netconf
ansible_user: admin
ansible_password: ...
ansible_port: 830
```

### `httpapi` — for REST-only devices
```yaml
ansible_connection: ansible.netcommon.httpapi
ansible_network_os: arista.eos.eos
ansible_httpapi_use_ssl: true
ansible_httpapi_validate_certs: false
```

## Idempotent run pattern

Always run with `--check --diff` first to preview:
```bash
ansible-playbook playbook.yml --check --diff
```

Then real run:
```bash
ansible-playbook playbook.yml --diff
```

Second consecutive run should produce 0 changes — that's idempotency. If
it doesn't, your task is using `*_command` instead of a resource module
or `*_config`, or your task has a `command` shell call that's always changed.

## Block + rescue + always — the rollback pattern

```yaml
tasks:
  - block:
      - name: Snapshot
        ...
      - name: Apply
        ...
      - name: Verify
        ...
  rescue:
      - name: Restore snapshot
        ...
  always:
      - name: Tidy up artifacts
        ...
```

`rescue` only runs if `block` raises. `always` always runs.

## Vault / secrets

Never commit credentials. Two options:
```bash
ansible-vault create group_vars/all/vault.yml
ansible-vault edit group_vars/all/vault.yml
ansible-playbook playbook.yml --vault-password-file ~/.vault_pass
```
Or use environment vars: `ansible_password: "{{ lookup('env', 'NET_PASS') }}"`.

## Failure modes that bite

| Symptom | Cause | Fix |
|---|---|---|
| `Failed to connect to the host via ssh` | `host_key_checking` not disabled | `ANSIBLE_HOST_KEY_CHECKING=False` or set in `ansible.cfg` |
| Module says "changed" every run | Using `*_command` for state changes (always changed) | Switch to `*_config` or resource module |
| `become` + network_cli oddly silent | enable password missing | `ansible_become_password` set per host |
| Slow first connection, fast subsequent | normal — `ControlPersist` re-uses SSH session | leave it on |
| `ansible-lint` complains about `command:` | use `ansible.builtin.command` and `changed_when:` | always set `changed_when` for shell tasks |
