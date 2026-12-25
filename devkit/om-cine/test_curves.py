from pathlib import Path
import unittest

from verify_curves import expected


class CurveBankTests(unittest.TestCase):
    def setUp(self):
        release = Path(__file__).resolve().parents[2] / 'releases/v0.41-beta9'
        self.bank = bytearray((release/'LOOKS.BIN').read_bytes())
        self.curves = bytearray((release/'CURVES.BIN').read_bytes())

    def test_film_order_and_signs(self):
        rgb, mix = expected(self.bank, self.curves, 1)
        self.assertEqual(rgb['r'], [0,0,0,-1,0])
        self.assertEqual(mix, [0,0,-1,-1,-1,0])
        self.assertEqual(expected(self.bank, self.curves, 6)[0]['b'], [0,-2,-4,-3,0])

    def test_reject_wrong_film_binding(self):
        self.bank[32] ^= 1
        with self.assertRaisesRegex(ValueError,'different film'):
            expected(self.bank, self.curves, 1)

    def test_reject_bad_curve_checksum(self):
        self.curves[36] ^= 1
        with self.assertRaisesRegex(ValueError,'curve bank'):
            expected(self.bank, self.curves, 1)
