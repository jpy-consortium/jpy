"""
Checks the FFM jpy's hand-written downcall declarations against CPython's own headers, using
jextract. A dev-time check: it needs jextract and each Python's headers, so normal builds and CI
do not run it.

For each Python, jextract generates descriptors for every function the bridge binds: first from
the Limited API view (Py_LIMITED_API set to that version), then from the full headers for the
rest. ffm/jextract-check/SignatureCheck.java then loads the bridge's real MethodHandles, with that
Python's libpython, and compares each handle's type with the generated descriptor. Any difference
(an int where the header says long, a missing argument, a wrong return) fails the check.

Usage: python ffm/jextract_check.py [python ...]
       (default: the venvs under ffm/build/venvs that ffm/sweep.sh makes)
Env:   JEXTRACT   path to the jextract launcher (default: jextract on PATH)
       JAVA_HOME  JDK 25+ (default: sdkman Temurin 25)
Run ffm/build.sh first.
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(ROOT, 'ffm', 'java', 'org', 'jpy', 'ffm')
CLASSES = os.path.join(ROOT, 'ffm', 'build', 'classes')
OUT = os.path.join(ROOT, 'ffm', 'build', 'jextract-check')
CHECKER = os.path.join(ROOT, 'ffm', 'jextract-check', 'SignatureCheck.java')
JAVA_HOME = os.environ.get('JAVA_HOME') or os.path.expanduser('~/.sdkman/candidates/java/25.0.3-tem')

# NAME = dc("Symbol", ...) or NAME = CPython.dc("Symbol", ...)
DC = re.compile(r'MethodHandle\s+(\w+)\s*=\s*(?:CPython\.)?dc\(\s*"(\w+)"', re.S)
# NAME = optional(FunctionDescriptor..., "Symbol", "Fallback")
OPTIONAL = re.compile(r'MethodHandle\s+(\w+)\s*=\s*optional\((.*?)\);', re.S)
# Handles that cannot be created without a running interpreter (see the note in declarations()).
UNCHECKED = {'Py_REFCNT'}


def declarations():
    """(owner class, field, [symbols]) for every downcall handle declared with dc() or optional().

    CPython.Refcnt.FUNCTION (Py_REFCNT, 3.14+) is left out: loading its holder class also reads
    the object header layout through PyObject_Type, which needs an initialized interpreter.
    """
    result = []
    for name in sorted(os.listdir(SOURCES)):
        if not name.endswith('.java'):
            continue
        text = open(os.path.join(SOURCES, name)).read()
        owner = name[:-len('.java')]
        for field, symbol in DC.findall(text):
            result.append((owner, field, [symbol]))
        for field, body in OPTIONAL.findall(text):
            result.append((owner, field, re.findall(r'"(\w+)"', body)))
    return result


def python_facts(python):
    code = ("import sys, sysconfig, jpy; "
            "print(sysconfig.get_path('include')); print(sys.hexversion); "
            "print(int(bool(sysconfig.get_config_var('Py_GIL_DISABLED')))); "
            "print(jpy._libpython_path()); print(sys.version.split()[0])")
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, 'ffm', 'python'))
    out = subprocess.run([python, '-c', code], capture_output=True, text=True, check=True, env=env)
    include, hexversion, free_threaded, libpython, version = out.stdout.split('\n')[:5]
    return include, int(hexversion), free_threaded == '1', libpython, version


def run_jextract(jextract, include, symbols, package, header_class, out_dir, limited_hex=None):
    cmd = [jextract, '--output', out_dir, '-t', package, '--header-class-name', header_class, '-I', include]
    if sys.platform == 'darwin':
        sdk = subprocess.run(['xcrun', '--show-sdk-path'], capture_output=True, text=True).stdout.strip()
        if sdk:
            cmd += ['-I', os.path.join(sdk, 'usr', 'include')]
    if limited_hex is not None:
        cmd += ['-D', 'Py_LIMITED_API=0x%08X' % limited_hex]
    for s in symbols:
        cmd += ['--include-function', s]
    cmd.append(os.path.join(include, 'Python.h'))
    # jextract warns for every skipped declaration; only failures matter here.
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('jextract failed:\n' + r.stdout + r.stderr)


def check(python, jextract, decls, symbols):
    include, hexversion, free_threaded, libpython, version = python_facts(python)
    tag = '%d.%d%s' % (hexversion >> 24, (hexversion >> 16) & 0xff, 't' if free_threaded else '')
    print('\n%s (%s), headers %s' % (tag, version, include), flush=True)
    work = os.path.join(OUT, tag.replace('.', ''))
    shutil.rmtree(work, ignore_errors=True)
    gen, classes = os.path.join(work, 'src'), os.path.join(work, 'classes')
    headers = []
    # The Limited API is not available on free-threaded builds before 3.15.
    if not free_threaded:
        run_jextract(jextract, include, symbols, 'check.limited', 'Limited', gen,
                     limited_hex=(hexversion >> 16) << 16)
        headers.append('check.limited.Limited')
    run_jextract(jextract, include, symbols, 'check.full', 'Full', gen)
    headers.append('check.full.Full')

    sources = []
    for dirpath, _, files in os.walk(gen):
        sources += [os.path.join(dirpath, f) for f in files if f.endswith('.java')]
    javac = os.path.join(JAVA_HOME, 'bin', 'javac')
    subprocess.run([javac, '--release', '25', '-nowarn', '-d', classes, *sources, CHECKER], check=True)

    tsv = os.path.join(work, 'declarations.tsv')
    with open(tsv, 'w') as f:
        for owner, field, syms in decls:
            f.write('%s\t%s\t%s\n' % (owner, field, ','.join(syms)))
    java = os.path.join(JAVA_HOME, 'bin', 'java')
    r = subprocess.run([java, '--enable-native-access=ALL-UNNAMED', '-Djpy.pythonLib=' + libpython,
                        '-cp', classes + os.pathsep + CLASSES, 'SignatureCheck', tsv, *headers])
    return r.returncode == 0


def main():
    jextract = os.environ.get('JEXTRACT') or shutil.which('jextract')
    if not jextract:
        sys.exit('jextract not found: put it on PATH or set JEXTRACT (https://jdk.java.net/jextract/)')
    if not os.path.isdir(CLASSES):
        sys.exit('run ffm/build.sh first')
    pythons = sys.argv[1:]
    if not pythons:
        venvs = os.path.join(ROOT, 'ffm', 'build', 'venvs')
        pythons = [os.path.join(venvs, v, 'bin', 'python') for v in sorted(os.listdir(venvs))
                   if os.path.isfile(os.path.join(venvs, v, 'bin', 'python'))]
    decls = declarations()
    symbols = sorted({s for _, _, syms in decls for s in syms})
    print('%d downcall handles, %d symbols (not checked: %s)' % (len(decls), len(symbols), ', '.join(sorted(UNCHECKED))))
    ok = True
    for python in pythons:
        ok &= check(python, jextract, decls, symbols)
    print('\njextract check: ' + ('OK' if ok else 'FAILED'))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
