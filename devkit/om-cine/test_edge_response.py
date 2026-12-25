import unittest
import numpy as np
from edge_response import edge


class EdgeTests(unittest.TestCase):
    def test_width_and_overshoot(self):
        step = np.clip((105-np.arange(200))/10,0,1)
        width, halo = edge(40+100*step,100)
        self.assertAlmostEqual(width,6)
        self.assertAlmostEqual(halo,0)
        step[96] = 1.15
        _, halo = edge(40+100*step,100)
        self.assertAlmostEqual(halo,15)

    def test_reject_flat_or_low_contrast(self):
        self.assertIsNone(edge(np.zeros(200),100))
        self.assertIsNone(edge(np.r_[np.ones(100)*20,np.zeros(100)],100))
