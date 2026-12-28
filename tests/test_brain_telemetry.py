import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request

from brain_api import BrainAPIServer
from brain_telemetry import BrainTelemetry


class TestBrainTelemetryAndAPI(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "adaptive_tuning.db")
        self.brain = BrainTelemetry(db_path=self.db_path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_seed_rules_and_goal_state(self):
        ov = self.brain.get_overview()
        self.assertEqual(ov["summary"]["total_rules"], 6)
        self.assertEqual(ov["summary"]["pinned_rules"], 0)
        self.assertEqual(ov["goal_state"]["id"], 1)
        self.assertEqual(ov["goal_state"]["posture_mode"], "BALANCED")
        self.assertIn("Auto-Clip", ov["rules_by_category"])
        self.assertIn("Broadcast", ov["rules_by_category"])

    def test_pinned_rule_skips_update_and_clamps_confidence(self):
        # Unpinned update succeeds and clamps high confidence to 0.99
        self.brain.record_learning_event(
            trigger_type="USER_CORRECTION",
            category="Auto-Clip",
            rule_key="autoclip.trigger_offset",
            observation="Raised offset",
            lesson_learned="Reduce false positives",
            new_value="0.40",
            confidence_delta=5.0,
            impact_delta=1.0,
        )
        ov = self.brain.get_overview()
        rule = next(r for r in ov["learned_rules"] if r["rule_key"] == "autoclip.trigger_offset")
        self.assertEqual(rule["current_value"], "0.40")
        self.assertEqual(rule["confidence_score"], 0.99)

        # Pin the rule, then attempt another update -> must skip value change
        self.brain.toggle_pin("autoclip.trigger_offset")
        ev = self.brain.record_learning_event(
            trigger_type="USER_CORRECTION",
            category="Auto-Clip",
            rule_key="autoclip.trigger_offset",
            observation="Tried lowering offset while pinned",
            lesson_learned="Should be skipped",
            new_value="0.15",
        )
        self.assertIn("(Skipped rule update: Pinned by user)", ev["action_taken"])
        ov2 = self.brain.get_overview()
        rule2 = next(r for r in ov2["learned_rules"] if r["rule_key"] == "autoclip.trigger_offset")
        self.assertEqual(rule2["current_value"], "0.40")
        self.assertEqual(rule2["is_pinned"], 1)

    def test_feedback_diff_outcome_metric_and_reset(self):
        events = self.brain.process_feedback_diff(
            item_id="clip_42",
            feedback_type="USER_CORRECTION",
            before_data={"manual_threshold": 0.75},
            after_data={"manual_threshold": 0.82},
            reason="Too many quiet triggers",
            category="Auto-Clip",
        )
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["new_value"], "0.82")

        self.brain.process_outcome_metric(
            rule_key="autoclip.manual_threshold",
            metric_name="accepted_clips_pct",
            delta=12.5,
            success=True,
        )
        ov = self.brain.get_overview()
        self.assertEqual(ov["goal_state"]["current_value"], 12.5)

        reset_rule = self.brain.reset_rule("autoclip.manual_threshold")
        self.assertEqual(reset_rule["current_value"], "0.75")
        self.assertEqual(reset_rule["confidence_score"], 0.5)
        ov2 = self.brain.get_overview(trigger_filter="USER_OVERRIDE")
        self.assertEqual(len(ov2["learning_events"]), 1)

    def test_rest_api_endpoints_and_auth(self):
        srv = BrainAPIServer(self.brain, host="127.0.0.1", port=0, auth_token="secret-tok")
        port = srv.start()
        try:
            base = f"http://127.0.0.1:{port}"
            # Unauthorized rejected with 401
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"{base}/api/brain/overview", timeout=5)
            self.assertEqual(ctx.exception.code, 401)

            headers = {"Authorization": "Bearer secret-tok", "Content-Type": "application/json"}

            # GET /api/brain/overview
            req = urllib.request.Request(f"{base}/api/brain/overview", headers=headers)
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data["ok"])
            self.assertEqual(data["summary"]["total_rules"], 6)

            # POST /api/brain/learn
            body = json.dumps({
                "item_id": "test_item",
                "feedback_type": "USER_CORRECTION",
                "before": {"cooldown_duration_sec": 60},
                "after": {"cooldown_duration_sec": 45},
                "reason": "Faster highlights during boss fights",
            }).encode("utf-8")
            req = urllib.request.Request(f"{base}/api/brain/learn", data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=5) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(res["ok"])
            self.assertEqual(res["events"][0]["new_value"], "45")

            # POST /api/brain/rules/{rule_key}/pin
            req = urllib.request.Request(
                f"{base}/api/brain/rules/autoclip.cooldown_duration_sec/pin",
                data=b"{}",
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                pin_res = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(pin_res["rule"]["is_pinned"], 1)

            # POST /api/brain/rules/{rule_key}/reset
            req = urllib.request.Request(
                f"{base}/api/brain/rules/autoclip.cooldown_duration_sec/reset",
                data=b"{}",
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                rst_res = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(rst_res["rule"]["current_value"], "60")
            self.assertEqual(rst_res["rule"]["confidence_score"], 0.5)
        finally:
            srv.stop()


if __name__ == "__main__":
    unittest.main()
