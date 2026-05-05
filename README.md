# Network Automation Training Lab

A hands-on lab for learning Python and Ansible for network automation — the kind every JD asks for. Built to map directly onto JD bullet points so you can point at code in this repo when interviewing.

## What's in here

```
network-automation-training/
├── topology/                  Containerlab topology files (the lab itself)
├── ansible/
│   ├── inventory/             Hosts + groupvars/hostvars
│   ├── playbooks/             Lessons 01-05 — Ansible side
│   └── roles/                 Reusable role examples
├── python/
│   ├── lessons/               Lessons 01-06 — Python side (Netmiko/NAPALM/Nornir)
│   └── nornir/                Nornir inventory + tasks
├── templates/                 Jinja2 config templates (used by both sides)
├── docs/                      Cheat sheets + per-lesson notes
└── .pre-commit-config.yaml    ruff + yamllint + ansible-lint on every commit
```

## Setup (one-time)

```bash
# Activate the Python venv
cd ~/network-automation-training
source .venv/bin/activate

# Bring up the lab (3-node BGP topology with Nokia SR Linux + FRR)
cd topology && sudo containerlab deploy -t lab.clab.yml

# Verify lab is up
sudo containerlab inspect -t lab.clab.yml
```

## Curriculum (week-by-week)

Each lesson is paired: Python first to learn the primitive, then Ansible to learn the production pattern.

| Lesson | Python | Ansible | JD bullet point this teaches |
|---|---|---|---|
| **1. Connect & read** | `python/lessons/01_netmiko_show.py` | `ansible/playbooks/01_facts.yml` | "Multi-vendor SSH automation" |
| **2. Structured output** | `python/lessons/02_napalm_facts.py` + `04_textfsm_parse.py` | `ansible/playbooks/02_audit.yml` | "Parsing CLI output into structured data" |
| **3. Templated config push** | `python/lessons/05_jinja2_render.py` | `ansible/playbooks/03_push_config.yml` | "Jinja2 templating for config generation" |
| **4. Inventory at scale** | `python/lessons/06_nornir_audit.py` | `ansible/inventory/` group/host vars | "Inventory management; group variables" |
| **5. Verify & rollback** | `python/lessons/07_napalm_replace.py` | `ansible/playbooks/05_acl_rollback.yml` | "Idempotent config push with rollback" |

## What you'll be able to claim on a résumé after finishing

- "Wrote multi-vendor network automation in Python (Netmiko, NAPALM, Nornir) and Ansible against a containerized lab (Nokia SR Linux, FRR)."
- "Built parsing pipelines using TextFSM/ntc-templates and Jinja2-templated config generation."
- "Implemented idempotent config push with verification and rollback."
- "Set up CI lint (ansible-lint, yamllint, ruff) via pre-commit hooks; all playbooks run clean."

Each one is grounded in code in this repo. When the recruiter asks "show me," you have something to show.

## Lab platform: containerlab

[Containerlab](https://containerlab.dev) is what replaced GNS3/EVE-NG for code-first labs. You define a topology in YAML, it spins up containers in seconds. The default topology in `topology/lab.clab.yml` uses **only freely-pullable images** so you can practice without vendor logins.

To upgrade with Arista cEOS-lab (the most JD-relevant Cisco-flavored CLI):

1. Make a free arista.com account
2. Download `cEOS-lab-4.32.x.tar` from arista.com → Software Downloads → EOS → cEOS-lab
3. Drop it into `topology/`
4. Run `topology/import-ceos.sh` (provided) — imports it as a Docker image
5. Uncomment the `arista` nodes in `topology/lab.clab.yml`

## Running lessons

```bash
# Python lessons
source .venv/bin/activate
python python/lessons/01_netmiko_show.py

# Ansible lessons
cd ansible
ansible-playbook playbooks/01_facts.yml
```

Each lesson script has a header comment explaining what it does, what to look at when it runs, and what to try modifying. Treat it as a self-paced course.

## Cheat sheets

- `docs/cheatsheet_netmiko.md` — common Netmiko patterns
- `docs/cheatsheet_ansible_network.md` — module names per vendor
- `docs/cheatsheet_jinja2.md` — filters and patterns for config rendering
- `docs/cheatsheet_textfsm.md` — when to reach for it, how to find/write templates

## `nettrain` — interactive training app

The `nettrain` package adds a CLI training app on top of this repo: TOML-defined lessons with grading, SM-2 spaced-repetition flashcards and "redo" drills, Mermaid diagrams (rendered via mmdc), per-cue sound effects, and an embedded Anthropic-SDK assistant that can answer questions in lesson context or modify lessons in-place.

### Quick start

```bash
cd ~/network-automation-training
source .venv/bin/activate
pip install -e .

nettrain init                                    # bootstrap ~/.nettrain/, ingest, migrate
nettrain doctor                                  # mmdc, audio, OAuth, db sanity
nettrain lessons list
nettrain lessons run 01-netmiko-connect-read     # interactive lesson
nettrain cards review --limit 5                  # review due flashcards
nettrain ask "Why does Netmiko need device_type?"
nettrain diagram render-all                      # render all .mmd → SVG
```

State (per-machine, not git-tracked) lives at `~/.nettrain/`:

```
~/.nettrain/
├── progress.db          SQLite (lessons, sessions, attempts, cards, drills, source_doc + FTS5)
├── conversations/       Per-session JSONL of assistant turns
├── render-cache/        sha256-keyed mermaid SVGs
└── settings.toml        Optional overrides (sound on/off, model, audio trace)
```

Lessons are TOML + body markdown under `content/lessons/<slug>/`:

```
content/lessons/01-netmiko-connect-read/
├── lesson.toml          metadata + sections + checks + cards + drills
├── body.md              rendered as the lesson narrative
└── tests/               optional pytest checks (kind="pytest")
```

Mermaid diagrams live at `assets/diagrams/*.mmd` and render via the puppeteer config at `assets/diagrams/.puppeteer.json` (Ubuntu sandbox-free flags).

### Sound

Generated sine-tone WAVs at `assets/sounds/{correct,incorrect,next_item,next_section,lesson_complete,streak,hint}.wav`. Set `NETTRAIN_NO_SOUND=1` to silence, or `NETTRAIN_AUDIO_TRACE=/path` to log cue names instead of playing (used by self-validation).

### Embedded assistant

`nettrain/assistant/client.py` wraps the Anthropic SDK with a tool-use loop. Auth resolves OAuth token first (`~/.claude/.credentials.json`), then `ANTHROPIC_API_KEY`. Tools: `read_lesson`, `write_lesson`, `generate_exercise`, `render_diagram`, `search_sources`, `list_progress`. The assistant can edit lessons atomically:

```bash
nettrain assistant modify 01-netmiko-connect-read \
  "add a card explaining what send_config_set returns"
```
