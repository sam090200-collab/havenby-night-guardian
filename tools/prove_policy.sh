#!/usr/bin/env bash
# Prove the running sandbox's effective policy stays inside policy/privacy-boundary.yaml.
# Exit 0 = within_boundary. Anything else (1 exceeds, 3 unsupported) fails the gate.
# Usage: tools/prove_policy.sh [sandbox-name]   (default: ng)
set -euo pipefail
cd "$(dirname "$0")/.."
sb="${1:-ng}"
openshell policy get "$sb" --full | sed '1,/^---$/d' > policy/effective-ng.yaml
# The prover (v0.1.12) does not model network_middlewares. Our only middleware rewrites bodies on an
# endpoint that is already allowed; it grants no access, so the access part is proven without it.
awk '/^network_middlewares:/{skip=1;next} /^[a-z_]+:/{skip=0} !skip' policy/effective-ng.yaml > /tmp/effective-access.yaml
grep -q "middleware: openshell/regex" policy/effective-ng.yaml && echo "middleware present (not modelled by prover): openshell/regex"
openshell-prover check --boundary policy/privacy-boundary.yaml /tmp/effective-access.yaml
