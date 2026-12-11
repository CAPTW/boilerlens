"""Tests for the rerun readiness entrypoint (code/rerun_study.py)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rerun_study  # noqa: E402
from _common import resolve_repo_root  # noqa: E402

ROOT = resolve_repo_root()
PLAN = ROOT / "rerun" / "rerun_plan.json"


class RerunPlanTests(unittest.TestCase):
    def test_plan_is_not_ready_while_settings_are_missing(self) -> None:
        plan = rerun_study.load_plan(PLAN)
        rep = rerun_study.readiness(plan, ROOT)
        self.assertFalse(rep["rerun_ready"])
        self.assertEqual(rep["readiness_label"], "미완료")
        self.assertIn("exogenous_stream_ids", rep["settings_by_status"]["missing"])
        self.assertEqual(rep["n_episodes_in_metadata"], 24)

    def test_confirmed_value_requires_a_source(self) -> None:
        plan = json.loads(PLAN.read_text(encoding="utf-8"))
        plan["settings"]["dt_s"]["source"] = ""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "plan.json"
            p.write_text(json.dumps(plan), encoding="utf-8")
            with self.assertRaises(ValueError):
                rerun_study.load_plan(p)

    def test_overlays_cover_all_episodes_and_share_streams_within_block(self) -> None:
        plan = rerun_study.load_plan(PLAN)
        ov = rerun_study.overlays(plan, ROOT)
        self.assertEqual(len(ov), 24)
        by_block: dict[str, list[dict]] = {}
        for item in ov.values():
            by_block.setdefault(item["block"], []).append(item)
            self.assertIn("not an exact reproduction", item["label"])
        for block, items in by_block.items():
            self.assertEqual(len(items), 2, block)
            self.assertEqual(items[0]["episode_settings"]["exogenous_streams"], items[1]["episode_settings"]["exogenous_streams"])
            seeds = {i["episode_settings"]["plant_seed"]["value"] for i in items}
            self.assertEqual(len(seeds), 1, f"normal and leak branch of {block} should share the plant seed")


def _synthetic_root(td: Path) -> tuple[Path, dict]:
    """A complete, consistent synthetic plan + repository tree that must pass."""
    import hashlib
    import shutil
    import zipfile

    root = td / "repo"
    (root / "data").mkdir(parents=True)
    shutil.copy(ROOT / "data" / "episode_metadata.csv", root / "data" / "episode_metadata.csv")
    shutil.copy(ROOT / "data" / "block_design.json", root / "data" / "block_design.json")
    (root / "docs").mkdir()
    (root / "docs" / "source.md").write_text("synthetic source document\n", encoding="utf-8")
    (root / "private_inputs").mkdir()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    blocks = sorted({b["block"] for b in json.loads((root / "data" / "block_design.json").read_text())["blocks"]})
    for name, item in plan["settings"].items():
        item["status"] = "confirmed"
        item["source"] = "docs/source.md"
        if item.get("value") is None:
            item["value"] = "synthetic"
    tape = root / "docs" / "load.csv"
    tape.write_text("t,u\n0,0.5\n", encoding="utf-8")
    h = hashlib.sha256(tape.read_bytes()).hexdigest()
    plan["settings"]["pressure_level_protection_limits"]["value"] = {
        "alarm": {"level_LL": 0.6, "level_HH": 1.0, "pressure_H": 8.5}, "trip": {"level_LLL": 0.5, "pressure_H": 9.0}}
    plan["settings"]["exogenous_stream_ids"]["value"] = {b: {"load": f"L{b}", "sensor": f"S{b}", "fault": f"F{b}"} for b in blocks}
    plan["settings"]["load_realization"]["value"] = {b: {"path": "docs/load.csv", "sha256": h} for b in blocks}
    plan["settings"]["study_engine_patches"]["value"] = [{"path": "docs/source.md", "sha256": "0" * 64}]
    for entry in plan["required_original_files"]:
        z = root / entry["path"]
        with zipfile.ZipFile(z, "w") as zf:
            for m in entry["required_members"]:
                zf.writestr(m + ("x.txt" if m.endswith("/") else ""), "content")
        entry["sha256"] = hashlib.sha256(z.read_bytes()).hexdigest()
    return root, plan


class ReadinessFailureCases(unittest.TestCase):
    """The executable check must fail on incomplete or inconsistent inputs."""

    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root, self.plan = _synthetic_root(Path(self._td.name))

    def tearDown(self) -> None:
        self._td.cleanup()

    def _fails(self, needle: str) -> list[str]:
        exe = rerun_study.executable_check(self.plan, self.root)
        self.assertFalse(exe["passed"])
        self.assertTrue(any(needle in f for f in exe["failures"]), exe["failures"])
        return exe["failures"]

    def test_complete_synthetic_plan_passes(self) -> None:
        exe = rerun_study.executable_check(self.plan, self.root)
        self.assertTrue(exe["passed"], exe["failures"])
        rep = rerun_study.readiness(self.plan, self.root)
        self.assertTrue(rep["rerun_ready"])
        self.assertIn("does not by itself make the run an exact reproduction", rep["note"])

    def test_document_list_alone_is_not_executable(self) -> None:
        self.plan["settings"]["load_realization"]["value"] = None
        self.assertTrue(rerun_study.document_check(self.plan)["all_confirmed_or_documented"])
        self._fails("load_realization")

    def test_empty_archive_fails(self) -> None:
        (self.root / self.plan["required_original_files"][0]["path"]).write_bytes(b"")
        self._fails("empty file")

    def test_archive_without_required_member_fails(self) -> None:
        import hashlib
        import zipfile
        entry = self.plan["required_original_files"][1]
        z = self.root / entry["path"]
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("readme.txt", "x")
        entry["sha256"] = hashlib.sha256(z.read_bytes()).hexdigest()
        self._fails("member data/block_design.json missing")

    def test_hash_not_recorded_or_mismatch_fails(self) -> None:
        self.plan["required_original_files"][0]["sha256"] = None
        self._fails("sha256 not recorded")
        self.plan["required_original_files"][0]["sha256"] = "f" * 64
        self._fails("sha256 mismatch")

    def test_not_a_zip_fails(self) -> None:
        (self.root / self.plan["required_original_files"][0]["path"]).write_text("not a zip", encoding="utf-8")
        self._fails("not a ZIP archive")

    def test_null_value_with_confirmed_status_fails(self) -> None:
        self.plan["settings"]["dt_s"]["value"] = None
        self._fails("setting dt_s: value is null")

    def test_nonexistent_source_fails(self) -> None:
        self.plan["settings"]["horizon_s"]["source"] = "docs/does_not_exist.md"
        self._fails("setting horizon_s: source does not name a document")

    def test_wrong_format_and_range_fail(self) -> None:
        self.plan["settings"]["pressure_level_protection_limits"]["value"] = {"alarm": {"level_LL": "low"}, "trip": {"level_LLL": 7.0}}
        fails = self._fails("not a finite number")
        self.assertTrue(any("outside the 0-1.5 m drum range" in f for f in fails))
        self.plan["settings"]["exogenous_stream_ids"]["value"] = {"D1": {"load": "", "sensor": "s", "fault": "f"}}
        self._fails("exogenous_stream_ids: D1.load: missing or empty")

    def test_metadata_inconsistent_with_block_design_fails(self) -> None:
        p = self.root / "data" / "block_design.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["blocks"][0]["plant_seed"] += 1
        p.write_text(json.dumps(d), encoding="utf-8")
        self._fails("plant_seed differs")

    def test_metadata_inconsistent_with_plan_fails(self) -> None:
        self.plan["settings"]["horizon_s"]["value"] = 3600.0
        self._fails("differs from plan")

    def test_assumed_status_fails(self) -> None:
        self.plan["settings"]["sensor_sample_period_s"]["status"] = "assumed"
        self._fails("status assumed")


class PrivateInputsNotPublished(unittest.TestCase):
    def test_private_inputs_and_rerun_outputs_are_ignored(self) -> None:
        lines = [l.strip() for l in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()]
        self.assertIn("private_inputs/", lines)
        self.assertIn("rerun_outputs/", lines)

    def test_current_plan_records_materials_not_obtained(self) -> None:
        rep = rerun_study.readiness(rerun_study.load_plan(PLAN), ROOT)
        self.assertFalse(rep["executable_check"]["passed"])
        self.assertIn("not obtained", rep["original_materials_status"])
        self.assertIn("reconstructed-configuration new experiment", rep["reproduction_class"])


if __name__ == "__main__":
    unittest.main()
