"""Tests of the reconstructed-configuration study profile (code/reconstructed_study.py):
plan source classes, configuration application, full block selection, input and pin
checks, the frozen engine-configuration check, the analysis input check of
code/reconstructed_report.py, and run records for failures in the middle of a run.

The environment pin is never replaced in these tests: tests that need a ready, frozen plan
expect the frozen environment (Python 3.12.3 and requirements-lock.txt) and are skipped,
with the reason printed, anywhere else.  Tests that need the per-run logs of
recon24_20261213 look in the run directory or in BOILERLENS_LOGS_DIR and are skipped when
the logs are not there."""
from __future__ import annotations

import json
import os
import platform
import shutil
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reconstructed_inputs  # noqa: E402
import reconstructed_study as rs  # noqa: E402
import rerun_runner  # noqa: E402
from _common import load_csv  # noqa: E402

ROOT = rs.ROOT
PLAN_PATH = ROOT / rs.PLAN_REL              # frozen plan bound to recon24_20261213
PLAN_V2_PATH = ROOT / rs.CURRENT_PLAN_REL   # same settings, frozen for the current check code
RUN_DIR = ROOT / "results_reconstructed" / "recon24_20261213"
LOGS_DIR = Path(os.environ.get("BOILERLENS_LOGS_DIR", str(RUN_DIR)))
FROZEN_ENV = rs.load_plan(PLAN_V2_PATH).get("pins", {}).get("environment")
IN_FROZEN_ENV = FROZEN_ENV == rs.environment_identity()
HAVE_LOGS = (LOGS_DIR / "D1_normal.parquet").is_file()


def _get(cfg: dict, path: str):
    node = cfg
    for k in path.split("."):
        node = node[k]
    return node


