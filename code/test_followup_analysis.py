"""Tests for the follow-up analysis of new runs (code/followup_analysis.py) and the
rerun execution path (code/rerun_runner.py).

Synthetic tests fix the classification rules; the engine tests run the real
simulator for a few minutes of simulated time, write the log to a file, read it
back and analyse it.  None of these tests compares against R2 numbers.
"""
from __future__ import annotations

import csv
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import followup_analysis as fa  # noqa: E402
from _common import detect_sequential_alarms, extract_observation_channels, resolve_repo_root, sha256_file, write_csv  # noqa: E402

ROOT = resolve_repo_root()


def _outcome(**kw):
    base = dict(alarms=[], onset_s=1200.0, start_s=1200.0, run_end_s=3600.0, trip_s=None, domain_exit_s=None,
                event_start_s=None, event_confirm_s=None)
    base.update(kw)
    return fa.block_outcome(**base)


class SyntheticRules(unittest.TestCase):
    def test_alarm_after_event_start_gives_negative_lead_and_no_blank(self) -> None:
        # event starts 1620 s, confirmed 1740 s, flow alarm 2040 s
        o = _outcome(alarms=[2040.0], event_start_s=1620.0, event_confirm_s=1740.0)
        self.assertEqual(o["status"], "detected")
        self.assertEqual(o["first_alarm_s"], 2040.0)
        self.assertEqual(o["delay_s"], 840.0)
        self.assertEqual(o["lead_s"], -420.0)
        self.assertEqual(o["event_status"], "event_observed")
        rows = fa._uniform([{"block": "E9", "detector_or_policy": "F", **o},
                            {"block": "E10", "detector_or_policy": "F", **_outcome()}])
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "b.csv"
            write_csv(p, rows)
            read = list(csv.DictReader(io.StringIO(p.read_text(encoding="utf-8-sig"))))
        for r in read:
            for k, v in r.items():
                self.assertNotEqual(v, "", f"blank cell {k}")
        self.assertEqual(float(read[0]["lead_s"]), -420.0)
        self.assertEqual(read[1]["lead_s"], "NA")

    def test_alarm_after_event_through_detector(self) -> None:
        t = np.arange(0.0, 3600.0 + 1e-9, 2.0)
        z = np.where(t >= 1440.0, 3.0, 0.0)
        zero = np.zeros_like(t)
        tr = {"time": t, "state_score": zero, "flow_z": z, "command_z": zero, "combined_score": np.maximum(z, zero),
              "available_state": np.ones_like(t, bool), "available_flow_command": np.ones_like(t, bool)}
        s = fa.alarm_streams(tr, {"S": 2.0, "F": 2.0, "D": 2.0, "C": 2.0}, start_s=1200.0, persist_s=600.0, cooldown_s=1800.0)
        self.assertEqual(s["F"][0], 2040.0)
        self.assertEqual(s["D"], [])
        self.assertEqual(s["P3"][0], 2040.0)
        self.assertEqual(s["P2"][0], 2040.0)
        o = _outcome(alarms=s["P3"], event_start_s=1620.0, event_confirm_s=1740.0)
        self.assertEqual((o["delay_s"], o["lead_s"]), (840.0, -420.0))

    def test_not_detected_is_censored_at_run_end(self) -> None:
        o = _outcome()
        self.assertEqual(o["status"], "not_detected")
        self.assertEqual(o["censor_s"], 3600.0)
        self.assertIsNone(o["delay_s"])

    def test_trip_censors_and_later_alarm_is_not_counted(self) -> None:
        o = _outcome(alarms=[3000.0], trip_s=2500.0)
        self.assertEqual(o["status"], "censored_protection_trip")
        self.assertEqual(o["exposure_end_s"], 2500.0)
        self.assertIsNone(o["first_alarm_s"])

    def test_domain_exit_before_trip(self) -> None:
        o = _outcome(trip_s=2500.0, domain_exit_s=2300.0)
        self.assertEqual(o["status"], "censored_domain_exit")
        self.assertEqual(o["exposure_end_reason"], "domain_exit")

    def test_alarm_before_trip_is_detected(self) -> None:
        o = _outcome(alarms=[2400.0], trip_s=2500.0, event_start_s=None)
        self.assertEqual(o["status"], "detected")
        self.assertEqual(o["event_status"], "event_not_observed")
        self.assertIsNone(o["lead_s"])

    def test_pre_onset_alarm_is_counted_separately(self) -> None:
        o = _outcome(alarms=[1300.0, 2040.0], onset_s=1500.0)
        self.assertEqual(o["pre_onset_alarms"], 1)
        self.assertEqual(o["first_alarm_s"], 2040.0)

    def test_future_event_does_not_limit_first_alarm(self) -> None:
        # R2 path counted alarms only before the event; here the alarm after the event is kept
        o = _outcome(alarms=[3500.0], event_start_s=1800.0)
        self.assertEqual(o["status"], "detected")
        self.assertEqual(o["lead_s"], -1700.0)

    def test_summary_keeps_counts_for_censored_blocks(self) -> None:
        rows = [dict(split="evaluation", detector_or_policy="F", status="detected", delay_s=600.0),
                dict(split="evaluation", detector_or_policy="F", status="censored_protection_trip", delay_s=None),
                dict(split="evaluation", detector_or_policy="F", status="not_detected", delay_s=None)]
        s = [r for r in fa.summarise(rows) if r["detector_or_policy"] == "F"][0]
        self.assertEqual((s["n_blocks"], s["n_detected"], s["n_not_detected"], s["n_censored_protection_trip"]), (3, 1, 1, 1))
        self.assertEqual(s["delay_median_s_detected_only"], 600.0)


