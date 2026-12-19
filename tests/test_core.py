import json
import os
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock, patch

import forge_core as core
from forge_sdk import TvClient
from launcher import Settings, StudioState


class CoreTests(unittest.TestCase):
    def sample(self):
        return core.Profile("192.168.50.23", 7345, "192.168.50.24", 8745,
                            "x" * 32, "EXAMPLE_TEST_ONLY", Settings())

    def test_return_one_shot_after_confirmed_destination(self):
        tracker = core.ReturnTracker()
        tracker.arm((4, "17"), "http://example.invalid/local/web")
        ticket = tracker.snapshot()
        self.assertFalse(tracker.observe(ticket, "on", "smartcast", core.STOCK_HOME))
        self.assertFalse(tracker.observe(ticket, "on", "smartcast", (4, "17")))
        self.assertFalse(tracker.observe(ticket, "on", "smartcast", core.STOCK_HOME))
        self.assertTrue(tracker.observe(ticket, "on", "smartcast", core.STOCK_HOME))
        self.assertEqual(tracker.consume(ticket), "http://example.invalid/local/web")
        self.assertIsNone(tracker.consume(ticket))
        self.assertIsNone(tracker.snapshot())

    def test_return_cancels_on_power_input_app_or_new_action(self):
        for power, inp, app in (("standby","unknown",None),("on","other",None),("on","smartcast",(2,"99"))):
            tracker = core.ReturnTracker()
            tracker.arm((3,"1"), "http://example.invalid/local/")
            ticket = tracker.snapshot()
            tracker.observe(ticket,"on","smartcast",(3,"1"))
            self.assertFalse(tracker.observe(ticket,power,inp,app))
            self.assertIsNone(tracker.snapshot())
        tracker = core.ReturnTracker()
        tracker.arm((4,"17"), "http://example.invalid/local/web")
        old = tracker.snapshot()
        tracker.arm((3,"1"), "http://example.invalid/local/")
        tracker.cancel(old)
        self.assertNotEqual(old,tracker.snapshot())
        self.assertFalse(tracker.observe(old,"on","smartcast",core.STOCK_HOME))
        tracker.cancel()
        self.assertIsNone(tracker.snapshot())

    def test_web_bookmarks_round_trip_and_session_departure(self):
        from launcher import Website
        sample = self.sample()
        profile = core.Profile(sample.tv, sample.api_port, sample.host, sample.port,
                               sample.session, sample.token, Settings(websites=(Website("example","Example","https://example.com/"),)))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "private" / "core.local.json"
            core.save_profile(path, profile, new=True)
            self.assertEqual(core.read_profile(path), profile)
        presence = core.SessionPresence()
        presence.mark()
        self.assertTrue(presence.fresh())
        generation = presence.generation()
        presence.invalidate()
        self.assertGreater(presence.generation(), generation)
        presence.mark()
        self.assertFalse(presence.fresh())
        presence.activate()
        self.assertFalse(presence.fresh())
        presence.mark()
        self.assertTrue(presence.fresh())

    def test_private_profile_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "private" / "core.local.json"
            profile = self.sample()
            core.save_profile(path, profile, new=True)
            self.assertEqual(core.read_profile(path), profile)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            with self.assertRaises(FileExistsError):
                core.save_profile(path, profile, new=True)
            profile.design = Settings("Cinema", "violet")
            core.save_profile(path, profile)
            self.assertEqual(core.read_profile(path).design.title, "Cinema")
            self.assertEqual(core.read_profile(path).url, profile.url)
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                core.read_profile(path)

    def test_large_gallery_profile_round_trip(self):
        import base64
        from launcher import Photo
        # Each synthetic marker is near the size ceiling; no personal images.
        raw=bytes.fromhex("ffd8ffc0000b080001000101011100")+b"\0"*359900+bytes.fromhex("ffd9")
        photo=base64.b64encode(raw).decode()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"profile.local.json"
            p=self.sample()
            p.design=Settings(photo=photo,photos=tuple(Photo(photo,20,70,130) for _ in range(5)),brand="Cinema",app_size=7,quick=("tvkey:mute",))
            core.save_profile(path,p,new=True)
            self.assertGreater(path.stat().st_size,2_000_000)
            self.assertEqual(core.read_profile(path),p)

    def test_profile_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "profile.local.json"
            core.save_profile(path, self.sample(), new=True)
            link = Path(d) / "link.local.json"
            link.symlink_to(path)
            with self.assertRaises(OSError):
                core.read_profile(link)

    def test_profile_validation(self):
        valid = {"schema": 1, **asdict(self.sample())}
        for changes in ({"tv":"8.8.8.8"}, {"host":"127.0.0.1"}, {"port":80},
                        {"session":"../test"}, {"token":"fake\nheader"}, {"api_port":9}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                core.parse_profile({**valid, **changes})

    def test_boot_does_not_relaunch(self):
        w = core.WakePolicy()
        for _ in range(4):
            self.assertFalse(w.observe("on", "smartcast", "stock-home"))

    def test_wake_launch_once_then_manual_home_untouched(self):
        w = core.WakePolicy()
        self.assertFalse(w.observe("standby"))
        self.assertFalse(w.observe("on","smartcast","stock-home"))
        self.assertTrue(w.observe("on","smartcast","stock-home"))
        for _ in range(4):
            self.assertFalse(w.observe("on","smartcast","stock-home"))
        self.assertFalse(w.observe("standby"))
        self.assertFalse(w.observe("on","smartcast","stock-home"))
        self.assertTrue(w.observe("on","smartcast","stock-home"))

    def test_never_switch_from_other_app_or_input(self):
        for i,a in (("other","stock-home"), ("smartcast","other"), ("smartcast","conjure")):
            w = core.WakePolicy()
            w.observe("standby")
            self.assertFalse(w.observe("on",i,a))
            self.assertFalse(w.observe("on","smartcast","stock-home"))
            self.assertFalse(w.observe("on","smartcast","stock-home"))

    def test_wake_allows_transient_unknown_during_bounded_startup(self):
        w = core.WakePolicy()
        w.observe("standby", now=0)
        self.assertFalse(w.observe("on", "unknown", "unknown", now=5))
        self.assertFalse(w.observe("transport-unavailable", now=10))
        self.assertFalse(w.observe("on", "smartcast", "stock-home", now=15))
        self.assertTrue(w.observe("on", "smartcast", "stock-home", now=20))

    def test_wake_timeout_never_relaunches_later(self):
        w = core.WakePolicy()
        w.observe("standby", now=0)
        self.assertFalse(w.observe("on", "smartcast", "unknown", now=10))
        self.assertFalse(w.observe("on", "smartcast", "stock-home", now=46))
        self.assertFalse(w.observe("on", "smartcast", "stock-home", now=51))

    def test_wake_unknown_resets_consecutive_samples(self):
        w = core.WakePolicy()
        w.observe("standby", now=0)
        self.assertFalse(w.observe("on", "smartcast", "stock-home", now=5))
        self.assertFalse(w.observe("on", "smartcast", "unknown", now=10))
        self.assertFalse(w.observe("on", "smartcast", "stock-home", now=15))
        self.assertTrue(w.observe("on", "smartcast", "stock-home", now=20))

    def test_wake_native_app_cancels_immediately(self):
        w = core.WakePolicy()
        w.observe("standby", now=0)
        self.assertFalse(w.observe("on", "smartcast", "unknown", now=5))
        self.assertFalse(w.observe("on", "smartcast", "other", now=10))
        self.assertFalse(w.observe("on", "smartcast", "stock-home", now=15))
        self.assertFalse(w.observe("on", "smartcast", "stock-home", now=20))

    def test_network_loss_not_sleep(self):
        w = core.WakePolicy()
        for state in ("on", "standby", "unknown", "on", "on"):
            self.assertFalse(w.observe(state,"smartcast","stock-home"))

    def test_safe_app_and_input_fields(self):
        client = TvClient("192.168.50.23")
        client.request = Mock(side_effect=[{"ITEM":{"VALUE":{"NAME_SPACE":4,"APP_ID":"1","MESSAGE":"http://private-url/"}}},
                                           {"ITEMS":[{"VALUE":"SMARTCAST"}]},
                                           {"ITEMS":[{"VALUE":"Private custom input"}]}])
        self.assertEqual(client.current_app(), (4,"1"))
        self.assertEqual(client.current_input(), "smartcast")
        self.assertEqual(client.current_input(), "unknown")

    def test_save_before_publishing_studio_change(self):
        save = Mock(side_effect=OSError("disk unavailable"))
        s = StudioState(Settings(), save)
        with self.assertRaises(OSError):
            s.update({"title":"New"})
        self.assertEqual(s.get().title, "YOUR TV")
        save.side_effect = None
        s.update({"title":"New"})
        self.assertEqual(s.get().title, "New")
        save.assert_called_with(s.get())

    def test_open_requires_healthy_service(self):
        p = self.sample()
        with patch("forge_core.require_source"), patch("forge_core.urllib.request.build_opener") as builder, patch.object(core.Profile,"client") as client:
            builder.return_value.open.side_effect = OSError("unreachable")
            with self.assertRaises(OSError):
                core.open_home(p)
            client.assert_not_called()

    def test_open_healthy_service_launches_fixed_url(self):
        p = self.sample()
        with patch("forge_core.require_source"), patch("forge_core.urllib.request.build_opener") as builder, patch.object(core.Profile,"client") as client:
            response = builder.return_value.open.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = b'<body data-demo="false">'
            core.open_home(p)
            client.return_value.launch.assert_called_once_with(4,"17",p.url)


    def arm_reconnect(self, p):
        self.assertFalse(p.observe("on", 0))
        for t in (5, 13, 21, 29):
            self.assertFalse(p.observe("transport-unavailable", t))
        self.assertTrue(p.armed)

    def test_reconnect_requires_prior_on_and_long_outage(self):
        p = core.ReconnectPolicy()
        for t in (0, 10, 20, 30):
            self.assertFalse(p.observe("transport-unavailable", t))
        self.assertFalse(p.armed)
        self.assertFalse(p.observe("on", 35, "smartcast", "stock-home"))
        for t in (40, 45, 50):
            self.assertFalse(p.observe("transport-unavailable", t))
        self.assertFalse(p.armed)
        self.assertFalse(p.observe("on", 55, "smartcast", "stock-home"))
        self.assertFalse(p.observe("on", 60, "smartcast", "stock-home"))

    def test_reconnect_one_shot_stock_home(self):
        p = core.ReconnectPolicy()
        self.arm_reconnect(p)
        self.assertFalse(p.observe("on", 35, "smartcast", "stock-home"))
        self.assertTrue(p.observe("on", 40, "smartcast", "stock-home"))
        for t in (45, 50, 55):
            self.assertFalse(p.observe("on", t, "smartcast", "stock-home"))

    def test_reconnect_disarms_if_native_app_or_unknown(self):
        for input_kind, app_kind in (("other","stock-home"), ("smartcast","other"),
                                     ("smartcast","conjure"), ("unknown","stock-home"),
                                     ("smartcast","unknown")):
            p = core.ReconnectPolicy()
            self.arm_reconnect(p)
            self.assertFalse(p.observe("on", 35, input_kind, app_kind))
            self.assertFalse(p.observe("on", 40, "smartcast", "stock-home"))
            self.assertFalse(p.observe("on", 45, "smartcast", "stock-home"))

    def test_reconnect_disarms_on_flapping_or_auth_failure(self):
        p = core.ReconnectPolicy()
        self.arm_reconnect(p)
        self.assertFalse(p.observe("on", 35, "smartcast", "stock-home"))
        self.assertFalse(p.observe("transport-unavailable", 40))
        self.assertFalse(p.observe("on", 45, "smartcast", "stock-home"))
        self.assertFalse(p.observe("on", 50, "smartcast", "stock-home"))
        p = core.ReconnectPolicy()
        self.arm_reconnect(p)
        self.assertFalse(p.observe("unknown", 35))
        self.assertFalse(p.observe("on", 40, "smartcast", "stock-home"))
        self.assertFalse(p.observe("on", 45, "smartcast", "stock-home"))

    def test_transport_error_classification(self):
        from urllib.error import HTTPError, URLError
        self.assertTrue(core.transport_unavailable(TimeoutError()))
        self.assertTrue(core.transport_unavailable(URLError(ConnectionRefusedError())))
        with HTTPError("http://example.invalid", 401, "Unauthorized", {}, None) as error:
            self.assertFalse(core.transport_unavailable(error))
        self.assertFalse(core.transport_unavailable(RuntimeError("TV rejected request")))

    def test_status_short_circuits_unavailable_tv(self):
        with patch.object(core.Profile, "client") as make_client:
            client = make_client.return_value
            client.power_state.side_effect = TimeoutError()
            self.assertEqual(core.probe(self.sample()), {"power":"unavailable","input":"unavailable","app":"unavailable"})
            client.current_input.assert_not_called()
            client.current_app.assert_not_called()
            make_client.assert_called_once_with(timeout=3)

    def test_route_mismatch_blocks_auth_before_network_request(self):
        from forge_sdk import RouteChanged
        p = self.sample()
        c = p.client()
        c.opener = Mock()
        with patch("forge_sdk.route_source", return_value="192.168.50.99"):
            with self.assertRaises(RouteChanged):
                c.power_state()
        c.opener.open.assert_not_called()

    def test_source_https_handler_binds_source_address(self):
        c = self.sample().client()
        from forge_sdk import SourceHTTPSHandler
        handler = next(h for h in c.opener.handlers if isinstance(h, SourceHTTPSHandler))
        with patch.object(handler, "do_open") as do_open, patch("forge_sdk.http.client.HTTPSConnection") as connect:
            handler.https_open(Mock())
            factory = do_open.call_args.args[0]
            factory("example.invalid", timeout=3)
            connect.assert_called_once_with("example.invalid", source_address=(c.source_ip, 0), timeout=3)

    def test_doctor_skips_tcp_when_route_changed(self):
        p = self.sample()
        with patch("forge_core.route_source", return_value="192.168.50.99"), patch("forge_core.bind_state", return_value="available"), patch("forge_core.socket.create_connection") as connect:
            result = core.doctor(p)
            self.assertEqual(result, {"route":"changed","host_port":"available","tv_tcp":"not-checked"})
            connect.assert_not_called()
            self.assertNotIn(p.token, json.dumps(result))

    def test_explicit_rebind_preserves_profile(self):
        p = self.sample()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "core.local.json"
            core.save_profile(path, p, new=True)
            with patch("forge_sdk.route_source", return_value="192.168.50.99"), patch("forge_core.bind_state", return_value="available"):
                core.rebind(path, p, "192.168.50.99")
            updated = core.read_profile(path)
            self.assertEqual(updated.host, "192.168.50.99")
            self.assertEqual(updated.token, p.token)
            self.assertEqual(updated.session, p.session)
            self.assertEqual(updated.design, p.design)

    def test_rebind_rejects_route_mismatch_without_write(self):
        from forge_sdk import RouteChanged
        p = self.sample()
        with patch("forge_sdk.route_source", return_value=p.host), patch("forge_core.save_profile") as save:
            with self.assertRaises(RouteChanged):
                core.rebind(Path("unused"), p, "192.168.50.99")
            save.assert_not_called()

    def resume_outage(self, p):
        self.assertIsNone(p.observe("on", 0, "smartcast", "conjure", True))
        self.assertIsNone(p.observe("unknown", 6))
        for t in (12, 20, 28, 36):
            self.assertIsNone(p.observe("transport-unavailable", t))
        self.assertTrue(p.armed)

    def test_resume_observed_hardware_transition_and_unknown_app(self):
        p = core.ResumePolicy()
        self.resume_outage(p)
        self.assertIsNone(p.observe("on", 60, "smartcast", "unknown"))
        self.assertIsNone(p.observe("on", 65, "smartcast", "unknown"))
        self.assertEqual(p.observe("on", 70, "smartcast", "unknown"), "unknown")
        for t in (75, 80, 85):
            self.assertIsNone(p.observe("on", t, "smartcast", "unknown"))

    def test_resume_requires_own_page_evidence(self):
        p = core.ResumePolicy()
        p.observe("on", 0, "smartcast", "conjure", False)
        for t in (6, 14, 22, 30):
            p.observe("transport-unavailable", t)
        self.assertFalse(p.armed)
        self.assertIsNone(p.observe("on", 40, "smartcast", "unknown"))
        self.assertIsNone(p.observe("on", 45, "smartcast", "unknown"))
        self.assertIsNone(p.observe("on", 50, "smartcast", "unknown"))

    def test_resume_standby_preserves_stock_home_protection(self):
        p = core.ResumePolicy()
        p.observe("on", 0, "smartcast", "conjure", True)
        p.observe("standby", 5)
        self.assertTrue(p.armed)
        p.observe("standby", 75)
        self.assertIsNone(p.observe("on", 80, "smartcast", "stock-home"))
        self.assertEqual(p.observe("on", 85, "smartcast", "stock-home"), "stock-home")

    def test_resume_native_or_conjure_cancels(self):
        for inp,app in (("other","unknown"), ("smartcast","other"), ("smartcast","conjure")):
            p = core.ResumePolicy()
            self.resume_outage(p)
            self.assertIsNone(p.observe("on", 60, inp, app))
            self.assertFalse(p.armed)
            for t in (65, 70, 75):
                self.assertIsNone(p.observe("on", t, "smartcast", "unknown"))

    def test_resume_does_not_relaunch_returning_page(self):
        p = core.ResumePolicy()
        self.resume_outage(p)
        self.assertIsNone(p.observe("on", 60, "smartcast", "unknown", True))
        self.assertFalse(p.armed)
        self.assertIsNone(p.observe("on", 65, "smartcast", "conjure", True))

    def test_resume_window_expiration(self):
        p = core.ResumePolicy()
        self.resume_outage(p)
        self.assertIsNone(p.observe("on", 60, "unknown", "unknown"))
        self.assertIsNone(p.observe("on", 121, "smartcast", "unknown"))
        self.assertFalse(p.armed)

    def test_native_app_before_outage_disqualifies_session(self):
        p = core.ResumePolicy()
        p.observe("on", 0, "smartcast", "conjure", True)
        p.observe("on", 5, "smartcast", "other")
        for t in (10, 20, 30, 40):
            p.observe("transport-unavailable", t)
        self.assertFalse(p.armed)

    def test_presence_timestamp_expires(self):
        p = core.SessionPresence()
        self.assertFalse(p.fresh(now=0))
        with patch("forge_core.time.monotonic", return_value=10):
            p.mark()
        self.assertTrue(p.fresh(now=13))
        self.assertFalse(p.fresh(now=25))

    def test_inline_probe_is_inert(self):
        self.assertTrue(core.INLINE_PROBE.startswith("data:text/html,"))
        from urllib.parse import unquote
        self.assertNotIn("<script", unquote(core.INLINE_PROBE).lower())
        self.assertNotIn("http://", unquote(core.INLINE_PROBE).lower())


if __name__ == "__main__":
    unittest.main()
