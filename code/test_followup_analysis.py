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
        o = _outcome(alarms=[3500.0], event_start_s=1800.0, event_confirm_s=1920.0)
        self.assertEqual(o["status"], "detected")
        self.assertEqual(o["lead_s"], -1700.0)

    def test_summary_keeps_counts_for_censored_blocks(self) -> None:
        rows = [dict(split="evaluation", detector_or_policy="F", status="detected", delay_s=600.0),
                dict(split="evaluation", detector_or_policy="F", status="censored_protection_trip", delay_s=None),
                dict(split="evaluation", detector_or_policy="F", status="not_detected", delay_s=None)]
        s = [r for r in fa.summarise(rows) if r["detector_or_policy"] == "F"][0]
        self.assertEqual((s["n_blocks"], s["n_detected"], s["n_not_detected"], s["n_censored_protection_trip"]), (3, 1, 1, 1))
        self.assertEqual(s["delay_median_s_detected_only"], 600.0)


# --- effective interval (third review, item 2) --------------------------------

def _syn_log(seed: int, *, t_end: float = 1200.0, trip_at: float | None = None, dom_at: float | None = None,
             leak_from: float | None = None, event_from: float | None = None) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    t = np.arange(0.0, t_end + 1e-9, 2.0)
    n = len(t)
    q_s = 1.3 + 0.05 * np.sin(t / 37.0) + 0.002 * rng.standard_normal(n)
    q_f = q_s + 0.003 * rng.standard_normal(n)
    fw = 0.5 + 0.2 * (q_s - 1.3) + 0.002 * rng.standard_normal(n)
    lvl = 0.85 + 0.002 * rng.standard_normal(n)
    p = 7.0 + 0.005 * rng.standard_normal(n)
    if leak_from is not None:
        k = t >= leak_from
        q_f = np.where(k, q_f + 0.2, q_f)
        fw = np.where(k, fw + 0.1, fw)
    if event_from is not None:
        k = t >= event_from
        fw = np.where(k, 1.0, fw)
        lvl = np.where(k, 0.70, lvl)
    state = np.array(["safe"] * n, dtype=object)
    if trip_at is not None:
        state[t >= trip_at] = "trip"
    feas = np.ones(n)
    if dom_at is not None:
        feas[t >= dom_at] = 0.0
    on = np.ones(n)
    log = {"time": t, "meta/fw_cmd": fw, "meta/q_bd": np.zeros(n), "label/safety_state": state,
           "truth/state_feasible": feas, "truth/drum_level": lvl, "truth/drum_pressure": p,
           "truth/steam_flow": q_s, "truth/m_leak": np.where(t >= (leak_from or 1e9), 0.2, 0.0)}
    for ch, v in (("drum_pressure", p), ("drum_level", lvl), ("feedwater_flow", q_f), ("steam_flow", q_s)):
        log[f"meta/obs_held_{ch}"] = v
        log[f"meta/obs_available_{ch}"] = on
    return log


def _after(log: dict[str, np.ndarray], t0: float, *, fw_shift: float = 0.0, level_shift: float = 0.0) -> dict[str, np.ndarray]:
    out = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in log.items()}
    k = out["time"] >= t0
    out["meta/fw_cmd"] = np.where(k, out["meta/fw_cmd"] + fw_shift, out["meta/fw_cmd"])
    for key in ("meta/obs_held_drum_level", "truth/drum_level"):
        out[key] = np.where(k, out[key] + level_shift, out[key])
    return out


EPS = {"D1_normal": {"block": "D1", "split": "development", "condition": "normal", "onset_s": None},
       "D2_normal": {"block": "D2", "split": "development", "condition": "normal", "onset_s": None},
       "E1_normal": {"block": "E1", "split": "evaluation", "condition": "normal", "onset_s": None},
       "E1_tube_leak": {"block": "E1", "split": "evaluation", "condition": "tube_leak", "onset_s": 150.0}}
KW = dict(start_s=60.0, window_s=20.0, persist_s=10.0, cooldown_s=100.0)


