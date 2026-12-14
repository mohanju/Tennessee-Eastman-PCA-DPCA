"""Data-free tests for model geometry, chronology, scoring and regression checks."""
import unittest

import numpy as np

from te.core import Monitor, lag_matrix
from te.experiments import confirmed, first_true, performance
from te.verify import check_inputs, compare, reference


class MonitorTests(unittest.TestCase):
    def setUp(self):
        # A known low-rank fixture makes the covariance eigenvalues interpretable.
        t = np.arange(60, dtype=float)
        self.x = np.column_stack((t, 3*t+np.sin(t), np.cos(t), np.ones_like(t)))

    def test_lag_order(self):
        z = np.arange(8).reshape(4, 2)
        np.testing.assert_array_equal(lag_matrix(z, 2), [[4, 5, 2, 3, 0, 1], [6, 7, 4, 5, 2, 3]])

    def test_invalid_lag(self):
        for lag in (-1, 60):
            with self.assertRaises(ValueError):
                lag_matrix(self.x, lag)

    def test_fit_and_score(self):
        model = Monitor.fit(self.x, 2)
        self.assertGreaterEqual(model.variance, .95)
        self.assertFalse(model.keep[-1])
        np.testing.assert_allclose(model.mean, self.x[:, :3].mean(axis=0))
        np.testing.assert_allclose(model.scale, self.x[:, :3].std(axis=0, ddof=1))
        t2, q, energy = model.score(self.x)
        self.assertEqual(len(q), 58)
        self.assertTrue(np.all(energy[:, -1] == 0))
        np.testing.assert_allclose(energy.sum(axis=1), q)
        # Orthogonal projection splits standardized energy into two terms.
        z = lag_matrix((self.x[:, :3]-model.mean)/model.scale, 2) - model.center
        scores = z @ model.loadings.T
        np.testing.assert_allclose((z*z).sum(1), q + (scores*scores).sum(1))
        self.assertAlmostEqual(t2.sum(), (len(q)-1)*len(model.loadings))

    def test_causal_and_aligned(self):
        for lag in range(6):
            model = Monitor.fit(self.x, lag)
            original = model.score(self.x, 5)[1]
            future = self.x.copy()
            future[35:] += 100
            np.testing.assert_allclose(original[:30], model.score(future, 5)[1][:30])
            self.assertEqual(len(original), 55)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            Monitor.fit(np.ones((10, 3)), 1)
        with self.assertRaises(ValueError):
            Monitor.fit(self.x, 2).score(self.x, 1)

    def test_independent_test_stream(self):
        model = Monitor.fit(self.x, 2)
        a = model.score(self.x[:20])[1]
        model.score(self.x[20:]*100)
        np.testing.assert_array_equal(a, model.score(self.x[:20])[1])


class AlarmTests(unittest.TestCase):
    def test_causal_runs(self):
        flags = np.array([1, 1, 0, 1, 1, 1, 1, 0], bool)
        np.testing.assert_array_equal(confirmed(flags, 1), flags)
        np.testing.assert_array_equal(confirmed(flags, 3), [0, 0, 0, 0, 0, 1, 1, 0])
        for k in (0, 9):
            with self.assertRaises(ValueError):
                confirmed(flags, k)

    def test_crossing_onset(self):
        r = performance(np.ones(6, bool), np.arange(159, 165), 3)
        self.assertEqual((r["live_delay_min"], r["run_start_min"], r["delay_min"]), (0, 0, 6))
        self.assertEqual((r["fault_alarms"], r["pre_alarms"]), (4, 0))

    def test_missed_fault(self):
        r = performance(np.array([True, False, False, False]), np.arange(160, 164), 1)
        self.assertIsNone(r["first_alarm_sample"])
        self.assertIsNone(r["delay_min"])
        self.assertEqual(r["pre_far_pct"], 100)
        self.assertEqual(r["fdr_pct"], 0)

    def test_immediate_and_last(self):
        self.assertEqual(first_true(np.array([True])), 0)
        self.assertIsNone(first_true(np.array([False])))
        r = performance(np.array([0, 0, 1, 1, 1], bool), np.arange(160, 165), 3)
        self.assertEqual((r["run_start_min"], r["delay_min"], r["first_alarm_sample"]), (3, 9, 164))

    def test_hash_rejection(self):
        audit = {k: {"sha256": v} for k, v in reference()["files"].items()}
        check_inputs(audit)
        audit["d00.dat"]["sha256"] = "different"
        with self.assertRaises(ValueError):
            check_inputs(audit)

    def test_reference_tolerance(self):
        compare(0.95+1e-12, 0.95, "limit")
        with self.assertRaises(ValueError):
            compare(0.96, 0.95, "limit")


if __name__ == "__main__":
    unittest.main()
