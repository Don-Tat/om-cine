import struct
import unittest
from modes import geometry, rates, BASE, GEOMETRY


class Modes(unittest.TestCase):
    def test_geometry_is_bound_to_accessor_and_stride(self):
        data = bytearray(GEOMETRY - BASE + 48*24)
        with self.assertRaises(ValueError):
            geometry(data)
        data[0x604ad64b-BASE:0x604ad661-BASE] = bytes.fromhex(
            '8115a530c4030014f91418f1e0fcd074366660de0000')
        struct.pack_into('<HH', data, GEOMETRY-BASE+27*24+16, 3840, 2160)
        rows = geometry(data)
        self.assertEqual(len(rows), 48)
        self.assertEqual(rows[27]['pairs'][-1], (3840,2160))
        self.assertEqual(rows[28]['pairs'][-1], (0,0))

    def test_rates_keep_slow_quick_separate(self):
        r = rates(struct.pack('<50I', *range(50)), BASE)
        self.assertEqual(r['rows'][3][-1],39)
        self.assertEqual(r['slow_quick'][0],40)
