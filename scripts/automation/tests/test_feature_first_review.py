import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/automation"))
from engine import SafetyError
from maintenance_activation import FEATURE_FIRST_TASKS, assert_feature_first_grants


class FeatureFirstReviewTests(unittest.TestCase):
    def setUp(self):
        tasks = json.loads((ROOT / "docs/automation/TASK_QUEUE.json").read_text())["tasks"]
        self.tasks = {task["id"]: task for task in tasks if task["id"] in FEATURE_FIRST_TASKS}
        self.engine = type("EngineStub", (), {"owner_root": ROOT, "queue": lambda _self: {"tasks": list(self.tasks.values())}})()
        self.before = {"parentGrants": [{"taskId": "OLD", "fingerprint": "a" * 64, "development": None}]}
        self.after = {"parentGrants": [
            *self.before["parentGrants"],
            *[{"taskId": task_id, "fingerprint": "b" * 64, "development": self.tasks[task_id].get("development")} for task_id in FEATURE_FIRST_TASKS],
        ]}

    def test_exact_addition_is_reviewable(self):
        assert_feature_first_grants(self.engine, self.before, self.after)

    def test_prior_grant_change_is_rejected(self):
        changed = copy.deepcopy(self.after)
        changed["parentGrants"][0]["fingerprint"] = "c" * 64
        with self.assertRaises(SafetyError):
            assert_feature_first_grants(self.engine, self.before, changed)

    def test_extra_task_is_rejected(self):
        changed = copy.deepcopy(self.after)
        changed["parentGrants"].append({"taskId": "UNREVIEWED", "fingerprint": "d" * 64})
        with self.assertRaises(SafetyError):
            assert_feature_first_grants(self.engine, self.before, changed)

    def test_dataset_grant_is_rejected(self):
        self.tasks[FEATURE_FIRST_TASKS[0]]["development"]["datasets"].append({"path": "data/private", "sha256": "e" * 64})
        with self.assertRaises(SafetyError):
            assert_feature_first_grants(self.engine, self.before, self.after)

    def test_trusted_acceptance_cannot_be_executable(self):
        self.tasks[FEATURE_FIRST_TASKS[-1]]["status"] = "ready"
        with self.assertRaises(SafetyError):
            assert_feature_first_grants(self.engine, self.before, self.after)


if __name__ == "__main__":
    unittest.main()
