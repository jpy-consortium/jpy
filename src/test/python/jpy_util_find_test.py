import ctypes
import os
import platform
import sys
import unittest

import jpyutil


def _loaded_python_dll() -> str:
    """Returns the path of the Python DLL that this process runs on."""
    from ctypes import wintypes

    get_name = ctypes.WinDLL('kernel32', use_last_error=True).GetModuleFileNameW
    get_name.argtypes = [wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
    get_name.restype = wintypes.DWORD
    path = ctypes.create_unicode_buffer(32768)
    if not get_name(sys.dllhandle, path, len(path)):
        raise ctypes.WinError(ctypes.get_last_error())
    return path.value


@unittest.skipUnless(platform.system() == 'Windows', 'Windows only')
class TestFindPythonDllOnWindows(unittest.TestCase):
    def test_finds_the_loaded_python_dll(self) -> None:
        found = jpyutil._find_python_dll_file(fail=True)
        loaded = _loaded_python_dll()
        self.assertTrue(os.path.samefile(found, loaded), (found, loaded))


if __name__ == '__main__':
    print('\nRunning ' + __file__)
    unittest.main()
