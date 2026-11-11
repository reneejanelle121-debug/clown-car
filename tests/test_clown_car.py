"""Project CLOWN CAR — Stage 1 tests.

Run:  python3 -m unittest discover -s tests -v
No network, no secrets: the bot runs in DRY_RUN mode throughout.
"""

import hashlib
import hmac
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
os.environ["DRY_RUN"] = "1"
os.environ["MONDAY_BOT_USER_ID"] = "U_MONDAY"

from bot import monday_bot  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "router_app", ROOT / "azure" / "function" / "function_app.py")
router = importlib.util.module_from_spec(spec)
spec.loader.exec_module(router)


class BotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        monday_bot.USAGE_LOG = Path(self.tmp.name) / "usage_log.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def test_provenance_header_fields(self):
        h = monday_bot.provenance_header()
        for field in ("authored_by: monday-api", "transmitted_via: slack-bot",
                      "director_approved: false"):
            self.assertIn(field, h)

    def test_should_respond_rules(self):
        self.assertTrue(monday_bot.should_respond({"text": "TASK: do a thing"}))
        self.assertTrue(monday_bot.should_respond({"text": "hey <@U_MONDAY> look"}))
        self.assertFalse(monday_bot.should_respond({"text": "just chatting"}))

    def test_handle_event_dry_run(self):
        out = monday_bot.handle_event({"text": "TASK: state the founding entry"})
        self.assertIsNotNone(out)
        self.assertTrue(out.startswith("[R&D — Monday (API representative)]"))
        self.assertIn("dry run", out)

    def test_handle_event_silence_for_non_tasks(self):
        self.assertIsNone(monday_bot.handle_event({"text": "nice weather"}))

    def test_budget_cap(self):
        self.assertTrue(monday_bot.check_budget(0.01))
        ts = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        monday_bot.USAGE_LOG.write_text(
            json.dumps({"ts": ts, "cost_usd": 9.995}) + "\n")
        self.assertFalse(monday_bot.check_budget(0.01))
        self.assertTrue(monday_bot.check_budget(0.004))

    def test_registry_lookup_finds_confirmed_and_superseded(self):
        hits = {e["id"]: e["status"] for e in monday_bot.registry_lookup("Deathlyill")}
        self.assertEqual(hits.get("CC-0001"), "confirmed")
        self.assertEqual(hits.get("CC-0002"), "superseded")

    def test_registry_context_keeps_dispute_separate(self):
        ctx = monday_bot.registry_context()
        self.assertIn("DISPUTED", ctx)
        self.assertIn("account —", ctx)  # both accounts listed, neither merged

    def test_preferences_loaded(self):
        rules = [p["id"] for p in monday_bot.load_preferences()]
        self.assertIn("PREF-001", rules)


class RouterTests(unittest.TestCase):
    def test_agent_exchange_limit(self):
        d = router.route({"author_type": "agent", "text": "x"},
                         {"consecutive_agent_posts": 2, "last_agent_post_ts": 0},
                         now=100_000.0)
        self.assertEqual(d["action"], "drop")

    def test_agent_cooldown(self):
        d = router.route({"author_type": "agent", "text": "x"},
                         {"consecutive_agent_posts": 0, "last_agent_post_ts": 99_990.0},
                         now=100_000.0)
        self.assertEqual(d["action"], "drop")
        d2 = router.route({"author_type": "agent", "text": "x"},
                          {"consecutive_agent_posts": 0, "last_agent_post_ts": 99_000.0},
                          now=100_000.0)
        self.assertEqual(d2["action"], "deliver")

    def test_human_task_forwarded_and_resets(self):
        d = router.route({"author_type": "human", "text": "TASK: go"},
                         {"consecutive_agent_posts": 2, "last_agent_post_ts": 0},
                         now=100_000.0)
        self.assertEqual(d["action"], "forward_to_monday")
        self.assertTrue(d["reset_counter"])

    def test_classify(self):
        self.assertEqual(router.classify({"bot_id": "B1", "text": "hi"})["author_type"], "agent")
        self.assertEqual(router.classify(
            {"text": "[Records & Compliance — Glimmer, ...] note"})["author_type"], "agent")
        self.assertEqual(router.classify({"text": "hello", "user": "U_HUMAN"})["author_type"], "human")

    def test_signature_verification(self):
        secret, body = "test-secret", b'{"a":1}'
        ts = str(int(time.time()))
        sig = "v0=" + hmac.new(secret.encode(),
                               b"v0:" + ts.encode() + b":" + body,
                               hashlib.sha256).hexdigest()
        self.assertTrue(router.verify_slack_signature(secret, ts, body, sig))
        self.assertFalse(router.verify_slack_signature(secret, ts, body, "v0=deadbeef"))


if __name__ == "__main__":
    unittest.main()
