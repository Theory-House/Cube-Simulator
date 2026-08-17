"""The bridge, exercised over a real socket on loopback.

Starting an actual server rather than poking the handler directly is the point: the
things most likely to break here are HTTP-level -- status codes, the Content-Type
gate, keep-alive framing -- and none of those show up if you call methods.
"""

from __future__ import annotations

import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from blackbox_bridge.server import Bridge, Handler

CUBE = "rubiks-cube-simulator"


class BridgeTestCase(unittest.TestCase):
    """One server for the whole class; it holds no per-request state."""

    server: ThreadingHTTPServer
    thread: threading.Thread
    port: int

    @classmethod
    def setUpClass(cls) -> None:
        bridge = Bridge.load()
        handler = type("BoundHandler", (Handler,), {"bridge": bridge, "quiet": True})
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.server.daemon_threads = True
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(self, method, path, *, body=None, content_type="application/json"):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            headers = {}
            payload = None
            if body is not None:
                payload = json.dumps(body).encode("utf-8")
                if content_type:
                    headers["Content-Type"] = content_type
            connection.request(method, path, body=payload, headers=headers)
            response = connection.getresponse()
            raw = response.read().decode("utf-8")
        finally:
            connection.close()

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {"_raw": raw}
        return response.status, response.headers, parsed

    def call(self, box, action, **payload):
        return self.request("POST", f"/api/blackboxes/{box}/actions/{action}", body=payload)


class Health(BridgeTestCase):
    def test_reports_what_it_loaded(self):
        status, _, payload = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertGreaterEqual(payload["blackboxes"], 2)
        self.assertEqual(payload["failures"], 0)


class Catalogue(BridgeTestCase):
    def test_lists_boxes_with_their_actions(self):
        status, _, payload = self.request("GET", "/api/blackboxes")
        self.assertEqual(status, 200)
        ids = [box["id"] for box in payload["blackboxes"]]
        self.assertIn(CUBE, ids)
        self.assertIn("graph-simulator", ids)

    def test_skips_underscore_folders(self):
        _, _, payload = self.request("GET", "/api/blackboxes")
        self.assertNotIn("template", [box["id"] for box in payload["blackboxes"]])

    def test_describes_each_parameter_well_enough_to_build_a_form(self):
        _, _, payload = self.request("GET", "/api/blackboxes")
        cube = next(box for box in payload["blackboxes"] if box["id"] == CUBE)
        scramble = next(action for action in cube["actions"] if action["name"] == "scramble")

        moves = next(param for param in scramble["params"] if param["name"] == "moves")
        self.assertEqual(moves["type"], "int")
        self.assertEqual(moves["default"], 20)
        self.assertFalse(moves["positional"])
        self.assertFalse(moves["required"])

        seed = next(param for param in scramble["params"] if param["name"] == "seed")
        self.assertTrue(seed["optional"])
        self.assertIsNone(seed["default"])

    def test_marks_variadic_positionals(self):
        _, _, payload = self.request("GET", "/api/blackboxes")
        cube = next(box for box in payload["blackboxes"] if box["id"] == CUBE)
        apply_action = next(a for a in cube["actions"] if a["name"] == "apply")
        algorithm = apply_action["params"][0]
        self.assertTrue(algorithm["positional"])
        self.assertTrue(algorithm["variadic"])

    def test_sends_no_cors_headers(self):
        # A random web page must not be able to read from this server.
        _, headers, _ = self.request("GET", "/api/blackboxes")
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))


class CallingActions(BridgeTestCase):
    def test_returns_both_data_and_text(self):
        status, _, payload = self.call(CUBE, "show")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["state"], "U" * 9 + "R" * 9 + "F" * 9 + "D" * 9 + "L" * 9 + "B" * 9)
        self.assertTrue(payload["data"]["solved"])
        self.assertIn("status solved", payload["text"])

    def test_passes_options_through_coerced(self):
        _, _, payload = self.call(CUBE, "scramble", options={"moves": 8, "seed": 42})
        self.assertEqual(len(payload["data"]["algorithm"]), 8)

    def test_accepts_options_as_strings_too(self):
        # The dashboard's generated forms send strings; Python coerces them.
        _, _, first = self.call(CUBE, "scramble", options={"moves": "8", "seed": "42"})
        _, _, second = self.call(CUBE, "scramble", options={"moves": 8, "seed": 42})
        self.assertEqual(first["data"]["algorithm"], second["data"]["algorithm"])

    def test_passes_variadic_positionals(self):
        _, _, payload = self.call(CUBE, "apply", args=["R", "U", "R'"])
        self.assertEqual(payload["data"]["algorithm"], ["R", "U", "R'"])

    def test_the_payload_carries_the_colours_so_the_panel_need_not_know_them(self):
        _, _, payload = self.call(CUBE, "show")
        self.assertEqual(set(payload["data"]["colors"]), set("URFDLB"))
        self.assertTrue(payload["data"]["colors"]["U"].startswith("#"))

    def test_an_empty_body_means_no_arguments(self):
        status, _, payload = self.call(CUBE, "moves")
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["data"]["moves"]), 18)


class Failures(BridgeTestCase):
    def test_an_unknown_box_is_404(self):
        status, _, payload = self.call("nope", "show")
        self.assertEqual(status, 404)
        self.assertFalse(payload["ok"])

    def test_an_unknown_action_is_404_and_lists_the_real_ones(self):
        status, _, payload = self.call(CUBE, "nope")
        self.assertEqual(status, 404)
        self.assertIn("show", payload["actions"])

    def test_a_bad_route_is_404(self):
        status, _, _ = self.request("GET", "/api/nothing-here")
        self.assertEqual(status, 404)

    def test_a_user_error_is_400_and_labelled(self):
        status, _, payload = self.call(CUBE, "apply", args=["Q"])
        self.assertEqual(status, 400)
        self.assertEqual(payload["kind"], "user")
        self.assertIn('unknown face "Q"', payload["error"])
        self.assertEqual(payload["blackbox"], CUBE)

    def test_an_unknown_option_is_rejected(self):
        status, _, payload = self.call(CUBE, "scramble", options={"movs": 8})
        self.assertEqual(status, 400)
        self.assertIn('unknown option "--movs"', payload["error"])

    def test_a_missing_content_type_is_refused(self):
        # This is the CSRF gate: requiring JSON forces a preflight we never answer.
        status, _, payload = self.request(
            "POST", f"/api/blackboxes/{CUBE}/actions/show", body={}, content_type=None
        )
        self.assertEqual(status, 400)
        self.assertIn("application/json", payload["error"])

    def test_a_form_content_type_is_refused(self):
        status, _, _ = self.request(
            "POST",
            f"/api/blackboxes/{CUBE}/actions/show",
            body={},
            content_type="application/x-www-form-urlencoded",
        )
        self.assertEqual(status, 400)

    def test_args_must_be_a_list(self):
        status, _, payload = self.call(CUBE, "show", args={"not": "a list"})
        self.assertEqual(status, 400)
        self.assertIn("must be a list", payload["error"])


if __name__ == "__main__":
    unittest.main()
