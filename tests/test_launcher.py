import argparse
import contextlib
import io
import json
import unittest
from email.message import Message
from unittest.mock import Mock, patch

import launcher as l


class OfflineTests(unittest.TestCase):
    def test_local_ip_validation(self):
        self.assertEqual(l.local_tv_ip("192.168.50.23"), "192.168.50.23")
        for bad in ("8.8.8.8", "127.0.0.1", "example.org", "192.168.50.23/24", "0.0.0.0"):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                l.local_tv_ip(bad)

    def test_report_omits_identifiers(self):
        fixture = {"ITEMS": [{"VALUE": {
            "MODEL_NAME": "TEST-MODEL", "API_VERSION": "demo",
            "CAST_NAME": "PRIVATE_NAME", "ESN": "PRIVATE_ESN",
            "SYSTEM_INFO": {"MODEL_GROUP": 10, "VERSION": "demo",
                            "SERIAL_NUMBER": "PRIVATE_SERIAL", "DIID": "PRIVATE_ID",
                            "MAC": "PRIVATE_MAC", "TVAD_ID": {"IFA": "PRIVATE_IFA"}},
            "BINARIES": {"VIZIOS": "demo", "CONJURE": "demo"},
            "CAPABILITIES": {"CONJURE_SYSTEM_UI": True},
        }}]}
        report = l.safe_report(fixture)
        self.assertEqual(report["model"], "TEST-MODEL")
        self.assertIs(report["conjure_system_ui"], True)
        self.assertNotIn("PRIVATE", json.dumps(report))

    def test_preview_all_known_actions(self):
        bridge = l.Bridge(None)
        for action in [a.slug for a in l.APPS] + list(l.INPUTS):
            self.assertIn("Preview:", bridge.action(action))
        for action in ("../../etc/passwd", "https://example.com", "unknown", "shell"):
            with self.assertRaises(ValueError):
                bridge.action(action)

    def test_native_launch_and_input(self):
        client = Mock()
        bridge = l.Bridge(client)
        bridge.launch_home("http://192.168.50.23:1234/demo/")
        client.launch.assert_called_once_with(4, "17", "http://192.168.50.23:1234/demo/")
        bridge.action("netflix")
        client.launch.assert_called_with(3, "1", "")
        bridge.action("hdmi2")
        client.switch_input.assert_called_once_with("hdmi2")

    def test_fresh_input_hash(self):
        client = l.TvClient("192.168.50.23")
        client.request = Mock(side_effect=[{"ITEMS": [{"HASHVAL": 17}]}, {}])
        client.switch_input("hdmi2")
        self.assertEqual(client.request.call_args_list[0].args, (l.INPUT_PATH,))
        self.assertEqual(client.request.call_args_list[1].args, (l.INPUT_PATH, {"REQUEST": "MODIFY", "VALUE": "hdmi2", "HASHVAL": 17}))

    def test_pairing_output_does_not_show_token_or_pin(self):
        client = l.TvClient("192.168.50.23")
        client.request = Mock(side_effect=[
            {"ITEM": {"CHALLENGE_TYPE": 1, "PAIRING_REQ_TOKEN": 42}},
            {"ITEM": {"AUTH_TOKEN": "TEST_SECRET_TOKEN"}},
        ])
        out = io.StringIO()
        with patch("launcher.sys.stdin.isatty", return_value=True), patch("launcher.getpass.getpass", return_value="1234"), contextlib.redirect_stdout(out):
            client.pair()
        self.assertEqual(client.token, "TEST_SECRET_TOKEN")
        self.assertNotIn("TEST_SECRET_TOKEN", out.getvalue())
        self.assertNotIn("1234", out.getvalue())
        first, second = client.request.call_args_list
        self.assertEqual(first.args[0], "/pairing/start")
        self.assertEqual(second.args[1]["DEVICE_ID"], first.args[1]["DEVICE_ID"])
        self.assertEqual(second.args[1]["RESPONSE_VALUE"], "1234")

    def test_html_escapes_configuration(self):
        page = l.render_page(l.Settings("<script>", "<img src=x>", "amber"), True).decode()
        self.assertNotIn("<IMG SRC=X>", page)
        self.assertIn("&lt;SCRIPT&gt;", page)
        self.assertIn("&lt;img src=x&gt;", page)
        self.assertIn('data-theme="amber"', page)
        self.assertIn("PREVIEW", page)
        self.assertEqual(page.count('class="tile"'), len(l.APPS))

    def test_settings_validation(self):
        args = argparse.Namespace(config=None, title="Home Theater", message="Hello", theme="ice")
        self.assertEqual(l.read_settings(args).theme, "ice")
        args.theme = "invalid"
        with self.assertRaises(ValueError):
            l.read_settings(args)

    def make_handler(self, path, client="127.0.0.1", host="127.0.0.1:8765", origin=None, data=None):
        handler = l.handler_factory(l.Bridge(None), l.Settings(), "/random/", {"127.0.0.1"}, "http://127.0.0.1:8765")
        h = object.__new__(handler)
        h.path = path
        h.client_address = (client, 32768)
        h.headers = Message()
        h.headers["Host"] = host
        if origin is not None:
            h.headers["Origin"] = origin
        if data is not None:
            raw = json.dumps(data).encode()
            h.headers["Content-Type"] = "application/json"
            h.headers["Content-Length"] = str(len(raw))
            h.rfile = io.BytesIO(raw)
        h.send_data = Mock()
        return h

    def test_assets_and_access_restrictions(self):
        for path in ("/random/", "/random/app.js", "/random/style.css"):
            h = self.make_handler(path)
            h.do_GET()
            self.assertEqual(h.send_data.call_args.args[0], 200)
        for path, ip, host in (("/unlisted", "127.0.0.1", "127.0.0.1:8765"),
                               ("/random/", "192.168.50.23", "127.0.0.1:8765"),
                               ("/random/", "127.0.0.1", "example.org")):
            h = self.make_handler(path, ip, host)
            h.do_GET()
            self.assertEqual(h.send_data.call_args.args[0], 404)

    def test_origin_and_action_allowlist(self):
        h = self.make_handler("/random/action", origin="http://127.0.0.1:8765", data={"action": "netflix"})
        h.do_POST()
        self.assertEqual(h.send_data.call_args.args[0], 200)
        self.assertIn(b"Preview:", h.send_data.call_args.args[1])
        h = self.make_handler("/random/action", origin="https://example.org", data={"action": "netflix"})
        h.do_POST()
        self.assertEqual(h.send_data.call_args.args[0], 403)
        h = self.make_handler("/random/action", data={"action": "arbitrary"})
        h.do_POST()
        self.assertEqual(h.send_data.call_args.args[0], 400)


if __name__ == "__main__":
    unittest.main()
