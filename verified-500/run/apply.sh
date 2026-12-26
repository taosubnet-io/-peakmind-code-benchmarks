#!/bin/bash
# Only inside a fresh SWE-bench image. The patch is data. Order and flags are those of SWE-bench 4.1.0.
set -u
cd /testbed
test -s "$1" || exit 41
git apply --verbose "$1" || git apply --verbose --reject "$1" || patch --batch --fuzz=5 -p1 -i "$1" || exit 42
