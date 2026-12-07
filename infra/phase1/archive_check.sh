#!/usr/bin/env bash
# infra/phase1/archive_check.sh TAR: the source archive launch.sh sends an instance must hold what the
# instance's Python imports. Extracts TAR and imports every coord/ module from it alone (no other checkout
# on the path), so a module that loads a file the archive leaves out fails here, at launch or dry run, not in
# the instance's coord gate. Dec 7: coord/params_v1.py imported tools/params_v1_to_v2.py at load time,
# tools/ is not in the archive, and all four of sko42-261207's coordinators stopped at their coord gate.
#
# Exit 0 when every module imports; otherwise 1 and Python's message. Standard library only: every coord/
# module imports boto3 lazily and the solver's tables from bench/, which the archive holds.
set -euo pipefail
TAR=${1:?usage: archive_check.sh TAR}
X=$(mktemp -d)
trap 'rm -rf "${X:?}"' EXIT
tar -xzf "$TAR" -C "$X"
[ -d "$X/coord" ] || { echo "archive_check: $TAR has no coord/"; exit 1; }
MODS=$(cd "$X" && ls coord/*.py | sed -e 's|/|.|' -e 's|\.py$||' | grep -v '\.__init__$')
cd "$X"
env -u PYTHONPATH python3 - $MODS <<'EOF' || { echo "archive_check: a coord module does not import from the archive alone (infra/phase1/launch.sh's paths)"; exit 1; }
import importlib, sys
for m in sys.argv[1:]:
    importlib.import_module(m)
print(f"archive_check: {len(sys.argv) - 1} coord modules import from the archive")
EOF
