#!/usr/bin/env bash
# Prove the running sandbox's effective policy stays inside policy/privacy-boundary.yaml.
# Exit 0 = within_boundary. Anything else (1 exceeds, 3 unsupported) fails the gate.
# Usage: tools/prove_policy.sh [sandbox-name]   (default: ng)
set -euo pipefail
cd "$(dirname "$0")/.."
sb="${1:-ng}"
openshell policy get "$sb" --full | sed '1,/^---$/d' > policy/effective-ng.yaml
openshell-prover check --boundary policy/privacy-boundary.yaml policy/effective-ng.yaml