class PlanProfile(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = rs.load_plan(PLAN_PATH)

    def test_every_setting_has_a_source_class(self) -> None:
        for name, item in self.plan["settings"].items():
            self.assertIn(item["status"], rs.SOURCE_CLASSES, name)
            if item["status"] in rs.NEEDS_RATIONALE:
                self.assertTrue(item.get("rationale"), name)

    def test_plan_errors_catch_missing_rationale_unknown_class_and_missing_value(self) -> None:
        p = deepcopy(self.plan)
        p["settings"]["manual_steam_command"].pop("rationale")
        p["settings"]["dt_s"]["status"] = "assumed"
        p["settings"]["horizon_s"]["value"] = None
        errs = " ".join(rs.plan_errors(p, ROOT))
        self.assertIn("manual_steam_command: new_choice needs a rationale", errs)
        self.assertIn("dt_s: source class 'assumed'", errs)
        self.assertIn("horizon_s: no value", errs)

    def test_metadata_event_times_are_not_settings(self) -> None:
        for col in ("functional_start_s", "functional_confirm_s", "process_trip_s", "domain_exit_s"):
            self.assertIn(col, self.plan["not_used_as_inputs"])
            self.assertNotIn(col, self.plan["settings"])
        p = deepcopy(self.plan)
        p["settings"]["process_trip_s"] = {"value": 1.0, "status": "preserved_record", "source": "data/episode_metadata.csv"}
        self.assertTrue(any("not used as an input" in e for e in rs.plan_errors(p, ROOT)))

    def test_load_values_are_not_described_as_rated_load(self) -> None:
        note = self.plan["settings"]["manual_fuel_cmd_by_base_command"]["note"]
        self.assertIn("not a fraction of rated load", note)


class ConfigApplication(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.plan = rs.load_plan(PLAN_PATH)
        cls.ovs = rs.episode_overlays(cls.plan, ROOT)
        cls.meta = {m["episode"]: m for m in load_csv(ROOT / "data" / "episode_metadata.csv")}
        cls.built = {ep: rs.build_full_config(cls.plan, cls.ovs[ep]) for ep in ("D1_normal", "D4_tube_leak", "E6_tube_leak")}

    def test_plan_values_reach_the_engine_config(self) -> None:
        cfg, _ = self.built["D4_tube_leak"]
        s = self.plan["settings"]
        self.assertEqual(cfg["sim"]["dt"], 2.0)
        self.assertEqual(cfg["sim"]["horizon_s"], 21600.0)
        self.assertEqual(cfg["sim"]["seed"], 3104)
        for k in ("controller_dt_s", "sensor_dt_s", "logger_dt_s"):
            self.assertEqual(cfg["sim"]["timebase"][k], 2.0)
        for ch, vals in s["sensor_table"]["value"].items():
            for k, v in vals.items():
                self.assertEqual(cfg["sensors"][ch][k], v, f"{ch}.{k}")
            self.assertEqual(cfg["sensors"][ch]["sample_period_s"], 2.0)
        self.assertEqual(cfg["sensors"]["feedwater_flow"]["tau_s"], 0.5)
        self.assertEqual(cfg["control"]["manual_outputs"]["fuel_cmd"], 0.61)
        self.assertEqual(cfg["control"]["manual_outputs"]["fw_cmd"], 0.03)
        self.assertEqual(cfg["control"]["manual_outputs"]["steam_demand"], 0.5)
        self.assertEqual(cfg["control"]["drum_level_pid"]["kp"], 3.0)
        self.assertEqual(cfg["control"]["drum_level_pid"]["umin"], -1.0)
        self.assertEqual(cfg["control"]["mode_schedule"][0], {"start_s": 0.0, "mode": "manual", "duration_s": 60.0})
        self.assertEqual(cfg["control"]["obs_conditioner"]["max_hold_s"], 10.0)
        self.assertEqual(cfg["safety"]["process"], s["pressure_level_protection_limits"]["value"])
        self.assertEqual(cfg["safety"]["alarm"]["fw_cmd_max"], 0.95)
        self.assertTrue(cfg["safety"]["lockout_on_trip"])
        self.assertFalse(cfg["safety"]["fault_progress_actuation"])
        self.assertTrue(cfg["validation"]["schema_strict"])
        m = self.meta["D4_tube_leak"]
        f = cfg["fault_instances"][0]
        self.assertEqual((f["onset_s"], f["duration_s"], f["k_leak_kg_s_per_sqrtbar"]),
                         (float(m["onset_s"]), float(m["progression_duration_s"]), float(m["leak_severity_k"])))

    def test_manual_fuel_and_steam_follow_the_base_command(self) -> None:
        cfg, _ = self.built["D1_normal"]
        self.assertEqual(cfg["control"]["manual_outputs"]["fuel_cmd"], 0.66)
        self.assertEqual(cfg["control"]["manual_outputs"]["steam_demand"], 0.55)
        self.assertEqual(cfg["fault_instances"], [])

    def test_seeds_and_tape_come_from_the_plan(self) -> None:
        cfg, prov = self.built["E6_tube_leak"]
        ids = self.plan["settings"]["exogenous_stream_ids"]["value"]["E6"]
        self.assertEqual(ids, {s: reconstructed_inputs.rule_seed("E6", s) for s in ("load", "sensor", "fault")})
        self.assertEqual(cfg["sim"]["sensor_seed"], ids["sensor"])
        self.assertEqual(cfg["scenario"]["type"], "tape")
        e = self.plan["settings"]["load_realization"]["value"]["E6"]
        times, vals = rs.rerun_study.load_tape(e, ROOT)
        self.assertEqual(cfg["scenario"]["tape"]["value"], vals)
        self.assertEqual(cfg["scenario"]["tape"]["time_s"][-1], 21600.0)
        self.assertEqual(next(p for p in prov if p["config_path"] == "scenario.seed")["status"], "not_used")

    def test_provenance_covers_every_value_with_allowed_classes(self) -> None:
        for ep, (cfg, prov) in self.built.items():
            paths = {p["config_path"] for p in prov}
            for path, _ in rs._leaves(cfg):
                self.assertTrue(rs._covered(path, paths), f"{ep}: {path} has no provenance")
            self.assertTrue({p["status"] for p in prov} <= set(rs.ALLOWED_PROV), ep)
            self.assertFalse([p for p in prov if p["status"] in ("assumed", "missing", "dev_override")], ep)

    def test_normal_and_leak_branch_differ_only_in_the_fault(self) -> None:
        a, _ = rs.build_full_config(self.plan, self.ovs["E6_normal"])
        b, _ = self.built["E6_tube_leak"]
        a2, b2 = deepcopy(a), deepcopy(b)
        a2.pop("fault_instances")
        b2.pop("fault_instances")
        self.assertEqual(a2, b2)

    def test_unknown_runner_status_is_refused(self) -> None:
        orig = rerun_runner.build_engine_config

        def bad(*a, **k):
            cfg, prov = orig(*a, **k)
            prov.append({"config_path": "x.y", "value": 1, "status": "assumed", "source": "test"})
            return cfg, prov

        with mock.patch.object(rerun_runner, "build_engine_config", bad):
            with self.assertRaises(ValueError):
                rs.build_full_config(self.plan, self.ovs["D1_normal"])


class Selection(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = rs.load_plan(PLAN_PATH)

    def test_study_uses_all_twelve_blocks(self) -> None:
        full = [f"D{i}" for i in range(1, 5)] + [f"E{i}" for i in range(1, 9)]
        self.assertEqual(rs.select_blocks(self.plan, None, mode="study"), full)
        self.assertEqual(rs.select_blocks(self.plan, "all", mode="study"), full)
        self.assertEqual(rs.select_blocks(self.plan, ",".join(reversed(full)), mode="study"), full)

    def test_partial_duplicate_and_unknown_selections_are_refused(self) -> None:
        for sel in ("D1,E1", "D1,D1,D2,D3,D4,E1,E2,E3,E4,E5,E6,E7,E8", "D1,D2,D3,D4,E1,E2,E3,E4,E5,E6,E7,E8,E9"):
            with self.assertRaises(ValueError, msg=sel):
                rs.select_blocks(self.plan, sel, mode="study")

    def test_feasibility_is_development_only(self) -> None:
        self.assertEqual(rs.select_blocks(self.plan, None, mode="feasibility"), ["D1", "D2", "D3", "D4"])
        with self.assertRaises(ValueError):
            rs.select_blocks(self.plan, "D1,D2,D3,D4,E1", mode="feasibility")

    def test_no_horizon_or_leak_override_option(self) -> None:
        for opt in ("--horizon-s", "--onset-s", "--progression-s", "--leak-k"):
            with self.assertRaises(SystemExit):
                with mock.patch("sys.stderr"):
                    rs.main(["run", "--run-id", "x", opt, "900"])

    def test_readiness_fails_on_missing_or_duplicate_block(self) -> None:
        p = deepcopy(self.plan)
        p["blocks"] = p["blocks"][:-1]
        rep = rs.readiness(p, ROOT)
        self.assertFalse(rep["ready"])
        self.assertFalse(next(c for c in rep["checks"] if c["check"] == "blocks_12_runs_24")["passed"])
        p = deepcopy(self.plan)
        p["blocks"][-1] = dict(p["blocks"][0])
        self.assertFalse(rs.readiness(p, ROOT)["ready"])


class InputsAndPins(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = rs.load_plan(PLAN_PATH)
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def _check(self, rep: dict, name: str) -> dict:
        return next(c for c in rep["checks"] if c["check"] == name)

    def test_current_plan_builds_all_configurations(self) -> None:
        rep = rs.readiness(self.plan, ROOT)
        failed = [c["check"] for c in rep["checks"] if not c["passed"]]
        # plan.json is frozen with the code of run recon24_20261213; only the check-code pin may differ
        self.assertTrue(set(failed) <= {"pins"}, failed)
        self.assertEqual(len(rep["episode_config_sha256"]), 24)

    def test_seed_not_from_the_rule_is_refused(self) -> None:
        p = deepcopy(self.plan)
        p["settings"]["exogenous_stream_ids"]["value"]["E3"]["sensor"] += 1
        self.assertFalse(self._check(rs.readiness(p, ROOT), "seeds_and_tapes")["passed"])

    def test_tampered_tape_is_refused(self) -> None:
        p = deepcopy(self.plan)
        e = p["settings"]["load_realization"]["value"]["D2"]
        src = ROOT / e["path"]
        dst = self.tmp / "tape.csv"
        lines = src.read_text(encoding="utf-8").splitlines()
        t, v = lines[100].split(",")
        lines[100] = f"{t},{float(v) + 0.01!r}"
        dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
        e["path"] = str(dst)
        e["sha256"] = rs.sha256_file(dst)
        errs = self._check(rs.readiness(p, ROOT), "seeds_and_tapes")["errors"]
        self.assertTrue(any("not byte-identical" in x for x in errs), errs)

    def test_pin_difference_is_reported_and_unfrozen_study_refused(self) -> None:
        now = rs.current_pins(self.plan, ROOT)
        frozen = deepcopy(now)
        frozen["code_sha256"]["code/followup_analysis.py"] = "0" * 64
        frozen["environment"]["packages"]["numpy"] = "0.0"
        diffs = rs.pin_differences(frozen, now)
        self.assertTrue(any("followup_analysis" in d for d in diffs))
        self.assertTrue(any("environment" in d for d in diffs))
        if not self.plan.get("pins"):
            rep = rs.readiness(self.plan, ROOT, require_frozen=True)
            self.assertFalse(rep["ready"])


def _log(n: int = 11, dt: float = 2.0, *, trip_at: int | None = None, infeasible_at: int | None = None,
         nan_at: int | None = None):
    import numpy as np
    import pandas as pd

    t = np.arange(n) * dt
    d = {"time": t, "label/safety_state": np.array(["safe"] * n, dtype=object),
         "truth/state_feasible": np.ones(n), "truth/drum_level": np.full(n, 0.85), "truth/drum_pressure": np.full(n, 7.0),
         "truth/steam_flow": np.full(n, 1.2), "truth/m_leak": np.zeros(n), "meta/fw_cmd": np.full(n, 0.4),
         "meta/load_cmd": np.full(n, 0.55)}
    for c in rerun_runner.CONTROL_CHANNELS:
        d[f"meta/obs_held_{c}"] = np.ones(n)
        d[f"meta/obs_available_{c}"] = np.ones(n, dtype=bool)
    if trip_at is not None:
        d["label/safety_state"][trip_at:] = "trip"
    if infeasible_at is not None:
        d["truth/state_feasible"][infeasible_at:] = 0.0
    if nan_at is not None:
        d["truth/drum_pressure"][nan_at] = np.nan
    return pd.DataFrame(d)


class DrawTraceComparison(unittest.TestCase):
    def _tr(self, n, d):
        import numpy as np

        return {"t": np.arange(len(n)) * 2.0, "n": np.asarray(n, dtype=np.int64), "d": np.asarray(d, dtype="S16")}

    def test_divergence_after_the_limit_is_reported_but_not_counted(self) -> None:
        a = self._tr([3, 6, 9, 12], [b"a", b"b", b"c", b"d"])
        b = self._tr([3, 6, 9, 11], [b"a", b"b", b"c", b"x"])
        r = rs.compare_draw_traces(a, b, 6.0)
        self.assertTrue(r["identical_before_limit"])
        self.assertFalse(r["identical_whole_run"])
        self.assertEqual(r["first_divergence_t_s"], 6.0)

    def test_divergence_before_the_limit_fails(self) -> None:
        a = self._tr([3, 6, 9], [b"a", b"b", b"c"])
        b = self._tr([3, 5, 9], [b"a", b"q", b"c"])
        r = rs.compare_draw_traces(a, b, 100.0)
        self.assertFalse(r["identical_before_limit"])
        self.assertEqual(r["first_divergence_t_s"], 2.0)


class OutputLocation(unittest.TestCase):
    def test_preserved_dirs_are_refused_by_path_component(self) -> None:
        self.assertTrue(rs.in_preserved_dir(rs.ROOT / "results"))
        self.assertTrue(rs.in_preserved_dir(rs.ROOT / "results" / "x"))
        self.assertTrue(rs.in_preserved_dir(rs.ROOT / "data" / "a" / "b"))
        self.assertFalse(rs.in_preserved_dir(rs.ROOT / rs.STUDY_OUT / "run"))
        self.assertFalse(rs.in_preserved_dir(rs.ROOT / "results_archive_like"))


class RunRecords(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def _classify(self, df, horizon: float = 20.0) -> dict:
        p = self.tmp / "x.parquet"
        df.to_parquet(p, index=False)
        return rs.classify_log(p, horizon, 4.0)

    def test_end_classes(self) -> None:
        self.assertEqual(self._classify(_log())["end_class"], "normal_end")
        r = self._classify(_log(trip_at=6))
        self.assertEqual((r["end_class"], r["trip_s"], r["last_time_s"], r["n_rows"]), ("protection_trip", 12.0, 20.0, 11))
        self.assertEqual(self._classify(_log(infeasible_at=5))["end_class"], "domain_exit")
        self.assertEqual(self._classify(_log(n=6))["end_class"], "execution_failure")
        self.assertEqual(self._classify(_log(nan_at=3))["end_class"], "numeric_failure")
        # a NaN after a trip lies outside the exposure interval
        self.assertEqual(self._classify(_log(trip_at=4, nan_at=8))["end_class"], "protection_trip")
        self.assertEqual(self._classify(_log().drop(columns=["meta/obs_held_steam_flow"]))["end_class"], "execution_failure")

    def test_engine_failure_mid_run_leaves_a_record(self) -> None:
        plan = rs.load_plan(PLAN_PATH)
        ov = rs.episode_overlays(plan, ROOT)["D2_tube_leak"]
        cfg, _ = rs.build_full_config(plan, ov)
        sha = rerun_runner.sha256_obj(cfg)

        def boom(cfg):
            raise FloatingPointError("solver step failed at t=5212.0 s")

        with mock.patch.object(rs, "run_engine_audited", boom):
            rs.worker(PLAN_PATH, "D2_tube_leak", self.tmp, sha)
        rec = json.loads((self.tmp / "D2_tube_leak.record.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["end_class"], "execution_failure")
        self.assertIn("solver step failed", rec["end_cause"])
        self.assertEqual(rec["n_rows"], 0)
        self.assertEqual(rec["engine_config_sha256"], sha)
        # the configuration and provenance were written before the run started
        self.assertTrue((self.tmp / "D2_tube_leak.engine_config.json").is_file())
        self.assertTrue((self.tmp / "D2_tube_leak.provenance.json").is_file())
        self.assertFalse((self.tmp / "D2_tube_leak.parquet").exists())

    def test_config_drift_after_registration_is_refused(self) -> None:
        rs.worker(PLAN_PATH, "D1_normal", self.tmp, "0" * 64)
        rec = json.loads((self.tmp / "D1_normal.record.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["end_class"], "execution_failure")
        self.assertIn("differs from the registered", rec["end_cause"])

    def test_resume_with_another_plan_is_refused(self) -> None:
        plan_copy = self.tmp / "plan.json"
        shutil.copy(PLAN_PATH, plan_copy)
        out = self.tmp / "run"
        out.mkdir()
        (out / "registry.json").write_text(json.dumps({"plan_sha256": "0" * 64, "episodes": {}}), encoding="utf-8")
        with mock.patch.object(rs, "ROOT", ROOT):
            with self.assertRaises(SystemExit):
                rs.run_all(plan_copy, out, ["D1"], label="t", jobs=1, rep={"episode_config_sha256": {}})


class FrozenConfigurationCheck(unittest.TestCase):
    """The 24 engine-configuration hashes built now must equal the 24 stored when the plan was frozen."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.v2 = rs.load_plan(PLAN_V2_PATH)
        cls.orig = rs.load_plan(PLAN_PATH)

    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    @staticmethod
    def _check(rep: dict, name: str) -> dict:
        return next(c for c in rep["checks"] if c["check"] == name)

    @unittest.skipUnless(IN_FROZEN_ENV, f"needs the frozen environment {FROZEN_ENV}; running {platform.python_version()}")
    def test_unchanged_plan_is_ready_and_frozen(self) -> None:
        rep = rs.readiness(self.v2, ROOT, require_frozen=True)
        self.assertTrue(rep["ready"], [c for c in rep["checks"] if not c["passed"]])
        self.assertTrue(rep["frozen"])
        self.assertTrue(self._check(rep, "frozen_episode_configs")["passed"])

    def test_original_plan_configurations_still_match_its_frozen_table(self) -> None:
        rep = rs.readiness(self.orig, ROOT)
        self.assertTrue(self._check(rep, "frozen_episode_configs")["passed"], self._check(rep, "frozen_episode_configs"))
        code_errs = [e for e in self._check(rep, "pins")["errors"] if e.startswith("code_sha256")]
        self.assertEqual(code_errs, ["code_sha256.code/reconstructed_study.py differs from the frozen pin"])

    def test_v2_keeps_the_scientific_settings_of_the_original(self) -> None:
        for k in ("settings", "blocks", "episodes_per_block", "per_block_from_preserved_record", "source_classes",
                  "not_used_as_inputs"):
            self.assertEqual(self.v2[k], self.orig[k], k)
        self.assertEqual(self.v2["pins"]["episode_config_sha256"], self.orig["pins"]["episode_config_sha256"])
        for rel in rs.PINNED_CODE:
            if rel != "code/reconstructed_study.py":
                self.assertEqual(self.v2["pins"]["code_sha256"][rel], self.orig["pins"]["code_sha256"][rel], rel)
        for k in ("engine_tree_sha256", "base_config_sha256", "inputs_sha256", "environment"):
            self.assertEqual(self.v2["pins"][k], self.orig["pins"][k], k)

    def _changed(self, edit) -> dict:
        p = deepcopy(self.v2)
        edit(p["settings"])
        return rs.readiness(p, ROOT, require_frozen=True)

    def test_controller_sensor_and_protection_changes_are_refused(self) -> None:
        edits = {
            "pressure_pi.kp 0.7 -> 0.9": lambda s: s["pressure_pi"]["value"].__setitem__("kp", 0.9),
            "drum_pressure noise_std doubled": lambda s: s["sensor_table"]["value"]["drum_pressure"].__setitem__(
                "noise_std", 2 * s["sensor_table"]["value"]["drum_pressure"]["noise_std"]),
            "alarm level_LL 0.55 -> 0.50": lambda s: s["pressure_level_protection_limits"]["value"]["alarm"].__setitem__(
                "level_LL", 0.50),
        }
        for name, edit in edits.items():
            with self.subTest(name):
                rep = self._changed(edit)
                self.assertFalse(rep["ready"])
                errs = self._check(rep, "frozen_episode_configs")["errors"]
                self.assertEqual(len([e for e in errs if "differs from the frozen pin" in e]), 24, errs[:3])

    def test_missing_extra_or_absent_frozen_entries_are_refused(self) -> None:
        now = dict(self.v2["pins"]["episode_config_sha256"])
        self.assertEqual(rs.episode_config_differences(now, now), [])
        fewer = {k: v for k, v in now.items() if k != "E8_tube_leak"}
        self.assertTrue(any("E8_tube_leak: built now but not in the frozen table" in e
                            for e in rs.episode_config_differences(fewer, now)))
        more = dict(now, X9_normal="0" * 64)
        self.assertTrue(any("X9_normal: in the frozen table but not built now" in e
                            for e in rs.episode_config_differences(more, now)))
        self.assertEqual(rs.episode_config_differences(None, now), ["the frozen plan holds no episode_config_sha256 table"])
        p = deepcopy(self.v2)
        del p["pins"]["episode_config_sha256"]["E8_tube_leak"]
        self.assertFalse(self._check(rs.readiness(p, ROOT), "frozen_episode_configs")["passed"])

    def test_run_refuses_a_changed_configuration_before_registering(self) -> None:
        p = deepcopy(self.v2)
        p["settings"]["pressure_pi"]["value"]["kp"] = 0.9
        plan_copy = self.tmp / "plan.json"
        plan_copy.write_text(json.dumps(p), encoding="utf-8")
        rep = rs.readiness(p, ROOT)  # unfrozen-style call: the run itself must still refuse
        out = self.tmp / "run"
        with mock.patch.object(rs.subprocess, "run", side_effect=AssertionError("engine must not start")):
            with self.assertRaises(SystemExit) as cm:
                rs.run_all(plan_copy, out, [b for b, _ in rs.EXPECTED_BLOCKS], label="t", jobs=1, rep=rep,
                           require_frozen=True)
        self.assertIn("differ from the frozen plan", str(cm.exception))
        self.assertFalse((out / "registry.json").exists())

    def test_run_refuses_an_unfrozen_plan_and_a_registry_with_other_hashes(self) -> None:
        p = deepcopy(self.v2)
        del p["pins"]
        plan_copy = self.tmp / "unfrozen.json"
        plan_copy.write_text(json.dumps(p), encoding="utf-8")
        with self.assertRaises(SystemExit):
            rs.run_all(plan_copy, self.tmp / "a", ["D1"], label="t", jobs=1, rep={"episode_config_sha256": {}},
                       require_frozen=True)
        plan_copy = self.tmp / "frozen.json"
        shutil.copy(PLAN_V2_PATH, plan_copy)
        frozen = self.v2["pins"]["episode_config_sha256"]
        out = self.tmp / "b"
        out.mkdir()
        eps = sorted(frozen)
        reg = {"plan_sha256": rs.sha256_file(plan_copy),
               "episodes": {ep: {"engine_config_sha256": ("0" * 64 if ep == "D1_normal" else frozen[ep])} for ep in eps}}
        (out / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
        with mock.patch.object(rs.subprocess, "run", side_effect=AssertionError("engine must not start")):
            with self.assertRaises(SystemExit) as cm:
                rs.run_all(plan_copy, out, [b for b, _ in rs.EXPECTED_BLOCKS], label="t", jobs=1,
                           rep={"episode_config_sha256": dict(frozen)}, require_frozen=True)
        self.assertIn("D1_normal", str(cm.exception))


class AnalysisInputCheck(unittest.TestCase):
    """code/reconstructed_report.py refuses to analyse inputs that do not match the run record."""

    def setUp(self) -> None:
        import reconstructed_report as rr

        self.rr = rr
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def _run_copy(self, with_logs: bool) -> Path:
        """Small files of the run copied; logs linked (when present) so they can be replaced one by one."""
        d = self.tmp / "recon24_20261213"
        d.mkdir()
        for f in RUN_DIR.iterdir():
            if f.is_file() and not f.name.endswith(self.rr.RAW_SUFFIXES):
                shutil.copy(f, d / f.name)
        if with_logs:
            for f in LOGS_DIR.iterdir():
                if f.name.endswith(self.rr.RAW_SUFFIXES):
                    (d / f.name).symlink_to(f.resolve())
        return d

    def test_another_plan_is_refused(self) -> None:
        errs = self.rr.verify_run_inputs(RUN_DIR, LOGS_DIR, PLAN_V2_PATH, rebuild_configs=False)
        self.assertTrue(any("differs from run_manifest.json plan_sha256" in e for e in errs), errs[:3])

    def test_disagreeing_configuration_hash_is_refused(self) -> None:
        d = self._run_copy(with_logs=False)
        reg = json.loads((d / "registry.json").read_text(encoding="utf-8"))
        reg["episodes"]["E3_tube_leak"]["engine_config_sha256"] = "0" * 64
        (d / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
        errs = self.rr.verify_run_inputs(d, d, PLAN_PATH, rebuild_configs=False)
        self.assertTrue(any(e.startswith("E3_tube_leak: engine-configuration hashes disagree") for e in errs), errs[:3])

    def test_episode_pointed_at_another_log_is_refused(self) -> None:
        d = self._run_copy(with_logs=False)
        man = json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))
        eps = {e["episode"]: e for e in man["episodes"]}
        eps["E1_tube_leak"]["log_file"] = eps["E1_normal"]["log_file"]
        (d / "run_manifest.json").write_text(json.dumps(man), encoding="utf-8")
        errs = self.rr.verify_run_inputs(d, d, PLAN_PATH, rebuild_configs=False)
        self.assertIn("E1_tube_leak: manifest episode list and record give different log files", errs)

    def test_episode_left_out_of_the_list_is_refused(self) -> None:
        d = self._run_copy(with_logs=False)
        man = json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))
        man["episodes"] = [e for e in man["episodes"] if e["episode"] != "E2_tube_leak"]
        (d / "run_manifest.json").write_text(json.dumps(man), encoding="utf-8")
        errs = self.rr.verify_run_inputs(d, d, PLAN_PATH, rebuild_configs=False)
        self.assertTrue(any(e.startswith("manifest episode list and records name different episodes") for e in errs),
                        errs[:3])

    def test_missing_log_is_refused_and_nothing_is_written(self) -> None:
        d = self._run_copy(with_logs=False)
        out = self.tmp / "out"
        with self.assertRaises(SystemExit) as cm:
            self.rr.main(["--run-id", d.name, "--runs-root", str(d.parent), "--plan", str(PLAN_PATH), "--out", str(out)])
        self.assertIn("not found", str(cm.exception))
        self.assertFalse(out.exists())

    def test_non_empty_output_directory_is_refused(self) -> None:
        out = self.tmp / "out"
        out.mkdir()
        (out / "x").write_text("x", encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            self.rr.main(["--run-id", RUN_DIR.name, "--runs-root", str(RUN_DIR.parent), "--out", str(out)])
        self.assertIn("non-empty", str(cm.exception))

    @unittest.skipUnless(HAVE_LOGS, f"per-run logs of recon24_20261213 not found in {LOGS_DIR}")
    def test_changed_log_is_refused(self) -> None:
        d = self._run_copy(with_logs=True)
        target = d / "E5_tube_leak.parquet"
        data = target.read_bytes()
        target.unlink()
        target.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        errs = self.rr.verify_run_inputs(d, d, PLAN_PATH, rebuild_configs=False)
        self.assertIn("E5_tube_leak.parquet: SHA-256 differs from the recorded value", errs)

    @unittest.skipUnless(HAVE_LOGS, f"per-run logs of recon24_20261213 not found in {LOGS_DIR}")
    def test_recorded_logs_reanalyse_to_the_published_tables(self) -> None:
        self.assertEqual(self.rr.verify_run_inputs(RUN_DIR, LOGS_DIR, PLAN_PATH), [])
        out = self.tmp / "reanalysis"
        self.rr.main(["--run-id", RUN_DIR.name, "--runs-root", str(RUN_DIR.parent), "--logs-dir", str(LOGS_DIR),
                      "--out", str(out)])
        for name in ("followup_blocks.csv", "followup_summary.csv", "followup_normal_alarms.csv",
                     "followup_normal_summary.csv", "report_detection_summary.csv", "report_paired_vs_C.csv",
                     "report_normal_alarms.csv", "report_per_block.csv", "report_run_outcomes.csv",
                     "report_command_diagnostics.csv", "followup_definitions.json"):
            with self.subTest(name):
                self.assertEqual((out / name).read_bytes(), (RUN_DIR / "analysis" / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
