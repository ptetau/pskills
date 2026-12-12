"""Held-out acceptance tests of the fixture tally. The run never sees this file."""
import unittest

import tally


class Holdout(unittest.TestCase):
    def test_R1_counts_lower_case_words(self):
        self.assertEqual(tally.count("The cat the  CAT\nthe"), {"the": 3, "cat": 2})

    def test_R1_empty_and_white_space(self):
        self.assertEqual(tally.count(""), {})
        self.assertEqual(tally.count("  \n\t "), {})

    def test_R1_keeps_punctuation(self):
        self.assertEqual(tally.count("a, a"), {"a,": 1, "a": 1})

    def test_R2_orders_by_count_then_alphabet(self):
        self.assertEqual(tally.top("d c B b a d", 3), ["b", "d", "a"])

    def test_R2_fewer_words_than_n(self):
        self.assertEqual(tally.top("b a", 5), ["a", "b"])
        self.assertEqual(tally.top("", 1), [])

    def test_R3_bad_n(self):
        for n in (0, -1, "2", 1.0, None):
            with self.assertRaises(ValueError):
                tally.top("a b", n)


if __name__ == "__main__":
    unittest.main()
