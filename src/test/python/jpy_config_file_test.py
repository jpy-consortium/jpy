import os
import tempfile
import unittest

import jpyutil

NON_ASCII_PATH = 'C:\\Users\\J\u00f6rg'


class TestConfigFiles(unittest.TestCase):
    """The config files are UTF-8, whatever the platform's default encoding is."""

    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.dir = temp_dir.name

    def _read_utf8(self, name: str) -> str:
        with open(os.path.join(self.dir, name), encoding='utf-8') as f:
            return f.read()

    def test_properties(self) -> None:
        path = os.path.join(self.dir, 'test.properties')
        stored = jpyutil.Properties()
        stored.set_property('jpy.jpyLib', NON_ASCII_PATH)
        stored.store(path)
        self.assertIn('J\u00f6rg', self._read_utf8('test.properties'))

        loaded = jpyutil.Properties()
        loaded.load(path)
        self.assertEqual(loaded.get_property('jpy.jpyLib'), NON_ASCII_PATH)

    def test_python_config(self) -> None:
        jpyutil.write_config_files(out_dir=self.dir, java_home_dir=NON_ASCII_PATH, jvm_dll_file='jvm',
                                   req_java_api_conf=False)
        self.assertIn('J\u00f6rg', self._read_utf8('jpyconfig.py'))

        config = jpyutil.Config()
        config.load(os.path.join(self.dir, 'jpyconfig.py'))
        self.assertEqual(config.java_home, NON_ASCII_PATH)

    def test_python_config_jvm_options(self) -> None:
        for option in ('-Dx=C:\\Users\\me', '-Dx=C:\\temp\\new', "-Dx=it's"):
            with self.subTest(option=option):
                jpyutil.write_config_files(out_dir=self.dir, jvm_dll_file='jvm', jvm_options=option,
                                           req_java_api_conf=False)
                config = jpyutil.Config()
                config.load(os.path.join(self.dir, 'jpyconfig.py'))
                self.assertEqual(config.jvm_options, [option])

    def test_python_config_rejects_jvm_options_list(self) -> None:
        # Without assertLogs, the traceback lands in the CI log and GitHub marks jpyutil.py as failed.
        with self.assertLogs('jpyutil', level='ERROR') as logs:
            retcode = jpyutil.write_config_files(out_dir=self.dir, jvm_dll_file='jvm', jvm_options=['-Xmx1g'],
                                                 req_java_api_conf=False)
        self.assertEqual(retcode, 1)
        self.assertIn('jvm_options must be a string', logs.output[0])


if __name__ == '__main__':
    print('\nRunning ' + __file__)
    unittest.main()
