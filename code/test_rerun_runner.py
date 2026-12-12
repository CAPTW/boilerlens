"""Tests that the inputs checked by the readiness entrypoint are the inputs the runner applies
(code/rerun_runner.py), and that in study runs the leak-progress thresholds are recorded only
while the existing ProcessSafetyMonitor protection stays in force."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rerun_runner  # noqa: E402
import rerun_study  # noqa: E402
from _common import resolve_repo_root  # noqa: E402

ROOT = resolve_repo_root()
PLAN = ROOT / "rerun" / "rerun_plan.json"
TABLE = {
    "drum_level": {"tau_s": 0.5, "noise_std": 0.003, "dropout_p": 0.0, "range_min": 0.0, "range_max": 1.5},
    "drum_pressure": {"tau_s": 0.2, "noise_std": 0.02, "dropout_p": 0.0, "range_min": 0.0, "range_max": 12.0},
    "steam_flow": {"tau_s": 0.3, "noise_std": 0.01, "dropout_p": 0.0, "range_min": 0.0, "range_max": 3.0},
    "feedwater_flow": {"tau_s": 0.4, "noise_std": 0.015, "dropout_p": 0.0, "range_min": 0.0, "range_max": 3.0},
}


def _cfg_get(cfg: dict, path: str):
    node = cfg
    for k in path.split("."):
        node = node[k]
    return node


class InputsReachTheRun(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.plan = rerun_study.load_plan(PLAN)
        self.overlays = rerun_study.overlays(self.plan, ROOT)
        self.ov = self.overlays["D1_normal"]
        self._write_tape("t,u\n0,0.50\n30,0.62\n60,0.55\n21600,0.55\n")

    def tearDown(self) -> None:
        self._td.cleanup()

    def _write_tape(self, text: str) -> None:
        p = self.root / "load.csv"
        p.write_text(text, encoding="utf-8")
        self.plan["settings"]["load_realization"] = {"status": "confirmed", "source": "synthetic", "value": {
            b: {"path": "load.csv", "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "time_column": "t",
                "value_column": "u", "interpolation": "previous"} for b in ("D1", "E1")}}

    def _cfg(self, **kw):
        return rerun_runner.build_engine_config(self.plan, self.ov, root_dir=self.root, **kw)

    def test_load_tape_is_applied_and_its_change_changes_the_config(self) -> None:
        cfg, prov = self._cfg()
        self.assertEqual(cfg["scenario"]["type"], "tape")
        self.assertEqual(cfg["scenario"]["tape"]["value"], [0.5, 0.62, 0.55, 0.55])
        self.assertTrue(any(p["config_path"] == "scenario.tape" and "sha256=" in p["source"] for p in prov))
        self._write_tape("t,u\n0,0.50\n30,0.70\n60,0.55\n21600,0.55\n")
        cfg2, _ = self._cfg()
        self.assertEqual(cfg2["scenario"]["tape"]["value"][1], 0.70)
        self.assertNotEqual(rerun_runner.sha256_obj(cfg), rerun_runner.sha256_obj(cfg2))

    def test_tape_with_wrong_hash_or_missing_file_is_refused(self) -> None:
        self.plan["settings"]["load_realization"]["value"]["D1"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            self._cfg()
        self.plan["settings"]["load_realization"]["value"]["D1"]["path"] = "nope.csv"
        with self.assertRaises(ValueError):
            self._cfg()

    def test_tape_must_cover_the_run_horizon(self) -> None:
        self._write_tape("t,u\n0,0.5\n100,0.6\n")
        with self.assertRaises(ValueError):
            self._cfg()
        cfg, _ = self._cfg(horizon_s=60.0)  # a short development run inside the tape
        self.assertEqual(cfg["scenario"]["type"], "tape")

    def test_stream_ids_and_sensor_table_are_applied(self) -> None:
        cfg0, prov0 = self._cfg()
        self.assertNotIn("sensor_seed", cfg0["sim"])
        self.assertTrue(any(p["config_path"] == "sim.sensor_seed" and p["status"] == "assumed" for p in prov0))
        self.assertTrue(any(p["config_path"] == "sensors.feedwater_flow" and p["status"] == "assumed" for p in prov0))
        self.plan["settings"]["exogenous_stream_ids"] = {"status": "confirmed", "source": "synthetic",
                                                         "value": {"D1": {"load": 11, "sensor": 22, "fault": 33}}}
        self.plan["settings"]["sensor_table"] = {"status": "confirmed", "source": "synthetic", "value": TABLE}
        cfg, prov = self._cfg()
        self.assertEqual(cfg["sim"]["sensor_seed"], 22)
        for ch, vals in TABLE.items():
            for k, v in vals.items():
                self.assertEqual(_cfg_get(cfg, f"sensors.{ch}.{k}"), v)
        for ch, vals in TABLE.items():
            for k in vals:
                self.assertTrue(any(p["config_path"] == f"sensors.{ch}.{k}" and p["status"] == "confirmed"
                                    and p["source"] == "plan:sensor_table" for p in prov), (ch, k))
        table = json.loads(json.dumps(TABLE))
        table["drum_level"]["noise_std"] = 0.01
        self.plan["settings"]["sensor_table"]["value"] = table
        self.plan["settings"]["exogenous_stream_ids"]["value"]["D1"]["sensor"] = 23
        cfg2, _ = self._cfg()
        self.assertEqual(cfg2["sensors"]["drum_level"]["noise_std"], 0.01)
        self.assertEqual(cfg2["sim"]["sensor_seed"], 23)

    def test_merged_sensor_config_is_checked_before_the_run(self) -> None:
        # fourth review, item 2: drum_pressure gives only range_min 30; base range_max is 20
        table = json.loads(json.dumps(TABLE))
        table["drum_pressure"] = {"range_min": 30.0}
        self.plan["settings"]["sensor_table"] = {"status": "confirmed", "source": "synthetic", "value": table}
        with self.assertRaises(ValueError) as cm:
            self._cfg()
        self.assertIn("drum_pressure: effective range_min 30.0", str(cm.exception))
        self.assertIn("range_max 20.0", str(cm.exception))

    def test_inherited_sensor_values_keep_their_own_source(self) -> None:
        table = json.loads(json.dumps(TABLE))
        table["drum_pressure"] = {"noise_std": 0.03}
        self.plan["settings"]["sensor_table"] = {"status": "confirmed", "source": "synthetic", "value": table}
        cfg, prov = self._cfg()
        by = {p["config_path"]: p for p in prov if p["config_path"].startswith("sensors.drum_pressure.")}
        self.assertEqual(cfg["sensors"]["drum_pressure"]["noise_std"], 0.03)
        self.assertEqual((by["sensors.drum_pressure.noise_std"]["status"], by["sensors.drum_pressure.noise_std"]["source"]),
                         ("confirmed", "plan:sensor_table"))
        for k, v in (("range_min", 0.0), ("range_max", 20.0), ("tau_s", 0.2), ("spike_p", 0.0002)):
            self.assertEqual(cfg["sensors"]["drum_pressure"][k], v)
            self.assertEqual(by[f"sensors.drum_pressure.{k}"]["status"], "base_config", k)
            self.assertIn("ab4_marine_aux.yaml", by[f"sensors.drum_pressure.{k}"]["source"])
        sp = self.plan["settings"]["sensor_sample_period_s"]
        self.assertEqual(by["sensors.drum_pressure.sample_period_s"]["status"], sp["status"])
        self.assertEqual(by["sensors.drum_pressure.sample_period_s"]["source"], "plan:sensor_sample_period_s (not in sensor_table)")
        self.assertFalse(any(p["status"] == "confirmed" and p["source"] != "plan:sensor_table"
                             for p in by.values()))

    def test_load_stream_seed_is_used_without_a_tape(self) -> None:
        self.plan["settings"]["load_realization"] = {"status": "missing", "source": "", "value": None}
        self.plan["settings"]["exogenous_stream_ids"] = {"status": "confirmed", "source": "synthetic",
                                                         "value": {"D1": {"load": 11, "sensor": 22, "fault": 33}}}
        cfg, _ = self._cfg()
        self.assertEqual(cfg["scenario"]["type"], "load_follow")
        self.assertEqual(cfg["scenario"]["seed"], 11)
        self.plan["settings"]["exogenous_stream_ids"]["value"]["D1"]["load"] = "L-D1"
        with self.assertRaises(ValueError):
            self._cfg()

    def test_short_run_follows_the_tape_and_pair_inputs_match(self) -> None:
        self.plan["settings"]["exogenous_stream_ids"] = {"status": "confirmed", "source": "synthetic",
                                                         "value": {"D1": {"load": 11, "sensor": 22, "fault": 33}}}
        self.plan["settings"]["sensor_table"] = {"status": "confirmed", "source": "synthetic", "value": TABLE}
        out = self.root / "out"
        out.mkdir()
        recs = rerun_runner.run_block(self.plan, self.overlays, "D1", out, horizon_s=90.0, root_dir=self.root,
                                      leak_override={"onset_s": 20.0, "progression_duration_s": 40.0})
        import pandas as pd
        t = pd.read_parquet(out / "D1_normal.parquet")
        expect = [0.5 if x < 30 else 0.62 if x < 60 else 0.55 for x in t["time"]]
        self.assertTrue(((t["meta/load_cmd"] - expect).abs() < 1e-12).all())
        for r in recs:
            self.assertTrue(r["exogenous_inputs_in_pair"]["identical"], r["exogenous_inputs_in_pair"])
            self.assertGreater(r["sensor_random_draws"], 0)

    def test_pair_comparison_detects_different_sensor_draws_or_load(self) -> None:
        import numpy as np
        a = {"time": np.arange(3.0), "meta/load_cmd": np.ones(3), "sensor_draws": 9, "sensor_draws_sha256": "a"}
        self.assertTrue(rerun_runner.compare_exogenous(a, dict(a))["identical"])
        self.assertFalse(rerun_runner.compare_exogenous(a, dict(a, sensor_draws_sha256="b"))["identical"])
        self.assertFalse(rerun_runner.compare_exogenous(a, dict(a, **{"meta/load_cmd": np.array([1.0, 1.0, 0.9])}))["identical"])


class StudyRunProtection(unittest.TestCase):
    """Reviewer case: leak progression completes at 6 s without reaching a process limit."""

    def _run(self, mutate=None):
        plan = rerun_study.load_plan(PLAN)
        ov = rerun_study.overlays(plan, ROOT)["D1_tube_leak"]
        cfg, _ = rerun_runner.build_engine_config(plan, ov, horizon_s=16.0, leak_override={
            "onset_s": 2.0, "progression_duration_s": 4.0, "leak_severity_k": 1e-6})
        if mutate:
            mutate(cfg)
        rows, _ = rerun_runner.run_engine(cfg)
        return cfg, rows

    def test_progression_without_process_limit_does_not_trip(self) -> None:
        cfg, rows = self._run()
        self.assertFalse(cfg["safety"]["fault_progress_actuation"])
        self.assertEqual({r["meta/safety_state"] for r in rows}, {"safe"})
        late = [r for r in rows if r["time"] >= 6.0]
        self.assertTrue(late and all(r["meta/fuel_cmd"] > 0 and r["meta/fw_cmd"] > 0 for r in late))
        self.assertEqual(rows[-1]["meta/fault_progress_trip_count"], 1.0)

    def test_process_limit_still_trips(self) -> None:
        def low_pressure_trip(cfg):
            cfg["safety"]["process"]["trip"]["pressure_H"] = 5.0
        cfg, rows = self._run(low_pressure_trip)
        self.assertEqual(rows[-1]["meta/safety_state"], "trip")
        self.assertEqual(rows[-1]["meta/fuel_cmd"], 0.0)
        self.assertEqual(rows[-1]["meta/fw_cmd"], 0.0)


if __name__ == "__main__":
    unittest.main()
