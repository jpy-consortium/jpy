"""
Assigning to an item of a primitive Java array. A value that is not a number raises TypeError and
the item keeps its old value. The JNI jpy also raises, but stores -1 first.
"""
import unittest

import jpyutil

jpyutil.init_jvm(jvm_maxmem='512M', jvm_classpath=['target/test-classes'])
import jpy

INTEGRAL = ['byte', 'char', 'short', 'int', 'long']
FLOATING = ['float', 'double']


class ArrayAssignTest(unittest.TestCase):

    def test_numbers_are_stored(self) -> None:
        for kind in INTEGRAL:
            with self.subTest(kind=kind):
                a = jpy.array(kind, 2)
                a[0] = 7
                a[1] = None
                self.assertEqual((a[0], a[1]), (7, 0))
        for kind in FLOATING:
            with self.subTest(kind=kind):
                a = jpy.array(kind, 2)
                a[0] = 2.5
                a[1] = 3
                self.assertEqual((a[0], a[1]), (2.5, 3.0))

    def test_non_number_raises_and_keeps_old_value(self) -> None:
        for kind in INTEGRAL + FLOATING:
            for bad in ('abc', object(), [1]):
                with self.subTest(kind=kind, bad=bad):
                    a = jpy.array(kind, 1)
                    a[0] = 5
                    with self.assertRaises(TypeError):
                        a[0] = bad
                    self.assertEqual(a[0], 5)

    def test_long_overflow_raises(self) -> None:
        a = jpy.array('long', 1)
        a[0] = 5
        with self.assertRaises(OverflowError):
            a[0] = 2 ** 70
        self.assertEqual(a[0], 5)

    def test_boolean_uses_truthiness(self) -> None:
        a = jpy.array('boolean', 2)
        a[0] = 'abc'
        a[1] = ''
        self.assertEqual((a[0], a[1]), (True, False))


if __name__ == '__main__':
    unittest.main()
