"""Credential-free transport, evaluation and intent checks."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError

import evaluate
import planner as p


class LiveChecks(unittest.TestCase):
    def setUp(self):
        self.key_patch = patch.object(p, "_session_key", None)
        self.key_patch.start()
        self.addCleanup(self.key_patch.stop)

    def test_key_prompt_does_not_export_or_print_the_key(self):
        reply = {"label": "New feature", "reason": "Add export", "tool": "product",
                 "facts": {}, "question": "Who uses the report?", "missing": "users"}
        response = {"candidates": [{"content": {"parts": [{"text": json.dumps(reply)}]}}],
                    "usageMetadata": {"totalTokenCount": 29}}
        output = io.StringIO()
        with patch.dict(os.environ), patch("getpass.getpass", return_value="synthetic-key"), \
                patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(response).encode())) as call, \
                redirect_stdout(output):
            os.environ.pop("GEMINI_API_KEY", None)
            p.prompt_key()
            p.verify_live()
            self.assertNotIn("GEMINI_API_KEY", os.environ)
            request = call.call_args.args[0]
            self.assertEqual(request.get_header("X-goog-api-key"), "synthetic-key")
            self.assertNotIn("synthetic-key", request.full_url + str(request.data) + output.getvalue())
            self.assertIn("29", output.getvalue())

    def test_empty_key_stops_before_network(self):
        with patch("getpass.getpass", return_value=" "), patch("urllib.request.urlopen") as call:
            with self.assertRaises(SystemExit):
                p.prompt_key()
            call.assert_not_called()

    def test_invalid_key_cannot_pass_live_check(self):
        failure = HTTPError("local", 403, "private details", {}, None)
        with patch.object(p, "provider", side_effect=failure):
            with self.assertRaises(SystemExit) as error:
                p.verify_live()
            self.assertIn("HTTP 403", str(error.exception))
            self.assertNotIn("private details", str(error.exception))

    def test_fallback_not_counted_as_provider_accuracy(self):
        wrong = dict(label="Operations", reason="Misread", facts={}, question="", tool="clarify")
        with patch.object(p, "provider", side_effect=[(wrong, 11), TimeoutError()]):
            result = evaluate.evaluate(True, [("Add a new tool", p.NEW), ("Improve search", p.ENH)])
        self.assertEqual(result["fallback_count"], 1)
        self.assertEqual(result["provider_rows"], 1)
        self.assertEqual(result["provider_accuracy"], 0)
        self.assertEqual(result["accuracy"], .5)

    def test_totals_export_does_not_start_a_repair(self):
        decision = p.plan(["Add an option to export collection totals"], {}, [], [], False)
        self.assertEqual(decision["tool"], "product")
        self.assertEqual(decision["label"], p.NEW)
