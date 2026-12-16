#!/usr/bin/env bash
# ScleraSplit installer. Runs as an unprivileged user, installs nothing at the
# system level, seeds nothing (there is no datastore) and EXITS - it never
# starts a long-running process.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"

# 1. Interpreter check. System prerequisites are documented in INSTALL.md and
#    are never installed by this script.
"$PY" -c 'import sys
if sys.version_info < (3, 9):
    raise SystemExit("ScleraSplit needs Python 3.9+; found %s" % sys.version.split()[0])'

# 2. Runtime and test dependencies: none. sclerasplit.py and the unittest suite
#    use the standard library only, so requirements.txt is intentionally empty.
"$PY" -m pip install -r requirements.txt >/dev/null 2>&1 \
    || echo 'sclerasplit: note: could not read requirements.txt; the tool needs no third-party packages'

if "$PY" -m pip --version >/dev/null 2>&1; then
    # 3. Upgrade packaging tooling first: old pip silently fails editable installs.
    "$PY" -m pip install --upgrade pip setuptools wheel >/dev/null 2>&1 \
        || echo 'sclerasplit: note: could not upgrade packaging tooling (offline?); continuing'
    # 4. Optional console script (`sclerasplit`). The tool itself runs without
    #    it: python3 sclerasplit.py [flags].
    "$PY" -m pip install --no-build-isolation --no-index -e . >/dev/null 2>&1 \
        || "$PY" -m pip install -e . >/dev/null 2>&1 \
        || echo "sclerasplit: note: console script not installed; run 'python3 sclerasplit.py' instead"
else
    echo 'sclerasplit: note: pip not found; the tool needs only the standard library'
fi

# 5. Cheap import self-check so a broken checkout fails here, not at first run.
"$PY" -c 'import sclerasplit'

echo 'ScleraSplit is ready. Try: python3 sclerasplit.py -f examples/sample.txt'