def _engine_available() -> bool:
    try:
        import iapws  # noqa: F401
        import pandas  # noqa: F401
        import pyarrow  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return True


@unittest.skipUnless(_engine_available(), "simulator dependencies not installed")
class EngineLogToAnalysis(unittest.TestCase):
    """Real engine -> saved file -> analysis."""

    def test_dropout_holdover_expiry_bad_value_and_recovery_reach_the_analysis(self) -> None:
        import rerun_runner as rr
        import rerun_study
        from boiler_pdm_sim.sensors.sensor_model import SensorModel
        from boiler_pdm_sim.simulator import Simulator

        plan = rerun_study.load_plan(ROOT / "rerun" / "rerun_plan.json")
        ov = rerun_study.overlays(plan, ROOT)["D1_normal"]
        cfg, _ = rr.build_engine_config(plan, ov, horizon_s=120.0)
        original = SensorModel.observe

        def observe(self, t, y, params=None):
            obs = original(self, t, y, params)
            if abs(t - 30.0) < 1e-9 or 50.0 <= t < 66.0:   # single dropout, then a 16 s dropout
                obs["drum_level"] = float("nan")
                self._last_quality["drum_level"] = "bad"
            elif 80.0 <= t < 86.0:                           # finite but bad
                obs["drum_level"] = 9.9
                self._last_quality["drum_level"] = "bad"
            return obs

        SensorModel.observe = observe
        try:
            rows = Simulator(seed=int(cfg["sim"]["seed"])).run(cfg)
        finally:
            SensorModel.observe = original
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.parquet"
            rr.rows_to_table(rows).to_parquet(p, index=False)
            log = fa.load_run_log(p)
        ch = extract_observation_channels(log, require_conditioned=True)
        t = ch["time"]
        at = {round(float(x), 1): i for i, x in enumerate(t)}
        lvl, av = ch["l_obs"], ch["available_state"]
        status = log["meta/obs_status_drum_level"]
        self.assertEqual(status[at[30.0]], "held")
        self.assertTrue(av[at[30.0]])
        self.assertEqual(lvl[at[30.0]], lvl[at[28.0]])
        self.assertTrue(av[at[58.0]])                      # age 10 s
        self.assertFalse(av[at[60.0]])                     # age 12 s > 10 s
        self.assertTrue(math.isnan(lvl[at[62.0]]))
        self.assertTrue(av[at[66.0]])                      # recovery
        self.assertEqual(status[at[66.0]], "valid")
        self.assertEqual(lvl[at[82.0]], lvl[at[78.0]])     # bad finite value never used
        self.assertNotEqual(lvl[at[82.0]], 9.9)
        self.assertTrue(av[at[86.0]])
        self.assertEqual(log["meta/obs_sensor_configured_feedwater_flow"][0], 1.0)
        # an unavailable row breaks persistence: constant high score, persistence 20 s from 40 s
        score = np.full(len(t), 5.0)
        self.assertEqual(detect_sequential_alarms(t, score, av, 1.0, start_s=40.0, persist_s=20.0, cooldown_s=1e6), [86.0])
        self.assertEqual(detect_sequential_alarms(t, score, np.ones_like(av), 1.0, start_s=40.0, persist_s=20.0, cooldown_s=1e6), [60.0])
        # without conditioned columns the follow-up mode refuses to fall back to raw obs
        stripped = {k: v for k, v in log.items() if not k.startswith("meta/obs_available_")}
        with self.assertRaises(KeyError):
            extract_observation_channels(stripped, require_conditioned=True)

    def test_runner_files_and_followup_analysis(self) -> None:
        import rerun_runner as rr
        import rerun_study

        plan = rerun_study.load_plan(ROOT / "rerun" / "rerun_plan.json")
        overlays = rerun_study.overlays(plan, ROOT)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            eps = []
            for block in ("D1", "E1"):
                eps += rr.run_block(plan, overlays, block, out, horizon_s=300.0,
                                    leak_override={"onset_s": 100.0, "progression_duration_s": 150.0})
            (out / "run_manifest.json").write_text(json.dumps({"episodes": eps}), encoding="utf-8")
            for e in eps:
                self.assertEqual(sha256_file(out / e["log_file"]), e["log_sha256"])
                self.assertTrue(e["exogenous_load_identical_in_pair"])
                prov = json.loads((out / f"{e['episode']}.provenance.json").read_text(encoding="utf-8"))
                self.assertTrue(any(x["status"] == "assumed" for x in prov))
                self.assertTrue(any(x["status"] == "dev_override" for x in prov))
            res = fa.analyse(out, start_s=60.0, window_s=40.0, persist_s=20.0, cooldown_s=100.0)
            logs = {e["episode"]: fa.load_run_log(out / e["log_file"]) for e in eps}
        self.assertEqual(len(res["blocks"]), 2 * 7)
        allowed = {"detected", "not_detected", "censored_protection_trip", "censored_domain_exit"}
        for r in res["blocks"]:
            self.assertIn(r["status"], allowed)
            if r["status"] == "detected":
                log = logs[r["episode"]]
                i = int(np.flatnonzero(np.isclose(log["time"], r["first_alarm_s"]))[0])
                self.assertEqual(r["leak_flow_at_alarm_kg_s"], float(log["truth/m_leak"][i]))
                self.assertEqual(r["steam_flow_at_alarm_kg_s"], float(log["truth/steam_flow"][i]))
                self.assertGreaterEqual(r["first_alarm_s"], 100.0)
                self.assertLessEqual(r["first_alarm_s"], r["exposure_end_s"])
            else:
                self.assertIsNone(r["delay_s"])
                self.assertIsNotNone(r["censor_s"])
        self.assertEqual({r["split"] for r in res["normal_summary"]}, {"development", "evaluation"})
        dev = [r for r in res["normal_summary"] if r["split"] == "development" and r["detector_or_policy"] == "C"][0]
        self.assertEqual(dev["alarm_count"], 0)  # zero-alarm calibration on the development normal run
        self.assertIn("conditioned", res["definitions"]["observation_source"])


if __name__ == "__main__":
    unittest.main()
