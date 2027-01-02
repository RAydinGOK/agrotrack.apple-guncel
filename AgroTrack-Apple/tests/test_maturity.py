import unittest
from maturity import calculate_streif_index, firmness_to_kg_cm2


class MaturityTests(unittest.TestCase):
    def test_streif_formula(self):
        self.assertAlmostEqual(calculate_streif_index(8.0, 12.0, 6.0), 8 / 72)

    def test_newton_conversion(self):
        self.assertAlmostEqual(firmness_to_kg_cm2(78.4532, "N", 1.0), 8.0, places=4)

    def test_invalid_zero_values_rejected(self):
        with self.assertRaises(ValueError):
            calculate_streif_index(8, 0, 6)

    def test_invalid_unit_rejected(self):
        with self.assertRaises(ValueError):
            firmness_to_kg_cm2(8, "lb")


if __name__ == "__main__":
    unittest.main()
