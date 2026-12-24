#!/bin/zsh
# Runs jpy's own Python test files (ffm/suite.py's default list) against an installed two-backend jpy.
# ffm/suite.py points PYTHONPATH at the FFM sources; the wrapper below drops it, so the tests import
# the installed jpy, jpyutil and _jpy_select. The backend comes from JPY_BACKEND (default: auto).
# Usage: JAVA_HOME=<jdk> [JPY_BACKEND=jni|ffm] dual/suite.sh <venv>
cd "$(dirname "$0")/.."
venv=${1:?usage: dual/suite.sh <venv>}
wrapper=$PWD/ffm/build/dual-run/python-${venv:t}
mkdir -p ${wrapper:h}
print -r -- "#!/bin/sh
unset PYTHONPATH
exec ${venv:A}/bin/python \"\$@\"" > $wrapper
chmod +x $wrapper
PYTHON=$wrapper $wrapper ffm/suite.py $(python3 -c "import ast,sys; t=ast.parse(open('ffm/suite.py').read()); print(' '.join(next(ast.literal_eval(n.value) for n in t.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'DEFAULT')))")
