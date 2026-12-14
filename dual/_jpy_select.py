"""
Picks which jpy backend a two-backend jpy wheel uses: 'jni' (the C extension modules) or 'ffm' (the
pure-Python FFM jpy, JDK 25+). The real modules live in _jpy_backends/<backend>/ next to this file.
The jpy and jdl modules at the top level only call load(), and jpyutil.init_jvm() calls activate().

Order: the backend= argument, then JPY_BACKEND, then the auto rule (choose()).
"""
import os
import re
import sys
from types import ModuleType
from typing import List, Optional

BACKENDS = ('jni', 'ffm')
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.join(_HERE, '_jpy_backends')

# The backend in use, or None until the first activate().
active: Optional[str] = None


def installed(backend: str) -> bool:
    """True when this install carries the backend, and it can run on this Python."""
    if backend == 'ffm' and sys.version_info < (3, 12):
        return False
    return os.path.isdir(os.path.join(_ROOT, backend))


def _release_major(java_home: str) -> Optional[int]:
    """The feature release of the JDK at java_home from its 'release' file, or None."""
    try:
        with open(os.path.join(java_home, 'release')) as f:
            for line in f:
                if line.startswith('JAVA_VERSION='):
                    version = line.split('=', 1)[1].strip().strip('"')
                    # Java 8 and older report 1.8.0_x. Early-access builds report 26-ea.
                    numbers = re.findall(r'\d+', version)
                    return int(numbers[1]) if numbers[0] == '1' else int(numbers[0])
    except (OSError, ValueError, IndexError):
        pass
    return None


def _dll_homes(jvm_dll: str) -> List[str]:
    """The folders above a JVM shared library, nearest first. One of them is the JDK's home."""
    homes = []
    d = os.path.dirname(os.path.abspath(jvm_dll))
    for _ in range(4):
        homes.append(d)
        d = os.path.dirname(d)
    return homes


def jdk_major(java_home: Optional[str] = None, jvm_dll: Optional[str] = None) -> Optional[int]:
    """
    The JDK feature release that jpy would start, or None if it cannot be told. Looks in the order
    jpyutil.preload_jvm_dll() picks the JVM: the folders above jvm_dll, then java_home, then the
    folders above JPY_JVM_DLL, then JPY_JAVA_HOME, JPY_JDK_HOME, JPY_JRE_HOME, JAVA_HOME, JDK_HOME,
    JRE_HOME and JAVA_JRE.
    """
    homes = []
    if jvm_dll:
        homes += _dll_homes(jvm_dll)
    if java_home:
        homes.append(java_home)
    if os.environ.get('JPY_JVM_DLL'):
        homes += _dll_homes(os.environ['JPY_JVM_DLL'])
    for var in ('JPY_JAVA_HOME', 'JPY_JDK_HOME', 'JPY_JRE_HOME', 'JAVA_HOME', 'JDK_HOME', 'JRE_HOME',
                'JAVA_JRE'):
        if os.environ.get(var):
            homes.append(os.environ[var])
    for home in homes:
        major = _release_major(home)
        if major is not None:
            return major
    return None


def choose(backend: Optional[str] = None, java_home: Optional[str] = None,
           jvm_dll: Optional[str] = None) -> str:
    """
    The backend to use. backend defaults to None, meaning JPY_BACKEND, else the auto rule: 'ffm'
    when it is installed and either the JDK is 25 or newer or the 'jni' backend is not installed;
    'jni' otherwise.
    """
    if backend in (None, '', 'auto'):
        backend = os.environ.get('JPY_BACKEND') or 'auto'
    if backend not in BACKENDS + ('auto',):
        raise ValueError("jpy: unknown backend %r; use 'jni', 'ffm' or 'auto'" % backend)
    if backend != 'auto':
        if not installed(backend):
            raise ImportError("jpy: the '%s' backend is not installed for Python %d.%d"
                              % (backend, sys.version_info[0], sys.version_info[1]))
        if backend == 'ffm':
            # Without this check the JVM rejects the FFM classes, and jpy reports them as missing.
            major = jdk_major(java_home, jvm_dll)
            if major is not None and major < 25:
                raise ImportError("jpy: the 'ffm' backend needs JDK 25 or newer; this JDK is %d" % major)
        return backend
    if installed('ffm'):
        if not installed('jni'):
            return 'ffm'
        major = jdk_major(java_home, jvm_dll)
        if major is not None and major >= 25:
            return 'ffm'
    if installed('jni'):
        return 'jni'
    raise ImportError('jpy: no backend is installed for Python %d.%d' % sys.version_info[:2])


def activate(backend: Optional[str] = None, java_home: Optional[str] = None,
             jvm_dll: Optional[str] = None) -> str:
    """
    Makes the chosen backend's modules the ones 'import jpy' and 'import jdl' load, and returns
    its name. Once a backend is active, asking for the other one raises: a process can hold only
    one jpy.
    """
    global active
    wanted = choose(backend, java_home, jvm_dll)
    if active is not None:
        if wanted != active:
            raise RuntimeError("jpy: the '%s' backend is already in use in this process; "
                               "the '%s' backend cannot be loaded as well" % (active, wanted))
        return active
    path = os.path.join(_ROOT, wanted)
    if path not in sys.path:
        sys.path.insert(0, path)
    active = wanted
    return active


def load(name: str) -> ModuleType:
    """
    Called by the top-level jpy or jdl module: imports the active backend's real module of the same
    name and puts it in sys.modules in place of the caller, so later imports get the real module.
    """
    if active is None:
        activate(None)
    selector = sys.modules.pop(name)
    try:
        # The backend folder is first on sys.path, so this finds the real module, not the selector.
        module = __import__(name)
    except BaseException:
        sys.modules[name] = selector
        raise
    sys.modules[name] = module
    return module
