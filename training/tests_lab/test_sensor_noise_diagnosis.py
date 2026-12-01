import math
import unittest

from kessel_lab.sensor_noise_diagnosis import oracle_tail


class NoiseFloorTests(unittest.TestCase):
    def test_interior_boundary_symmetry_and_noiseless_floor(self):
        self.assertEqual(oracle_tail(1200,0),0)
        self.assertAlmostEqual(oracle_tail(1200,20),math.erfc(2.5/math.sqrt(2)),places=14)
        self.assertAlmostEqual(oracle_tail(0,20),.5*math.erfc(5/math.sqrt(2)),places=14)
        self.assertAlmostEqual(oracle_tail(0,20),oracle_tail(3500,20),places=14)
        self.assertLess(oracle_tail(25,20),oracle_tail(1200,20))


if __name__=='__main__': unittest.main()
