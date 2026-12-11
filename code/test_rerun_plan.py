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


if __name__ == "__main__":
    unittest.main()
