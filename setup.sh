#!/usr/bin/env bash
# One-shot bootstrap: Python venv + deps + Ansible collections + Docker pre-pulls.
# Re-runnable; safe to run twice.
set -euo pipefail

cd "$(dirname "$0")"
REPO=$(pwd)

echo "== bootstrap network-automation-training =="

# 1. Python venv
if [[ ! -d .venv ]]; then
    echo "-- creating .venv"
    python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
echo "-- python: $(python --version)"

# 2. Python deps
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3. Ansible collections
ansible-galaxy collection install -r ansible/requirements.yml --force

# 4. pre-commit hooks (optional but recommended)
if command -v pre-commit >/dev/null 2>&1; then
    pre-commit install
fi

# 5. Pre-pull container images so first `clab deploy` is fast
echo "-- pre-pulling lab images (may take a few minutes)"
for img in \
    ghcr.io/nokia/srlinux:latest \
    docker.io/frrouting/frr:latest \
    docker.io/library/alpine:3.20 \
; do
    sudo docker pull "$img" || echo "  warn: failed to pull $img"
done

# 6. Containerlab itself (one-line installer if not present)
if ! command -v containerlab >/dev/null 2>&1; then
    echo "-- installing containerlab"
    curl -fsSL https://get.containerlab.dev | sudo bash
fi

echo
echo "== bootstrap done =="
echo
echo "Next steps:"
echo "  1. source .venv/bin/activate"
echo "  2. cd topology && sudo containerlab deploy -t lab.clab.yml"
echo "  3. cd ../ansible && ansible-playbook playbooks/01_facts.yml"
echo "  4. python python/lessons/01_netmiko_show.py"
echo
echo "If 'docker' commands ask for sudo every time, run 'newgrp docker' or"
echo "log out / log back in (your shell needs to pick up the docker group)."
