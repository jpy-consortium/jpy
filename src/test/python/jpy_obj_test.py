import unittest

import jpyutil


jpyutil.init_jvm(jvm_maxmem='32M', jvm_classpath=['target/test-classes'])
import jpy


class TestJavaArrays(unittest.TestCase):
    def setUp(self):
        self.Fixture = jpy.get_type('org.jpy.fixtures.ConstructionTestFixture')
        self.assertIsNotNone(self.Fixture)

    def test_large_obj_by_constructor_alloc(self):
        # 100 * 1MB
        for _ in range(100):
            fixture = self.Fixture(1000000) # 1MB

    def test_large_obj_by_static_alloc(self):
        # 100 * 1MB
        for _ in range(100):
            fixture = self.Fixture.viaStatic(1000000) # 1MB

    def test_hash_matches_java_hash_code(self):
        Thing = jpy.get_type('org.jpy.fixtures.Thing')
        for value in (5, -5, 2 ** 31 - 1, -2 ** 31):
            with self.subTest(value=value):
                self.assertEqual(hash(Thing(value)), value)

    def test_hash_of_minus_one_becomes_minus_two(self):
        Thing = jpy.get_type('org.jpy.fixtures.Thing')
        self.assertEqual(hash(Thing(-1)), -2)
        self.assertEqual(len({Thing(-1), Thing(-1), Thing(-2)}), 2)

    def test_out_of_range_int_argument_is_truncated(self):
        thing = jpy.get_type('org.jpy.fixtures.Thing')(2 ** 40 + 7)
        self.assertEqual(thing.getValue(), 7)
        thing.setValue(2 ** 40 + 8)
        self.assertEqual(thing.getValue(), 8)

if __name__ == '__main__':
    print('\nRunning ' + __file__)
    unittest.main()
