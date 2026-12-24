import collections
import os
import tempfile
import unittest
from unittest import mock

import jpyutil

VersionInfo = collections.namedtuple('VersionInfo', 'major minor micro')


class TestFindPythonDllOnWindows(unittest.TestCase):
    """How jpyutil finds the Python DLL on Windows. Windows is simulated, so the tests run on every platform."""

    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.dir = temp_dir.name

    def _find_python_dll(self, gil_enabled: bool) -> str:
        for name in ('python315.dll', 'python315t.dll', 'python3.dll'):
            with open(os.path.join(self.dir, name), 'w'):
                pass
        with mock.patch.object(jpyutil.platform, 'system', return_value='Windows'), \
                mock.patch.object(jpyutil.sysconfig, 'get_config_var', return_value=None), \
                mock.patch.object(jpyutil.sys, 'prefix', self.dir), \
                mock.patch.object(jpyutil.sys, 'version_info', VersionInfo(3, 15, 0)), \
                mock.patch.object(jpyutil.sys, '_is_gil_enabled', return_value=gil_enabled, create=True):
            return os.path.basename(jpyutil._find_python_dll_file(fail=True))

    def test_free_threaded_python_dll(self) -> None:
        self.assertEqual(self._find_python_dll(gil_enabled=False), 'python315t.dll')

    def test_regular_python_dll(self) -> None:
        self.assertEqual(self._find_python_dll(gil_enabled=True), 'python315.dll')


if __name__ == '__main__':
    print('\nRunning ' + __file__)
    unittest.main()