def _logs(**over):
    logs = {"D1_normal": _syn_log(1, dom_at=200.0), "D2_normal": _syn_log(2),
            "E1_normal": _syn_log(3), "E1_tube_leak": _syn_log(4, leak_from=150.0, dom_at=280.0)}
    logs.update(over)
    return logs


class EffectiveInterval(unittest.TestCase):
    def test_data_after_dev_domain_exit_does_not_change_fit_or_thresholds(self) -> None:
        # counterexample A: dev normal leaves the domain at 200 s; commands change only after 400 s
        base = fa.analyse_logs(_logs(), EPS, **KW)
        logs = _logs()
        logs["D1_normal"] = _after(logs["D1_normal"], 400.0, fw_shift=0.3)
        moved = fa.analyse_logs(logs, EPS, **KW)
        self.assertEqual(base["definitions"]["fit_params"], moved["definitions"]["fit_params"])
        self.assertEqual(base["definitions"]["thresholds"], moved["definitions"]["thresholds"])
        self.assertEqual(base["blocks"], moved["blocks"])
        self.assertEqual(base["normals"], moved["normals"])
        d1 = base["definitions"]["effective_interval"]["per_episode"]["D1_normal"]
        self.assertEqual((d1["exposure_end_s"], d1["exposure_end_reason"], d1["n_rows_kept"]), (200.0, "domain_exit", 100))

    def test_invariance_to_any_data_after_every_boundary(self) -> None:
        base = fa.analyse_logs(_logs(E1_normal=_syn_log(3, trip_at=500.0)), EPS, **KW)
        logs = _logs(E1_normal=_syn_log(3, trip_at=500.0))
        logs["D1_normal"] = _after(logs["D1_normal"], 200.0, fw_shift=0.5, level_shift=-0.2)
        logs["E1_normal"] = _after(logs["E1_normal"], 500.0, fw_shift=0.5, level_shift=-0.2)
        logs["E1_tube_leak"] = _after(logs["E1_tube_leak"], 280.0, fw_shift=0.5, level_shift=-0.2)
        moved = fa.analyse_logs(logs, EPS, **KW)
        for key in ("fit_params", "thresholds", "fit_sample_n", "state_fit_sample_n"):
            self.assertEqual(base["definitions"][key], moved["definitions"][key])
        self.assertEqual(base["blocks"], moved["blocks"])
        self.assertEqual(base["normals"], moved["normals"])

    def test_normal_run_exposure_and_alarms_stop_at_trip(self) -> None:
        # counterexample B: monitoring from 60 s, trip at 200 s, log to 1200 s; state jumps after the trip
        trip = _after(_syn_log(3, trip_at=200.0), 200.0, level_shift=-0.3)
        res = fa.analyse_logs(_logs(E1_normal=trip), EPS, **KW)
        rows = {r["detector_or_policy"]: r for r in res["normals"] if r["episode"] == "E1_normal"}
        self.assertEqual(rows["S"]["monitoring_exposure_s"], 140.0)
        self.assertEqual(rows["S"]["exposure_end_reason"], "protection_trip")
        same = fa.analyse_logs(_logs(E1_normal=_syn_log(3, trip_at=200.0)), EPS, **KW)
        rows_same = {r["detector_or_policy"]: r for r in same["normals"] if r["episode"] == "E1_normal"}
        self.assertEqual(rows["S"]["alarm_count"], rows_same["S"]["alarm_count"])  # the jump after the trip is not counted
        full = fa.analyse_logs(_logs(E1_normal=_after(_syn_log(3), 200.0, level_shift=-0.3)), EPS, **KW)
        rows_full = {r["detector_or_policy"]: r for r in full["normals"] if r["episode"] == "E1_normal"}
        self.assertGreater(rows_full["S"]["alarm_count"], rows["S"]["alarm_count"])  # the same jump without a trip alarms
        self.assertEqual(rows_full["S"]["monitoring_exposure_s"], 1140.0)

    def test_event_outside_interval_gives_no_lead_but_delay_stays(self) -> None:
        # counterexample C: alarm 204 s, domain exit 280 s, event 300 s / confirmed 420 s
        o = _outcome(alarms=[204.0], onset_s=150.0, start_s=60.0, run_end_s=1200.0, domain_exit_s=280.0,
                     event_start_s=300.0, event_confirm_s=420.0)
        self.assertEqual((o["status"], o["delay_s"]), ("detected", 54.0))
        self.assertEqual(o["event_status"], "event_not_observed")
        self.assertIsNone(o["lead_s"])
        o = _outcome(alarms=[204.0], onset_s=150.0, start_s=60.0, run_end_s=1200.0, domain_exit_s=280.0,
                     event_start_s=250.0, event_confirm_s=370.0)
        self.assertEqual(o["event_status"], "event_unconfirmed_at_exposure_end")
        self.assertIsNone(o["lead_s"])
        self.assertEqual(o["delay_s"], 54.0)
        leak = _syn_log(4, leak_from=150.0, dom_at=280.0, event_from=250.0)
        res = fa.analyse_logs(_logs(E1_tube_leak=leak), EPS, **KW)
        for r in res["blocks"]:
            self.assertEqual(r["event_status"], "event_unconfirmed_at_exposure_end")
            self.assertIsNone(r["lead_s"])
            self.assertLessEqual(r["exposure_end_s"], 280.0)
        leak = _syn_log(4, leak_from=150.0, event_from=170.0)
        res = fa.analyse_logs(_logs(E1_tube_leak=leak), EPS, **KW)
        f = [r for r in res["blocks"] if r["detector_or_policy"] == "F"][0]
        self.assertEqual((f["event_status"], f["event_start_s"], f["event_confirm_s"]), ("event_observed", 170.0, 290.0))
        if f["status"] == "detected":
            self.assertEqual(f["lead_s"], 170.0 - f["first_alarm_s"])

    def test_boundary_row_rule(self) -> None:
        o = _outcome(alarms=[2500.0], trip_s=2500.0)
        self.assertEqual(o["status"], "censored_protection_trip")
        o = _outcome(alarms=[3600.0])
        self.assertEqual((o["status"], o["first_alarm_s"]), ("detected", 3600.0))
        o = _outcome(alarms=[1300.0, 2400.0], onset_s=2450.0, trip_s=2400.0)
        self.assertEqual(o["pre_onset_alarms"], 1)

    def test_insufficient_development_data_stops(self) -> None:
        with self.assertRaises(fa.InsufficientDevelopmentData):
            fa.analyse_logs(_logs(D1_normal=_syn_log(1, trip_at=50.0)), EPS, **KW)
        with self.assertRaises(fa.InsufficientDevelopmentData):
            fa.analyse_logs(_logs(D1_normal=_syn_log(1, dom_at=76.0)), EPS, **KW)  # 8 monitored rows



