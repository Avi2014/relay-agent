"""Exercise policy via the same transactional boundary as the HTTP API."""
import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import agent
import planner
from investigate import git
from server import Handler, ThreadingHTTPServer
from store import Store, Stale

DASH = "The collection dashboard is showing incorrect numbers."
PRODUCT = "We need AI to improve agent productivity."
CALL = "The system is not allowing agents to call customers after 7 PM. Please fix this."
DETAILS = """Users: collections agents
Problem: Manual summaries delay the next call.
Metric: Reduce median wrap time from 5 to 3 minutes in four weeks
Scope: Draft editable notes for human review
Dependency: Read-only CRM transcript and agent consent"""


class Cases(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.db = Store(temp.name)
        self.number = None

    def case(self):
        return next(c for c in self.db.list("Alex") if c["id"] == self.number)

    def act(self, action, text="", who="Alex", field=None):
        self.number = self.db.change(who, dict(id=self.number,
            revision=self.case()["revision"] if self.number else None,
            action=action, text=text, field=field))
        return self.case()

    def test_01_repair_and_verify(self):
        self.assertEqual(self.act("create", DASH)["pending"], "region")
        c = self.act("reply", "North")
        self.assertEqual(c["status"], "Review fix")
        r = c["review"]
        self.assertFalse(r["base"]["pass"])
        self.assertEqual((r["api"]["total"], r["api"]["ledger"]), (650, 500))
        self.assertTrue(r["ready"])
        self.assertEqual(sum(line.startswith("+QUERY") for line in r["diff"].splitlines()), 1)
        self.assertLess(len(r["diff"].splitlines()), 12)
        with self.assertRaises(PermissionError):
            self.act("merge")
        self.assertEqual(self.act("merge", who="Dev")["status"], "Validate")
        self.assertEqual(self.act("confirm", "North now agrees with ledger")["status"], "Closed")
        self.assertEqual(self.act("reopen", "Discrepancy returned")["status"], "Escalated")

    def test_02_gather_and_deliver(self):
        first = self.act("create", PRODUCT)
        self.assertEqual(first["facts"], {})
        self.assertIsNone(first["prd"])
        self.assertEqual(self.act("reply", "Not sure")["pending"], "problem")
        c = self.act("reply", DETAILS)
        self.assertIn("5 to 3", c["prd"]["Success metric"])
        self.assertEqual(c["tickets"], [])
        with self.assertRaises(PermissionError):
            self.act("approve", who="Dev")
        c = self.act("approve", who="Mira")
        self.assertEqual(c["tickets"][1]["status"], "Blocked")
        self.act("block", "Waiting on access", "Dev")
        self.act("complete", "Pilot checked", "Dev")
        self.assertEqual(self.case()["tickets"][1]["status"], "Open")
        self.assertEqual(self.act("complete", "Metric met", "Dev")["status"], "Validate")

    def test_post_call_work_is_not_a_dialer_failing(self):
        self.act("create", PRODUCT)
        c = self.act("reply", "Collections agents spend five minutes typing notes after every call.")
        self.assertEqual(c["pending"], "metric")
        self.assertEqual(c["label"], "Enhancement")
        self.assertNotIn("dialer", c)

    def test_discovery_survives_weak_quotes_and_final_model_fallback(self):
        self.db.use_model = True
        observation = ("Collections agents spend five minutes typing notes after every customer call. "
                       "This delays their next call and reduces the number of customers they can contact each day.")
        fields = ("Users: Collections agents handling customer calls\n\n"
                  "Scope: Generate editable AI-powered call summaries that agents must review and approve before saving.\n"
                  "Metric: Reduce median post-call documentation time from 5 minutes to 3 minutes within four weeks.\n"
                  "Dependency: Read-only access to existing CRM call transcripts with customer consent.")
        weak = dict(label="New feature", reason="Pilot", tool="product", question="",
                    facts={"scope": "AI", "users": "agent", "problem": "improve agent productivity"})
        partial = dict(weak, facts={"dependency": "This delays their next call"})
        with patch.object(planner, "provider", side_effect=[(weak, 280), (partial, 379), ValueError()]):
            self.assertEqual(self.act("create", PRODUCT)["pending"], "problem")
            c = self.act("reply", observation)
            self.assertNotIn("dependency", c["facts"])
            c = self.act("reply", fields)
        self.assertEqual(c["stats"][-1]["engine"], "Local retrieval")
        self.assertEqual(c["prd"]["Problem and impact"], observation)
        self.assertEqual(c["prd"]["Affected users"], "Collections agents handling customer calls")
        self.assertIn("read-only", c["prd"]["Acceptance criteria"][0])
        self.assertIn("consent", c["facts"]["dependency"])
        self.assertIn("editable", c["facts"]["scope"])
        self.assertEqual(c["tickets"], [])
        approved = self.act("approve", who="Mira")
        self.assertEqual(approved["tickets"][0]["details"], c["facts"]["scope"])
        with self.assertRaises(ValueError):
            agent.rebuild_unapproved(approved)

    def test_replay_preserves_original_draft_and_refuses_repeat(self):
        self.act("create", PRODUCT)
        c = self.act("reply", DETAILS)
        c["facts"]["scope"] = "AI"
        c["prd"]["Proposed scope"] = "AI"
        c["versions"][0]["prd"]["Proposed scope"] = "AI"
        first = json.dumps(c["versions"][0])
        agent.rebuild_unapproved(c)
        self.assertEqual(json.dumps(c["versions"][0]), first)
        self.assertEqual(c["prd"]["Proposed scope"], "Draft editable notes for human review")
        self.assertEqual(c["status"], "Approval needed")
        self.assertEqual(len(c["versions"]), 2)
        self.assertIsNone(c["approved"])
        self.assertFalse(c["tickets"])
        with self.assertRaises(ValueError):
            agent.rebuild_unapproved(c)

    def test_03_reclassify_policy(self):
        self.assertEqual(self.act("create", CALL)["label"], "Bug")
        c = self.act("reply", "North")
        self.assertEqual(c["label"], "Operations")
        self.assertEqual(c["status"], "Validate")
        self.assertFalse(c["dialer"]["allowed"])
        self.assertFalse(c["review"])

    def test_conflicting_policy_escalates(self):
        with patch.object(agent.service, "POLICIES", [{"status":"current"}, {"status":"current"}]):
            c = self.act("create", CALL + " North.")
            self.assertTrue(c["dialer"]["conflict"])
            self.assertEqual(c["status"], "Escalated")

    def test_config_and_unexplained_call(self):
        c = self.act("create", "Calls blocked at 6:30 PM in South")
        self.assertIn("configuration", c["reason"])
        self.assertEqual(c["status"], "Escalated")
        c = self.act("create", "North dialer blocked calls at 11 AM")
        self.assertEqual(c["label"], "Bug")
        self.assertEqual(c["status"], "Escalated")

    def test_04_versioned_conflict(self):
        self.act("create", PRODUCT)
        self.act("reply", DETAILS)
        first = self.act("approve", who="Mira")
        c = self.act("amend", "Publish without review", "Sam", "scope")
        self.assertEqual(c["status"], "Conflict")
        self.assertEqual(first["prd"], c["prd"])
        with self.assertRaises(PermissionError):
            self.act("accept", "My own idea", "Sam")
        with self.assertRaises(PermissionError):
            self.act("complete", "Ship", "Dev")
        c = self.act("accept", "Stakeholder requested a pilot", "Mira")
        self.assertEqual(c["versions"][0]["approved"], "Mira")
        self.assertEqual(c["versions"][0]["prd"], first["prd"])
        self.assertEqual(c["status"], "Approval needed")
        self.assertEqual(c["tickets"], [])
        self.assertEqual(len(c["versions"]), 2)

    def test_05_failure_restores_source(self):
        r = self.act("create", "South collection totals are incorrect.")["review"]
        self.assertEqual([x["pass"] for x in r["attempts"]], [False, False])
        self.assertIn("900 != 600", r["attempts"][0]["output"])
        self.assertIn("300 != 600", r["attempts"][1]["output"])
        self.assertEqual(git(self.db.root/r["repository"], "status", "--porcelain"), "")
        self.assertEqual(self.case()["status"], "Escalated")
        with self.assertRaises(PermissionError):
            self.act("merge", who="Dev")

    def test_duplicate_and_follow_up(self):
        parent = self.act("create", CALL)["id"]
        self.act("create", CALL)
        child = self.act("link")
        self.assertEqual(child["label"], "Duplicate")
        self.number = parent
        self.act("reply", "North")
        self.act("confirm", "Confirmed policy")
        self.db.tick()
        self.number = child["id"]
        self.assertEqual(self.case()["status"], "Validate")

    def test_audit_stale_and_recovery(self):
        with patch.dict(os.environ, RELAY_REMIND_SECONDS="0"):
            self.act("create", PRODUCT)
        self.db = Store(self.db.root)
        self.db.tick()
        self.assertEqual(self.case()["events"][-1]["kind"], "reminder")
        with self.assertRaises(Stale):
            self.db.change("Alex", dict(action="reply", id=self.number, revision=1, text="Late"))
        db = self.db.connect()
        self.addCleanup(db.close)
        logs = [json.loads(row[0]) for row in db.execute("SELECT entry FROM audit ORDER BY seq")]
        self.assertEqual(logs, self.case()["events"])

    def test_wrong_ai_and_untrusted_quote(self):
        self.db.use_model = True
        wrong = dict(label="New feature", reason="Guess", tool="product",
                     facts={"region":"north", "problem":"invented"}, question="Why?")
        with patch.object(planner, "provider", return_value=(wrong, 23)):
            c = self.act("create", CALL)
            self.assertEqual(c["route"], "dialer")
            self.assertNotIn("problem", c["facts"])
            self.assertEqual(c["stats"][0]["tokens"], 23)
            self.assertEqual(self.act("reply", "North")["label"], "Operations")

    def test_model_question_cannot_skip_gates_or_repeat(self):
        self.db.use_model = True
        suggestion = dict(label="Enhancement", reason="Improve an existing process", tool="product",
                          facts={}, missing="users", question="Which team needs help?")
        with patch.object(planner, "provider", return_value=(suggestion, 10)):
            c = self.act("create", PRODUCT)
            self.assertEqual(c["events"][-1]["text"], "Which team needs help?")
            c = self.act("reply", "Support agents")
            self.assertEqual(c["pending"], "problem")
            self.assertIsNone(c["prd"])

    def test_timeout_and_invalid_model(self):
        self.db.use_model = True
        with patch.object(planner, "provider", side_effect=[TimeoutError("SECRET"), ({"label":"merge"},1)]):
            for _ in range(2):
                c = self.act("create", PRODUCT)
                self.assertIn("warning", [e["kind"] for e in c["events"]])
                self.assertNotIn("SECRET", str(c))
                self.assertEqual(c["stats"][0]["engine"], "Local retrieval")

    def test_generic_bug_context_and_correction(self):
        self.act("create", "Login crashes on refresh")
        c = self.act("reply", "Actual: crash\nExpected: stay signed in\nContext: web home today")
        self.assertEqual(c["status"], "Escalated")
        c = self.act("correct", "New workflow needed", "Dev", "New feature")
        self.assertEqual(c["pending"], "problem")
        self.assertEqual(self.act("create", "Login crashes on refresh")["label"], "New feature")

    def test_data_mismatch_no_patch(self):
        c = self.act("create", DASH + "\nExpected: 800\nNorth")
        self.assertEqual(c["status"], "Escalated")
        self.assertIsNone(c["review"])

    def test_api_auth_and_data(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        srv.db = self.db
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = "http://127.0.0.1:" + str(srv.server_port)
        with self.assertRaises(HTTPError) as exc:
            urlopen(url+"/api/cases")
        self.assertEqual(exc.exception.code, 401)
        headers = {"Authorization": "Bearer " + self.db.keys["Alex"]}
        with urlopen(Request(url+"/sandbox/collections/north", headers=headers)) as res:
            self.assertEqual(json.load(res)["total"], 650)
