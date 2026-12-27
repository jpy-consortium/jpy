"""
Builds a two-backend jpy wheel for the Python running this script, installs it into that Python, and
checks it on macOS, Linux and Windows: which backend each setting picks, jpy's own Python test files
through the installed wheel on each backend, that Python introspection shows the same on both
backends (ffm/tests/introspection_probe.py, same JDK), and Java starting Python from either jar.
The portable form of dual/experiment.sh and suite.sh.

Usage: python dual/ci.py
Needs: Maven, numpy, setuptools and wheel in this Python, and three JDKs: JDK 11 builds the JNI backend,
as jpy's release builds do; JDK 21 and 25+ run the checks. They are found in JDK11_HOME, JDK21_HOME
and JDK25_HOME, else in setup-java's JAVA_HOME_<feature>_<arch>.
Installs the wheel into this Python, so run it in a throwaway environment. Exit code 0 only if every
check passed.
"""
import difflib
import glob
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUAL = os.path.join(ROOT, 'dual')
sys.path.insert(0, os.path.join(ROOT, 'ffm'))
import suite  # noqa: E402  (ffm/suite.py: runs one test file and parses its counts)

sys.path.insert(0, os.path.join(ROOT, 'ffm', 'tests'))
import introspection_probe  # noqa: E402  (only its normalize(); importing it starts no JVM)

HAS_FFM = sys.version_info >= (3, 12)
WORK = tempfile.mkdtemp(prefix='jpy-dual-')
results: list[tuple[str, bool, str]] = []


def jdk(feature: int) -> str:
    home = os.environ.get('JDK%d_HOME' % feature)
    if not home:
        for key, value in os.environ.items():
            if key.startswith('JAVA_HOME_%d_' % feature):
                home = value
    if not home:
        sys.exit('dual/ci.py: set JDK%d_HOME' % feature)
    return home


def java(home: str) -> str:
    return os.path.join(home, 'bin', 'java' + ('.exe' if os.name == 'nt' else ''))


def record(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    print('%-6s %-44s %s' % ('OK' if ok else 'FAILED', name, detail), flush=True)


def run(cmd: list[str], env: Optional[dict[str, str]] = None, cwd: str = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, errors='replace',
                          shell=os.name == 'nt' and cmd[0] == 'mvn')


def build(jdk11: str, jdk25: str) -> str:
    """The JNI jar and extension modules (JDK 11), the FFM classes (JDK 25), then the wheel. Returns its path."""
    c_env = dict(os.environ, JAVA_HOME=jdk11)
    steps = [
        (['mvn', '-B', '-q', 'clean', 'package', '-DskipTests'], c_env),
        ([sys.executable, 'setup.py', 'build_ext'], c_env),
        ([sys.executable, os.path.join('ffm', 'ci.py'), 'build'], dict(os.environ, JAVA_HOME=jdk25)),
    ]
    for cmd, env in steps:
        proc = run(cmd, env)
        if proc.returncode != 0:
            print(proc.stdout[-4000:] + proc.stderr[-4000:])
            sys.exit('dual/ci.py: %s failed' % ' '.join(cmd[:3]))
    abi = 'cpython-%d%d' % sys.version_info[:2]
    build_dirs = [d for d in glob.glob(os.path.join(ROOT, 'build', 'lib.*')) if d.endswith(abi) or d.endswith(abi + 't')]
    if len(build_dirs) != 1:
        sys.exit('dual/ci.py: expected one JNI build directory for %s, found %r' % (abi, build_dirs))
    proc = run([sys.executable, os.path.join(DUAL, 'package.py'), build_dirs[0]], dict(os.environ, JAVA_HOME=jdk25))
    if proc.returncode != 0:
        print(proc.stdout + proc.stderr)
        sys.exit('dual/ci.py: package.py failed')
    return os.path.join(ROOT, proc.stdout.split('built ', 1)[1].strip())


def install(wheel: str) -> None:
    has_pip = run([sys.executable, '-m', 'pip', '--version']).returncode == 0
    cmd = ([sys.executable, '-m', 'pip', 'install'] if has_pip
           else ['uv', 'pip', 'install', '--python', sys.executable]) + ['--no-deps', '--force-reinstall', wheel]
    proc = run(cmd)
    if proc.returncode != 0:
        print(proc.stdout + proc.stderr)
        sys.exit('dual/ci.py: installing the wheel failed')
    print('installed', os.path.basename(wheel), flush=True)


def clean_env(**extra: str) -> dict[str, str]:
    """No PYTHONPATH, so the installed jpy, jpyutil and _jpy_select are the ones imported."""
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'JPY_BACKEND')}
    env.update(extra)
    return env


def python_first(jdk21: str, jdk25: str) -> None:
    """Which backend each setting picks, from a folder without the repository's jpyutil.py."""
    shutil.copy(os.path.join(DUAL, 'pyfirst.py'), WORK)
    cases = [
        ('JDK 25, auto', jdk25, '-', 'backend ffm' if HAS_FFM else 'backend jni'),
        ('JDK 21, auto', jdk21, '-', 'backend jni'),
        ("JDK 25, backend='jni'", jdk25, 'jni', 'backend jni'),
    ]
    if HAS_FFM:
        cases.append(("JDK 21, backend='ffm'", jdk21, 'ffm', 'needs JDK 25 or newer'))
    for label, home, arg, expected in cases:
        proc = run([sys.executable, os.path.join(WORK, 'pyfirst.py'), arg], clean_env(JAVA_HOME=home), cwd=WORK)
        line = next((ln for ln in proc.stdout.splitlines() if ln.startswith(('backend', 'ERROR'))),
                    (proc.stdout + proc.stderr).strip().splitlines()[-1:] or ['no output'])
        line = line if isinstance(line, str) else line[0]
        record('python-first ' + label, expected in line, line)


