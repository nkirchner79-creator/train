#!/usr/bin/env bash
# Import an Arista cEOS-lab tarball as a Docker image so the topology can use it.
#
# Steps:
#   1. Sign up for a free arista.com account
#   2. arista.com → Software Downloads → EOS → cEOS-lab → cEOS-lab-4.32.x.tar
#   3. Drop the tarball anywhere; pass its path to this script
#   4. Then in lab.clab.yml uncomment the `arista_ceos` kind and the arista nodes
#
# Usage:
#   ./import-ceos.sh /path/to/cEOS-lab-4.32.2F.tar
#
# After it finishes, `docker images | grep ceos` should show the new image.

set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "usage: $0 /path/to/cEOS-lab-X.Y.Z.tar" >&2
    exit 1
fi

TARBALL="$1"

if [[ ! -f "$TARBALL" ]]; then
    echo "tarball not found: $TARBALL" >&2
    exit 1
fi

# Extract version from filename: cEOS-lab-4.32.2F.tar → 4.32.2F
VERSION=$(basename "$TARBALL" .tar | sed -E 's/^cEOS-lab-//')

if [[ -z "$VERSION" ]]; then
    echo "could not extract version from $TARBALL" >&2
    echo "expected name like cEOS-lab-4.32.2F.tar" >&2
    exit 1
fi

echo "importing $TARBALL → ceos:$VERSION"
docker import "$TARBALL" "ceos:$VERSION"

echo
echo "imported. Now edit topology/lab.clab.yml:"
echo "  1. Uncomment the arista_ceos kind under topology.kinds"
echo "     and set image: ceos:$VERSION"
echo "  2. Uncomment the arista1 / arista2 nodes"
echo "  3. Optionally add links to wire them in"
echo "  4. sudo containerlab destroy -t lab.clab.yml"
echo "     sudo containerlab deploy  -t lab.clab.yml"