# --- same-time exposure ends (fourth review, item 1) ---------------------------

class LastRowTie(unittest.TestCase):
    """A trip or domain exit on the last log row ends the interval before that row."""

    def test_last_row_trip_is_excluded(self) -> None:
        b = fa.exposure_bounds(_syn_log(4, trip_at=1200.0), 60.0)
        self.assertEqual((b["exposure_end_reason"], b["exposure_end_s"], b["n_rows_kept"], b["n_rows_total"]),
                         ("protection_trip", 1200.0, 600, 601))

    def test_last_row_domain_exit_is_excluded(self) -> None:
        b = fa.exposure_bounds(_syn_log(4, dom_at=1200.0), 60.0)
        self.assertEqual((b["exposure_end_reason"], b["exposure_end_s"], b["n_rows_kept"]), ("domain_exit", 1200.0, 600))

    def test_trip_before_domain_exit_on_the_same_row(self) -> None:
        self.assertEqual(fa.exposure_end(1200.0, 1200.0, 1200.0), ("protection_trip", 1200.0))
        self.assertEqual(fa.exposure_end(1200.0, None, 1200.0), ("domain_exit", 1200.0))
        self.assertEqual(fa.exposure_end(1200.0, 1300.0, 1250.0), ("run_end", 1200.0))

    def test_normal_run_end_keeps_the_last_row(self) -> None:
        b = fa.exposure_bounds(_syn_log(4), 60.0)
        self.assertEqual((b["exposure_end_reason"], b["exposure_end_s"], b["n_rows_kept"]), ("run_end", 1200.0, 601))

    def test_last_invalid_dev_normal_row_does_not_change_fit_or_thresholds(self) -> None:
        def with_last_row(log):
            out = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in log.items()}
            out["meta/fw_cmd"][-1] += 0.5
            for key in ("meta/obs_held_drum_level", "truth/drum_level", "meta/obs_held_feedwater_flow"):
                out[key][-1] -= 0.2
            return out

        trip = _syn_log(2, trip_at=1200.0)
        base = fa.analyse_logs(_logs(D2_normal=trip), EPS, **KW)
        moved = fa.analyse_logs(_logs(D2_normal=with_last_row(trip)), EPS, **KW)
        for key in ("fit_params", "thresholds", "fit_sample_n", "state_fit_sample_n"):
            self.assertEqual(base["definitions"][key], moved["definitions"][key])
        self.assertEqual(base["blocks"], moved["blocks"])
        self.assertEqual(base["normals"], moved["normals"])
        # the same change on a valid last row (no trip) does reach the fit, so the check above is not vacuous
        free = fa.analyse_logs(_logs(), EPS, **KW)
        free_moved = fa.analyse_logs(_logs(D2_normal=with_last_row(_syn_log(2))), EPS, **KW)
        self.assertNotEqual(free["definitions"]["fit_params"], free_moved["definitions"]["fit_params"])

    def test_event_dwell_on_last_invalid_row_is_unconfirmed(self) -> None:
        # review counterexample: 2 s rows, last row 1200 s, event condition from 1080 s (120 s dwell ends at 1200 s)
        for kw in ({"trip_at": 1200.0}, {"dom_at": 1200.0}):
            leak = _syn_log(4, leak_from=150.0, event_from=1080.0, **kw)
            self.assertEqual(fa.functional_event(fa.truncate_log(leak, fa.exposure_bounds(leak, 60.0)["n_rows_kept"])),
                             ("event_unconfirmed_at_exposure_end", 1080.0, None))
            res = fa.analyse_logs(_logs(E1_tube_leak=leak), EPS, **KW)
            for r in res["blocks"]:
                self.assertEqual(r["event_status"], "event_unconfirmed_at_exposure_end", (kw, r["detector_or_policy"]))
                self.assertIsNone(r["lead_s"])
                self.assertIsNone(r["event_confirm_s"])
                self.assertEqual(r["exposure_end_s"], 1200.0)
                if r["status"] == "detected":
                    self.assertLess(r["first_alarm_s"], 1200.0)
                    self.assertEqual(r["delay_s"], r["first_alarm_s"] - 150.0)  # delay before the trip/exit is kept
        leak = _syn_log(4, leak_from=150.0, event_from=1080.0)  # same log, plain run end: the last row is valid
        res = fa.analyse_logs(_logs(E1_tube_leak=leak), EPS, **KW)
        for r in res["blocks"]:
            self.assertEqual((r["event_status"], r["event_confirm_s"], r["exposure_end_reason"]),
                             ("event_observed", 1200.0, "run_end"))

    def test_alarm_at_trip_or_exit_on_the_run_end_is_not_a_detection(self) -> None:
        for kw, status in (({"trip_s": 3600.0}, "censored_protection_trip"), ({"domain_exit_s": 3600.0}, "censored_domain_exit")):
            o = _outcome(alarms=[3600.0], **kw)
            self.assertEqual((o["status"], o["first_alarm_s"], o["exposure_end_s"]), (status, None, 3600.0))
            o = _outcome(alarms=[3000.0, 3600.0], **kw)
            self.assertEqual((o["status"], o["first_alarm_s"], o["delay_s"]), ("detected", 3000.0, 1800.0))
            o = _outcome(alarms=[2000.0], event_start_s=3480.0, event_confirm_s=3600.0, **kw)
            self.assertEqual((o["event_status"], o["lead_s"]), ("event_unconfirmed_at_exposure_end", None))
        o = _outcome(alarms=[3600.0])
        self.assertEqual((o["status"], o["first_alarm_s"]), ("detected", 3600.0))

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
