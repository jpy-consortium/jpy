import os
import platform
import sys
import tempfile
import unittest

import jpyutil

# In the Windows code pages of Western Europe and the US, so the JVM can represent it on the CI machines.
NON_ASCII = 'J\u00f6rg'
# U+2603 SNOWMAN is in no ANSI code page except UTF-8.
NOT_IN_CODE_PAGE = '\u2603'


def _can_encode_for_jvm(text: str) -> bool:
    """ Whether jpy.create_jvm() can pass 'text' to the JVM. Only Windows, with its ANSI code page, has a limit. """
    if platform.system() != 'Windows':
        return True
    try:
        text.encode('mbcs')
        return True
    except UnicodeEncodeError:
        return False


@unittest.skipUnless(_can_encode_for_jvm(NON_ASCII), 'the ANSI code page lacks the test characters')
class TestJvmOptions(unittest.TestCase):
    """Starts the JVM with non-ASCII options, from a folder with a non-ASCII name."""

    @classmethod
    def setUpClass(cls) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp_dir.cleanup)
        cls.work_dir = os.path.join(os.path.realpath(temp_dir.name), NON_ASCII)
        os.mkdir(cls.work_dir)
        with open(os.path.join(cls.work_dir, 'marker.txt'), 'w', encoding='utf-8') as f:
            f.write('found')

        # Windows cannot delete the current folder, so leave it before temp_dir is cleaned up.
        cls.addClassCleanup(os.chdir, os.getcwd())
        os.chdir(cls.work_dir)

        jpyutil.preload_jvm_dll()
        import jpy
        cls.jpy = jpy

        # Must run before the JVM starts, because create_jvm() does nothing afterwards.
        cls.encode_error = None
        if not _can_encode_for_jvm(NOT_IN_CODE_PAGE):
            try:
                jpy.create_jvm(['-Djpy.test.name=' + NOT_IN_CODE_PAGE])
            except UnicodeEncodeError as e:
                cls.encode_error = e

        jpyutil.init_jvm(jvm_maxmem='512M',
                         jvm_classpath=[cls.work_dir],
                         jvm_properties={'jpy.test.name': NON_ASCII})

    def test_system_property(self) -> None:
        system = self.jpy.get_type('java.lang.System')
        self.assertEqual(system.getProperty('jpy.test.name'), NON_ASCII)

    def test_classpath_entry(self) -> None:
        class_loader = self.jpy.get_type('java.lang.ClassLoader')
        self.assertIsNotNone(class_loader.getSystemResource('marker.txt'))

    def test_working_directory(self) -> None:
        system = self.jpy.get_type('java.lang.System')
        self.assertEqual(system.getProperty('user.dir'), self.work_dir)

    @unittest.skipIf(_can_encode_for_jvm(NOT_IN_CODE_PAGE), 'every character can be passed to the JVM')
    def test_character_outside_code_page(self) -> None:
        self.assertIsNotNone(self.encode_error)

    def test_create_jvm_again_keeps_options_reference(self) -> None:
        options = ['-Xmx512M']
        ref_count = sys.getrefcount(options)
        # Extra references, so that a wrong release in create_jvm() fails the assert instead of freeing the list.
        extra_refs = [options] * 10
        self.jpy.create_jvm(options)
        self.assertEqual(sys.getrefcount(options), ref_count + len(extra_refs))


if __name__ == '__main__':
    print('\nRunning ' + __file__)
    unittest.main()
