import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from mock_specstream import Mock  # noqa: E402

import remote  # noqa: E402


def batch(mode, *calls):
    return {"requestId": "r1", "caller": "//bigquery.googleapis.com/projects/p/jobs/j", "sessionUser": "a@b.c",
            "userDefinedContext": {"mode": mode}, "calls": [list(c) for c in calls]}


class RemoteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock = Mock().__enter__()
        os.environ["SPECSTREAM_API_BASE"] = cls.mock.base
        os.environ["SPECSTREAM_API_KEY"] = "test-key"

    @classmethod
    def tearDownClass(cls):
        cls.mock.__exit__(None, None, None)

    def setUp(self):
        self.mock.calls.clear()

    def test_search_replies_in_order(self):
        status, body = remote.handle(batch("search", ["acme careers", 2], [None, 3], ["nothing here", 5], ["acme careers", 2]))
        self.assertEqual(status, 200)
        replies = body["replies"]
        self.assertEqual(len(replies), 4)
        self.assertEqual([s["rank"] for s in replies[0]["sources"]], [1, 2])
        self.assertIsNone(replies[1])
        self.assertEqual(replies[2], {"sources": [], "price_usd": 0})
        self.assertEqual(replies[3], replies[0])
        self.assertEqual(len(self.mock.calls), 2, "a repeated call in a batch is sent once, a NULL not at all")
        self.assertEqual(self.mock.calls[0]["body"]["speed"], "fast")
        json.dumps(body)

    def test_nullable_source_fields(self):
        status, body = remote.handle(batch("search", ["nulls in fields"]))
        self.assertEqual(body["replies"][0]["sources"][0], {"rank": 1, "url": "https://example.org/a", "title": "", "site": "", "snippet": "", "published": None})

    def test_answer(self):
        status, body = remote.handle(batch("answer", ["answer: units sold"], ["nothing found"]))
        self.assertEqual(body["replies"][0]["value"], "42 units")
        self.assertEqual(body["replies"][0]["page"], "https://example.com/1")
        self.assertIsNone(body["replies"][1]["value"])
        self.assertEqual(self.mock.calls[0]["body"]["speed"], "default")

    def test_extract(self):
        status, body = remote.handle(batch("extract", ["https://example.com/a", "pricing"], ["https://blocked.example/x", None]))
        ok, blocked = body["replies"]
        self.assertEqual(ok["status"], "ok")
        self.assertIn("Main text", ok["text"])
        self.assertEqual(blocked["status"], "blocked")
        self.assertIsNone(blocked["text"])
        sent = {c["body"]["urls"][0]: c["body"] for c in self.mock.calls}
        self.assertEqual(sent["https://example.com/a"]["query"], "pricing")
        self.assertNotIn("query", sent["https://blocked.example/x"])

    def test_busy_once_then_ok(self):
        status, body = remote.handle(batch("search", ["busy right now"]))
        self.assertEqual(status, 200)
        self.assertEqual(len(self.mock.calls), 2)

    def test_bad_key_is_not_retried_by_bigquery(self):
        os.environ["SPECSTREAM_API_KEY"] = "bad-key"
        try:
            status, body = remote.handle(batch("search", ["x"]))
        finally:
            os.environ["SPECSTREAM_API_KEY"] = "test-key"
        self.assertEqual(status, 400)
        self.assertIn("invalid_token", body["errorMessage"])

    def test_bad_requests(self):
        self.assertEqual(remote.handle(None)[0], 400)
        self.assertEqual(remote.handle(batch("translate", ["x"]))[0], 400)

    def test_functions_framework_entry_point(self):
        try:
            import functions_framework
        except ImportError:
            self.skipTest("pip install -r requirements.txt to test the Cloud Run entry point")
        app = functions_framework.create_app("specstream", str(HERE.parent / "main.py"))
        reply = app.test_client().post("/", json=batch("search", ["acme", 1]))
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.get_json()["replies"][0]["sources"][0]["url"], "https://example.com/1")


if __name__ == "__main__":
    unittest.main()
