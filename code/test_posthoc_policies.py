"""Tests for code/posthoc_alarm_policies.py (post-hoc analysis of preserved R2 tables).

The numbers asserted here are check values for the preserved tables; they are
not targets for a future simulator run.
"""
from __future__ import annotations

import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import posthoc_alarm_policies as pap  # noqa: E402
from _common import load_csv, resolve_repo_root, write_csv  # noqa: E402

ROOT = resolve_repo_root()
P1, P2, P3 = pap.POLICIES


def _digest(d: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.iterdir()) if p.is_file()}


class TestPosthocPolicies(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.before = _digest(ROOT / "results")
        cls.res = pap.analyse(ROOT)
        cls.by = {r["block"]: r for r in cls.res["blocks"]}

    def test_thresholds_read_from_summary(self) -> None:
        th = self.res["units"]["thresholds"]
        self.assertAlmostEqual(th["Flow_only"], 2.328680621249243, places=15)
        self.assertAlmostEqual(th["Command_only"], 4.3883254020275455, places=15)
        self.assertAlmostEqual(th["B1_combined"], 4.3883254020275455, places=15)

    def test_check_values_e5_e6(self) -> None:
        self.assertEqual([self.by["E5"][f"{p}_first_alarm_s"] for p in (P1, P2, P3)], [11762.0, 11762.0, 11380.0])
        self.assertEqual([self.by["E6"][f"{p}_first_alarm_s"] for p in (P1, P2, P3)], [11848.0, 11856.0, 11158.0])
        self.assertEqual(self.by["E5"]["P3_minus_P1_s"], -382.0)
        self.assertEqual(self.by["E6"]["P3_minus_P1_s"], -690.0)

    def test_other_blocks_identical_across_policies(self) -> None:
        for b in ("E1", "E2", "E3", "E4", "E7", "E8"):
            vals = {self.by[b][f"{p}_first_alarm_s"] for p in (P1, P2, P3)}
            self.assertEqual(len(vals), 1, b)

    def test_median_delay_unchanged(self) -> None:
        med = {r["detector_or_policy"]: r["delay_median_min"] for r in self.res["summary"]}
        for p in (P1, P2, P3):
            self.assertAlmostEqual(med[p], 75.93333333333334, places=9)
        self.assertAlmostEqual(med["C"], med[P1], places=12)

    def test_command_threshold_in_command_units(self) -> None:
        self.assertAlmostEqual(self.res["units"]["command_residual_threshold_in_command_units"], 0.25128, places=5)

    def test_leak_progress_bounds_and_missing_raw_values(self) -> None:
        for r in self.res["blocks"]:
            for p in (P1, P2, P3):
                s = r[f"{p}_s_at_alarm"]
                self.assertTrue(0.0 <= s <= 1.0)
            self.assertTrue(str(r["actual_leak_flow_at_alarm_kg_s"]).startswith("missing"))
        self.assertEqual(pap.leak_progress(100.0, 200.0, 1000.0), 0.0)
        self.assertEqual(pap.leak_progress(5000.0, 200.0, 1000.0), 1.0)
        self.assertIsNone(pap.leak_progress(None, 200.0, 1000.0))

    def test_normal_exposure_split(self) -> None:
        dev = [r for r in self.res["normals"] if r["split"] == "development" and r["detector"] == "C"][0]
        ev = [r for r in self.res["normals"] if r["split"] == "evaluation" and r["detector"] == "C"][0]
        self.assertEqual(dev["monitoring_timestamps"], 40804)
        self.assertEqual(ev["monitoring_timestamps"], 81608)
        self.assertIn("not independent", dev["note"])

    def test_base_command_groups(self) -> None:
        labels = {r["group"] for r in self.res["groups"]}
        self.assertEqual(labels, {"base_valve_command=0.55", "base_valve_command=0.5"})
        self.assertTrue(all(r["n_blocks"] == 4 for r in self.res["groups"]))

    def test_inconsistent_component_table_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            shutil.copytree(ROOT / "results", tmp / "results")
            shutil.copytree(ROOT / "data", tmp / "data")
            rows = load_csv(tmp / "results" / "component_crossing_timing.csv")
            rows[4]["onset"] = "4831"
            write_csv(tmp / "results" / "component_crossing_timing.csv", rows)
            with self.assertRaises(ValueError):
                pap.analyse(tmp)

    def test_preserved_results_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sys_argv = sys.argv
            try:
                sys.argv = ["posthoc_alarm_policies.py", "--out", str(Path(td) / "o")]
                self.assertEqual(pap.main(), 0)
            finally:
                sys.argv = sys_argv
        self.assertEqual(_digest(ROOT / "results"), self.before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