def suites(jdk21: str, jdk25: str) -> None:
    """jpy's own Python test files through the installed wheel, once per backend."""
    os.makedirs(suite.LOGS, exist_ok=True)
    configs = [('jni', 'JDK 25', jdk25), ('auto', 'JDK 21', jdk21)]
    if HAS_FFM:
        configs.insert(1, ('ffm', 'JDK 25', jdk25))
    for backend, label, home in configs:
        env = clean_env(JAVA_HOME=home, JPY_BACKEND=backend)
        title = "jpy's suite, JPY_BACKEND=%s, %s" % (backend, label)
        ok = suite.run_section(title, suite.DEFAULT, sys.executable, env)
        record(title, ok, '')


def introspection(jdk25: str) -> None:
    """
    The same introspection facts on both backends, on the same JDK, apart from the differences
    introspection_probe.KNOWN lists. Overload order is compared too: both backends list overloads in
    Class.getMethods() order, which a JDK update can change, so a stored reference would go stale.
    """
    if not HAS_FFM:
        return
    probe = os.path.join(ROOT, 'ffm', 'tests', 'introspection_probe.py')
    facts = {}
    for backend in ('jni', 'ffm'):
        proc = run([sys.executable, probe, os.path.join(ROOT, 'target', 'classes')],
                   clean_env(JAVA_HOME=jdk25, JPY_BACKEND=backend), cwd=WORK)
        lines = [ln for ln in proc.stdout.splitlines() if ' = ' in ln]
        if proc.returncode != 0 or not lines:
            record('introspection probe, ' + backend, False, (proc.stdout + proc.stderr).strip()[-400:])
            return
        facts[backend] = introspection_probe.normalize(lines)
    diff = list(difflib.unified_diff(facts['jni'], facts['ffm'], 'jni', 'ffm', lineterm='', n=0))
    if diff:
        print('\n'.join(diff[:80]), flush=True)
    record('introspection, jni vs ffm, JDK 25', not diff,
           '%d facts' % len(facts['jni']) if not diff else '%d differing lines' % (len(diff) - 2))


def java_first(jdk25: str) -> None:
    """Java starts Python from either jar, with a config that python -m jpyutil wrote on JDK 25."""
    cfg_dir = os.path.join(WORK, 'cfg')
    os.makedirs(cfg_dir, exist_ok=True)
    proc = run([sys.executable, '-m', 'jpyutil', '-o', cfg_dir], clean_env(JAVA_HOME=jdk25), cwd=cfg_dir)
    cfg = os.path.join(cfg_dir, 'jpyconfig.properties')
    if proc.returncode != 0 or not os.path.exists(cfg):
        record('java-first: write config', False, (proc.stdout + proc.stderr).strip()[-300:])
        return
    with open(cfg) as f:
        jpy_lib = next((ln.split('=', 1)[1].strip() for ln in f if ln.startswith('jpy.jpyLib')), '?')
    print('config jpy.jpyLib = ' + jpy_lib, flush=True)
    jni_jar = [j for j in glob.glob(os.path.join(ROOT, 'target', 'jpy-*.jar'))
             if not j.endswith(('-sources.jar', '-javadoc.jar'))][0]
    jars = [('JNI jar', jni_jar, 'jni')]
    if HAS_FFM:
        jars.append(('FFM jar', glob.glob(os.path.join(ROOT, 'ffm', 'build', 'dist', 'jpy-ffm-*.jar'))[0], 'ffm'))
    env = clean_env(PYTHONHOME=sys.base_prefix)
    for label, jar, backend in jars:
        proc = run([java(jdk25), '--enable-native-access=ALL-UNNAMED', '-cp', jar, '-Djpy.config=' + cfg,
                    os.path.join(DUAL, 'JavaFirst.java')], env, cwd=WORK)
        line = next((ln for ln in proc.stdout.splitlines() if ln.startswith('python jpy')), None)
        expected = os.path.join('_jpy_backends', backend, 'jpy')
        ok = proc.returncode == 0 and line is not None and expected in line and line.endswith('-> 5')
        record('java-first ' + label, ok, line or (proc.stdout + proc.stderr).strip()[-400:])


def main() -> int:
    jdk11, jdk21, jdk25 = jdk(11), jdk(21), jdk(25)
    print('python %s on %s; JDK 11 %s; JDK 21 %s; JDK 25 %s'
          % (sys.version.split()[0], sys.platform, jdk11, jdk21, jdk25), flush=True)
    install(build(jdk11, jdk25))
    python_first(jdk21, jdk25)
    suites(jdk21, jdk25)
    introspection(jdk25)
    java_first(jdk25)
    print('\nsummary')
    for name, ok, detail in results:
        print('%-6s %s' % ('OK' if ok else 'FAILED', name))
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == '__main__':
    sys.exit(main())
