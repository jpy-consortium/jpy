"""
Builds a jpy wheel for one CPython that carries both backends:

    jpy.py, jdl.py            stand-ins that load the chosen backend's module (_jpy_select.load)
    jpyutil.py                jpy's jpyutil with a backend= switch
    _jpy_select.py            picks the backend: backend= argument, then JPY_BACKEND, then auto
    _jpy_backends/jni/        the C extension modules jpy and jdl, and the JNI jar
    _jpy_backends/ffm/        the FFM jpy.py, a placeholder jdl.py, and the FFM jar

Usage: python dual/package.py <JNI build dir> [version]
       e.g. python dual/package.py build/lib.macosx-11.0-arm64-cpython-312
Needs: the JNI jar in target/ (mvn package), the FFM classes in ffm/build/classes (ffm/build.sh),
JAVA_HOME for the jar tool. Output in ffm/build/dist.
"""
import base64
import glob
import hashlib
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUAL = os.path.join(ROOT, 'dual')
DIST = os.path.join(ROOT, 'ffm', 'build', 'dist')

JDL_PY = '''"""Placeholder for the JNI jpy's 'jdl' module. The FFM jpy's org.jpy.DL uses FFM, so nothing loads this."""
'''


def read(path: str) -> bytes:
    with open(path, 'rb') as f:
        return f.read()


def ffm_jar(version: str) -> str:
    tool = os.path.join(os.environ['JAVA_HOME'], 'bin', 'jar' + ('.exe' if os.name == 'nt' else ''))
    path = os.path.join(DIST, 'jpy-ffm-%s.jar' % version)
    if os.path.exists(path):
        os.remove(path)
    subprocess.run([tool, '--create', '--file', path, '-C', os.path.join(ROOT, 'ffm', 'build', 'classes'), '.'],
                   check=True)
    return path


def c_jar() -> str:
    jars = [j for j in glob.glob(os.path.join(ROOT, 'target', 'jpy-*.jar'))
            if not j.endswith(('-sources.jar', '-javadoc.jar'))]
    if len(jars) != 1:
        sys.exit('expected one JNI jpy jar in target/, found %r' % jars)
    return jars[0]


def wheel_tag(c_build_dir: str) -> str:
    """cp312-cp312-macosx_11_0_arm64 from build/lib.macosx-11.0-arm64-cpython-312 and its modules."""
    so = [f for f in os.listdir(c_build_dir) if f.startswith('jpy.')][0]
    abi = re.match(r'jpy\.cpython-(\d+t?)-', so) or re.match(r'jpy\.cp(\d+t?)-', so)
    if not abi:
        sys.exit('cannot tell the CPython version of ' + so)
    m = re.match(r'lib\.(.+)-cpython-\d+t?$', os.path.basename(os.path.normpath(c_build_dir)))
    platform = m.group(1).replace('-', '_').replace('.', '_')
    py = 'cp' + abi.group(1).rstrip('t')
    return '%s-cp%s-%s' % (py, abi.group(1), platform)


def record_line(name: str, data: bytes) -> str:
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode()
    return '%s,sha256=%s,%d' % (name, digest, len(data))


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    c_build_dir = sys.argv[1]
    version = sys.argv[2] if len(sys.argv) > 2 else '3.0.0.dev0'
    os.makedirs(DIST, exist_ok=True)

    files = {name: read(os.path.join(DUAL, name)) for name in ('jpy.py', 'jdl.py', 'jpyutil.py', '_jpy_select.py')}
    for name in os.listdir(c_build_dir):
        if name.startswith(('jpy.', 'jdl.')):
            files['_jpy_backends/jni/' + name] = read(os.path.join(c_build_dir, name))
    cj = c_jar()
    files['_jpy_backends/jni/' + os.path.basename(cj)] = read(cj)
    files['_jpy_backends/ffm/jpy.py'] = read(os.path.join(ROOT, 'ffm', 'python', 'jpy.py'))
    files['_jpy_backends/ffm/jdl.py'] = JDL_PY.encode()
    files['_jpy_backends/ffm/jpy-ffm.jar'] = read(ffm_jar(version))

    tag = wheel_tag(c_build_dir)
    info = 'jpy-%s.dist-info' % version
    files[info + '/METADATA'] = ('Metadata-Version: 2.1\nName: jpy\nVersion: %s\n'
                                 'Summary: Bi-directional Python-Java bridge, JNI and FFM backends\n'
                                 'Requires-Python: >=3.9\n' % version).encode()
    files[info + '/WHEEL'] = ('Wheel-Version: 1.0\nGenerator: dual/package.py\nRoot-Is-Purelib: false\n'
                              'Tag: %s\n' % tag).encode()
    files[info + '/top_level.txt'] = b'_jpy_backends\n_jpy_select\njdl\njpy\njpyutil\n'
    record = [record_line(n, d) for n, d in files.items()] + [info + '/RECORD,,']
    files[info + '/RECORD'] = ('\n'.join(record) + '\n').encode()

    path = os.path.join(DIST, 'jpy-%s-%s.whl' % (version, tag))
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    print('built', os.path.relpath(path, ROOT))


if __name__ == '__main__':
    main()
