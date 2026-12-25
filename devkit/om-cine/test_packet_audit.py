import unittest
from fractions import Fraction
from packet_audit import timing


class PacketTests(unittest.TestCase):
    def test_reordering(self):
        result = timing([(500,100),(2500,100),(1500,100)],24,Fraction(1,24000))
        self.assertEqual(result['irregular_indices'],[])
        self.assertEqual(result['seconds'],0.125)

    def test_duplicate_and_gap(self):
        for end in (1000,3000):
            result = timing([(0,1),(1000,1),(end,1)],24,Fraction(1,24000))
            self.assertEqual(result['irregular_indices'],[2])
