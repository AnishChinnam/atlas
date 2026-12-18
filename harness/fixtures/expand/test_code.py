import unittest
from target import expand


class ExpandTests(unittest.TestCase):
    def test_range_and_single(self):
        self.assertEqual(expand("1-3,5"), [1, 2, 3, 5])

    def test_single_value(self):
        self.assertEqual(expand("7"), [7])

    def test_one_element_range(self):
        self.assertEqual(expand("2-2"), [2])


if __name__ == "__main__":
    unittest.main()
