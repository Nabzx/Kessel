import math
import unittest

from kessel_lab.sensor_noise_diagnosis import oracle_tail, canonical, headers


class NoiseFloorTests(unittest.TestCase):
    def test_raw_clock_is_normalised_through_the_existing_adapter(self):
        h = next(iter(headers().values())); proprio = [0.]*15; proprio[11] = .1; proprio[12] = 1.; proprio[13] = .7
        obs = dict(proprio=proprio,local_height_m=[[1.]*5 for _ in range(5)],range_valid=[[1.]*5 for _ in range(5)])
        aligned = canonical(obs,h)
        self.assertEqual(aligned[11],.7-(.7-.1)); self.assertEqual(aligned[8],proprio[8]); self.assertEqual(aligned[13],.7)

    def test_interior_boundary_symmetry_and_noiseless_floor(self):
        self.assertEqual(oracle_tail(1200,0),0)
        self.assertAlmostEqual(oracle_tail(1200,20),math.erfc(2.5/math.sqrt(2)),places=14)
        self.assertAlmostEqual(oracle_tail(0,20),.5*math.erfc(5/math.sqrt(2)),places=14)
        self.assertAlmostEqual(oracle_tail(0,20),oracle_tail(3500,20),places=14)
        self.assertLess(oracle_tail(25,20),oracle_tail(1200,20))


if __name__=='__main__': unittest.main()
