"""
Python-first check of a two-backend jpy install: starts the JVM through jpyutil and prints which
backend and module run, a call into Java, and the Java version.

Usage: python pyfirst.py [jni|ffm|auto|-] [import-first]
       '-' passes no backend= argument; 'import-first' imports jpy before jpyutil.init_jvm.
"""
import os
import sys

backend = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != '-' else None
if 'import-first' in sys.argv[2:]:
    import jpy  # noqa: F401  (picks a backend now)

import jpyutil  # noqa: E402  (after the optional early "import jpy" above)

try:
    jpyutil.init_jvm(jvm_maxmem='256M', backend=backend)
except Exception as e:
    print('ERROR %s: %s' % (type(e).__name__, str(e).splitlines()[0]))
    sys.exit(0)

import _jpy_select  # noqa: E402
import jpy  # noqa: E402

site = os.path.dirname(_jpy_select.__file__)
length = jpy.get_type('java.lang.String')('hello').length()
java = jpy.get_type('java.lang.System').getProperty('java.version')
print('backend %-3s  jpy -> %-40s  %d  java %s' % (_jpy_select.active, os.path.relpath(jpy.__file__, site), length, java))
