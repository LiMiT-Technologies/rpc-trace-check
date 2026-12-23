import json
import unittest
from rpc_trace import analyze


def row(sender, ms, **kwargs):
    return json.dumps({"from": sender, "ms": ms, "message": {"jsonrpc": "2.0", **kwargs}})


def rules(events):
    return [x["rule"] for x in analyze(events)["findings"]]


class TestTrace(unittest.TestCase):
    def test_bidirectional(self):
        events = [row("server", 1, method="ping", id=1), row("client", 2, method="ping", id=1),
                  row("client", 3, result=None, id=1), row("server", 7, id=1, result={})]
        self.assertEqual(rules(events), [])
        self.assertEqual(analyze(events)["p95_ms"], 5)

    def test_notification(self):
        self.assertFalse(rules([row("client", 1, method="ready")]))

    def test_types(self):
        events = [row("client", 1, method="a", id="1"), row("server", 2, id=1, result=0)]
        self.assertEqual(rules(events), ["missing-reply", "unmatched-reply"])

    def test_duplicate(self):
        item = row("client", 0, id=0, method="demo")
        self.assertEqual(rules([item, item]), ["missing-reply", "duplicate-pending-id"])

    def test_error(self):
        events = [row("client", 0, method="private", id="secret"),
                  row("server", 4, id="secret", error={"message":"sensitive","code":-1})]
        result = analyze(events)
        self.assertEqual(result["counts"]["errors"], 1)
        self.assertEqual(result["findings"], [])
        for token in ("private", "secret", "sensitive"):
            self.assertNotIn(token, json.dumps(result))

    def test_timing(self):
        a = row("client", 10, id=1, method="demo")
        self.assertEqual(rules([a, row("server", 1011, id=1, result=1)]), ["slow-reply"])
        self.assertEqual(rules([a, row("server", 9, id=1, result=1)]), ["time-reversed"])

    def test_invalid(self):
        for event, expected in [
            ("{}", "invalid-envelope"), ("{", "invalid-json"),
            ('{"x":1,"x":2}', "invalid-json"),
            (row("client", 0, id=True, method="x"), "unsupported-id"),
            (row("server", 1, id=1, result=1, error={}), "invalid-response"),
            (row("server", 1, id=1, error={}), "invalid-error"),
            (row("client", 1, method=5), "invalid-request"),
        ]:
            with self.subTest(expected):
                self.assertEqual(rules([event]), [expected])
