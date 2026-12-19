import io
import json
import unittest
from email.message import Message
from unittest.mock import Mock
from pathlib import Path

import launcher as l
import forge_sdk as sdk


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.client=Mock()
        self.client.port=7345
        self.client.token="EXAMPLE_TEST_TOKEN"
        self.bridge=l.Bridge(self.client)
        self.factory=l.handler_factory(self.bridge,l.Settings(),"/test/",{"192.168.50.10","192.168.50.20"},"http://192.168.50.10:8080")

    def handle(self,path,body=None,client="192.168.50.10",host="192.168.50.10:8080",origin=None):
        h=object.__new__(self.factory)
        h.path=path;h.client_address=(client,40000);h.headers=Message();h.headers["Host"]=host
        if origin:h.headers["Origin"]=origin
        if body is not None:
            raw=json.dumps(body).encode();h.headers["Content-Type"]="application/json";h.headers["Content-Length"]=str(len(raw));h.rfile=io.BytesIO(raw)
        h.send_data=Mock()
        if body is None:h.do_GET()
        else:h.do_POST()
        return h.send_data.call_args.args

    def test_network_tv_only_and_artwork_host_only(self):
        self.client.ip="192.168.50.20"
        self.assertIn(b'data-demo="false"',self.handle("/test/network",client=self.client.ip)[1])
        self.assertIn(b'data-demo="true"',self.handle("/test/preview-network")[1])
        self.assertEqual(self.handle("/test/net/start",{})[0],404)
        self.assertEqual(self.handle("/test/net/start",{},client=self.client.ip,origin="https://example.com")[0],403)
        code,body,_=self.handle("/test/net/start",{},client=self.client.ip)
        self.assertEqual(code,200)
        ticket=json.loads(body)["ticket"]
        self.assertEqual(self.handle("/test/net/ping?ticket="+ticket)[0],404)
        self.assertEqual(self.handle("/test/net/ping?ticket="+ticket,client=self.client.ip)[0],200)
        self.assertEqual(self.handle("/test/net/finish",{"ticket":ticket,"results":{"latency_ms":20,"download_mbps":None,"upload_mbps":None}},client=self.client.ip)[0],200)
        self.assertEqual(json.loads(self.handle("/test/studio/network")[1])["result"]["latency_ms"],20)
        self.assertEqual(self.handle("/test/studio/network",client=self.client.ip)[0],404)
        self.assertEqual(self.handle("/test/studio/artwork",{"slug":"netflix","image":""},client=self.client.ip)[0],404)
        self.assertEqual(self.handle("/test/studio/artwork",{"slug":"netflix","image":""})[0],200)
        self.assertEqual(self.handle("/test/studio/network-open",{})[0],200)
        self.client.launch.assert_called_once_with(4,"17","http://192.168.50.10:8080/test/network")

    def test_presence_only_for_explicit_resume_and_real_tv(self):
        self.client.ip = "192.168.50.20"
        self.assertEqual(self.handle("/test/presence", {}, client=self.client.ip)[0],404)
        seen = Mock()
        self.factory = l.handler_factory(self.bridge,l.Settings(),"/test/",{"192.168.50.10","192.168.50.20"},"http://192.168.50.10:8080",presence=seen)
        self.assertIn(b'data-resume="true"',self.handle("/test/",client=self.client.ip)[1])
        self.assertIn(b'data-resume="false"',self.handle("/test/preview")[1])
        self.assertEqual(self.handle("/test/presence", {})[0],404)
        self.assertEqual(self.handle("/test/presence", {}, client=self.client.ip, origin="http://external.invalid")[0],403)
        self.assertEqual(self.handle("/test/presence", {"value":1}, client=self.client.ip)[0],400)
        seen.assert_not_called()
        self.assertEqual(self.handle("/test/presence", {}, client=self.client.ip)[0],200)
        seen.assert_called_once_with()
        self.client.launch.assert_not_called()

    def test_lineup_remove_and_legacy_migration(self):
        data={"title":"Cinema","theme":"matrix","apps":["netflix","web-library"],"message":"old"}
        migrated=l.validate_settings(data)
        self.assertFalse(hasattr(migrated,"message"))
        self.assertIn("web-library",migrated.apps)
        self.assertIn("vizio",migrated.apps)
        self.assertEqual(self.handle("/test/studio/config",{"apps":["netflix"]})[0],200)
        page=self.handle("/test/")[1]
        self.assertNotIn(b'data-action="web-library"',page)
        self.assertNotIn(b'data-action="love"',page)
        self.assertIn(b'data-action="vizio"',page)
        self.assertEqual(self.handle("/test/studio/config",{"apps":["web-library","netflix"]})[0],200)
        page=self.handle("/test/")[1]
        self.assertLess(page.index(b'data-action="web-library"'),page.index(b'data-action="netflix"'))

    def test_photo_validation_and_private_delivery(self):
        import base64
        # Minimal JPEG marker fixture exercising bounded dimensions; not a visual fixture.
        marker=bytes.fromhex("ffd8ffc0000b080001000101011100ffd9")
        photo=base64.b64encode(marker).decode()
        self.assertEqual(self.handle("/test/studio/config",{"photo":photo,"motion":True})[0],200)
        page=self.handle("/test/")[1]
        self.assertIn(b'background.jpg?v=',page)
        self.assertIn(b'data-motion="false"',page)
        code,body,mime=self.handle("/test/background.jpg",client="192.168.50.20")
        self.assertEqual((code,body,mime),(200,marker,"image/jpeg"))
        self.assertEqual(self.handle("/test/background.jpg",client="192.168.50.30")[0],404)
        self.assertEqual(self.handle("/test/studio/state",client="192.168.50.20")[0],404)
        for bad in ("<script>","Zm9v","A"*480001,base64.b64encode(bytes.fromhex("ffd8ffc0000b08ffff000101011100ffd9")).decode()):
            self.assertEqual(self.handle("/test/studio/config",{"photo":bad})[0],400)
        self.assertEqual(self.handle("/test/studio/config",{"photo":""})[0],200)
        self.assertEqual(self.handle("/test/background.jpg")[0],404)

    def test_custom_sections_and_safe_controls(self):
        self.client.ip="192.168.50.20"
        config={"title":"Cinema","brand":"A < B","subtitle":"Movie night","apps":["web:example","tvkey:mute"],"quick":["network-test","hdmi2"],"app_size":7,"quick_size":1,
                "websites":[{"id":"example","label":"Example","url":"https://example.com/"}]}
        self.assertEqual(self.handle("/test/studio/config",config)[0],200)
        page=self.handle("/test/")[1]
        for snippet in ('A &lt; B','Movie night','--app-cols:3','--quick-cols:7','data-action="web:example"','data-action="tvkey:mute"','data-action="vizio"'):
            self.assertIn(snippet.encode(),page)
        self.assertNotIn(b'data-action="netflix"',page)
        self.assertNotIn(b'data-action="hdmi1"',page)
        self.assertEqual(self.handle("/test/preview-action",{"action":"tvkey:mute"})[0],200)
        self.client.send_key.assert_not_called()
        self.assertEqual(self.handle("/test/action",{"action":"tvkey:mute"},client=self.client.ip)[0],200)
        self.client.send_key.assert_called_once_with("mute")
        for invalid in ({"quick":["tvkey:factory_reset"]},{"apps":["web:missing"]},{"quick":["hdmi1","hdmi1"]},{"app_size":8},{"quick_size":True},{"brand":"a"*61}):
            self.assertEqual(self.handle("/test/studio/config",invalid)[0],400)
        self.assertEqual(self.handle("/test/studio/config",{"apps":[],"quick":[],"subtitle":""})[0],200)
        page=self.handle("/test/")[1]
        self.assertEqual(page.count(b'data-action='),1)
        self.assertIn(b'data-action="vizio"',page)

    def test_gallery_photo_framing_and_bounds(self):
        import base64
        raw=bytes.fromhex("ffd8ffc0000b080001000101011100ffd9")
        first=base64.b64encode(raw).decode()
        raw2=bytes.fromhex("ffd8ffc0000b080002000201011100ffd9")
        second=base64.b64encode(raw2).decode()
        item={"image":second,"x":10,"y":80,"zoom":150}
        self.assertEqual(self.handle("/test/studio/config",{"photo":first,"photos":[item],"photo_motion":True,"photo_interval":55})[0],200)
        page=self.handle("/test/")[1]
        for snippet in ('background.jpg?v=','background-1.jpg?v=','data-photo-motion="true"','data-photo-interval="55"','object-position:10% 80%','--crop-scale:1.50'):
            self.assertIn(snippet.encode(),page)
        self.assertEqual(self.handle("/test/background-1.jpg",client="192.168.50.20"),(200,raw2,"image/jpeg"))
        self.assertEqual(self.handle("/test/background-1.jpg",client="192.168.50.30")[0],404)
        self.assertEqual(self.handle("/test/background-2.jpg")[0],404)
        for invalid in ({"photos":[item]},{"photo":first,"photos":[item]*6},{"photo":first,"photos":[{**item,"zoom":300}]},{"photo_interval":4},{"photo_motion":1}):
            self.assertEqual(self.handle("/test/studio/config",invalid)[0],400)
        old=l.validate_settings({"photo":first,"photo_x":25})
        self.assertEqual(old.gallery(),(l.Photo(first,25,50,100),))
        self.assertEqual(old.quick,l.DEFAULT_QUICK)

    def test_return_arms_only_real_launch_and_cancels_stock_home(self):
        self.client.ip="192.168.50.20"
        arm,cancel=Mock(),Mock()
        self.factory=l.handler_factory(self.bridge,l.Settings(),"/test/",{"192.168.50.10","192.168.50.20"},"http://192.168.50.10:8080",external=arm,cancel_return=cancel)
        self.assertEqual(self.handle("/test/studio/config",{"return_on_home":True,"websites":[{"id":"example","label":"Example","url":"https://example.com/"}]})[0],200)
        self.handle("/test/preview-action",{"action":"netflix"})
        arm.assert_not_called()
        self.handle("/test/action",{"action":"netflix"},client=self.client.ip)
        arm.assert_called_once_with((3,"1"),"http://192.168.50.10:8080/test/")
        self.handle("/test/action",{"action":"web:example"},client=self.client.ip)
        arm.assert_called_with((4,"17"),"http://192.168.50.10:8080/test/web")
        self.handle("/test/action",{"action":"vizio"},client=self.client.ip)
        self.assertEqual(arm.call_count,2)
        self.assertEqual(cancel.call_count,3)
        self.handle("/test/action",{"action":"web:example","source":"home"},client=self.client.ip)
        arm.assert_called_with((4,"17"),"http://192.168.50.10:8080/test/")
        self.handle("/test/action",{"action":"tvkey:volume_up"},client=self.client.ip)
        self.assertEqual(arm.call_count,3)
        self.assertEqual(cancel.call_count,4)

    def test_saved_web_library(self):
        self.client.ip = "192.168.50.20"
        departed, arrived = Mock(), Mock()
        self.factory = l.handler_factory(self.bridge,l.Settings(),"/test/",{"192.168.50.10","192.168.50.20"},"http://192.168.50.10:8080",departure=departed,arrival=arrived)
        sites = [{"id":"example","label":"Example <Site>","url":"https://example.com/"}]
        self.assertEqual(self.handle("/test/studio/config", {"websites":sites})[0],200)
        self.assertIn(b'data-action="web-library"',self.handle("/test/")[1])
        self.assertIn(b'data-action="netflix"',self.handle("/test/")[1])
        self.assertIn(b'data-action="return-forge"',self.handle("/test/web",client=self.client.ip)[1])
        arrived.assert_called_once_with()
        page=self.handle("/test/preview-web")[1]
        self.assertIn(b'Example &lt;Site&gt;',page)
        self.assertNotIn(b'https://example.com/',page)
        self.assertEqual(self.handle("/test/preview-web",client=self.client.ip)[0],404)
        self.assertIn(b"Preview:",self.handle("/test/preview-action",{"action":"web:example"})[1])
        self.client.launch.assert_not_called()
        departed.assert_not_called()
        self.assertEqual(self.handle("/test/action",{"action":"web:unknown"},client=self.client.ip)[0],400)
        departed.assert_not_called()
        self.assertEqual(self.handle("/test/action",{"action":"web:example","url":"https://unexpected.example.com/"},client=self.client.ip)[0],200)
        self.client.launch.assert_called_once_with(4,"17","https://example.com/")
        departed.assert_called_once_with()
        self.assertEqual(self.handle("/test/action",{"action":"web:example"},client=self.client.ip,origin="https://example.com")[0],403)

    def test_web_settings_validation(self):
        self.assertEqual(l.validate_settings({}).websites,())
        for url in ("http://example.com","javascript:alert(1)","data:text/html,test","https://localhost/","https://127.0.0.1/","https://example.local/","https://user:pass@example.com/","https://example.com:8080/","https://example.com/a b","https://example.com/"+chr(92)+"test","https://example.com/é","https://[::1]/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                l.validate_web_url(url)
        site={"id":"example","label":"Example","url":"https://example.com/"}
        self.assertEqual(l.validate_settings({"websites":[site]}).websites[0].url,site["url"])
        with self.assertRaises(ValueError):l.validate_websites([site,site])
        with self.assertRaises(ValueError):l.validate_websites([site]*13)
        with self.assertRaises(ValueError):l.validate_websites([{**site,"id":"../path"}])
        with self.assertRaises(ValueError):l.validate_websites([{**site,"label":" "}])

    def test_studio_is_host_only(self):
        for path in ("studio","studio/state","studio.css","studio.js","preview"):
            self.assertEqual(self.handle("/test/"+path)[0],200)
            self.assertEqual(self.handle("/test/"+path,client="192.168.50.20")[0],404)
        self.assertEqual(self.handle("/test/studio/action",{"action":"key:up"},client="192.168.50.20")[0],404)
        self.assertEqual(self.handle("/test/studio/config",{"title":"TV"},client="192.168.50.20")[0],404)
        self.client.send_key.assert_not_called()

    def test_config_changes_home_and_keeps_stock_home(self):
        data={"title":"Cinema Room","message":"Hello","theme":"violet","apps":["youtube","netflix"]}
        code,body,_=self.handle("/test/studio/config",data)
        self.assertEqual(code,200)
        updated=json.loads(body)["settings"]
        self.assertEqual(updated["apps"],["youtube","netflix","web-library","vizio"])
        page=self.handle("/test/")[1].decode()
        self.assertIn("CINEMA ROOM",page)
        self.assertIn('data-theme="violet"',page)
        self.assertLess(page.index('data-action="youtube"'),page.index('data-action="netflix"'))
        self.assertNotIn('data-action="hulu"',page)
        self.assertIn('data-action="vizio"',page)
        self.client.launch.assert_not_called()

    def test_preview_never_controls_real_tv(self):
        demo=self.handle("/test/preview")[1].decode()
        self.assertIn('data-demo="true"',demo)
        self.assertIn('data-demo="false"',self.handle("/test/",client="192.168.50.20")[1].decode())
        code,data,_=self.handle("/test/preview-action",{"action":"netflix"})
        self.assertEqual(code,200);self.assertIn(b"Preview:",data)
        self.client.launch.assert_not_called()
        self.assertEqual(self.handle("/test/preview-action",{"action":"netflix"},client="192.168.50.20")[0],404)

    def test_remote_and_relaunch_allowlists(self):
        code,_,_=self.handle("/test/studio/action",{"action":"key:up"})
        self.assertEqual(code,200);self.client.send_key.assert_called_once_with("up")
        self.assertEqual(self.handle("/test/studio/action",{"action":"key:factory_reset"})[0],400)
        self.assertEqual(self.handle("/test/action",{"action":"key:up"},client="192.168.50.20")[0],400)
        self.assertEqual(self.handle("/test/studio/action",{"action":"key:up"},origin="http://malicious.invalid")[0],403)
        self.handle("/test/studio/relaunch",{"url":"http://malicious.invalid"})
        self.client.launch.assert_called_once_with(4,"17","http://192.168.50.10:8080/test/")

    def test_invalid_config_rejected(self):
        for data in ({"theme":"unknown"},{"apps":["fake"]},{"apps":["netflix","netflix"]},{"token":"test"},{"title":""}):
            self.assertEqual(self.handle("/test/studio/config",data)[0],400)

    def test_diagnostics_are_filtered_and_read_only(self):
        self.client.report.return_value={"model":"EXAMPLE_MODEL","firmware":"demo"}
        self.client.power_state.return_value="on"
        code,data,_=self.handle("/test/studio/diagnostics",{})
        self.assertEqual(code,200)
        report=json.loads(data)["report"]
        self.assertTrue(report["api_reachable"]);self.assertEqual(report["power"],"on")
        self.assertNotIn("EXAMPLE_TEST_TOKEN",json.dumps(report))
        self.client.launch.assert_not_called();self.client.send_key.assert_not_called()
        self.assertFalse(l.Bridge(None).diagnostics()["device"])

    def test_sdk_remote_key_payload(self):
        c=sdk.TvClient("192.168.50.23")
        c.request=Mock(return_value={})
        c.send_key("up")
        c.request.assert_called_once_with("/key_command/",{"KEYLIST":[{"CODESET":3,"CODE":8,"ACTION":"KEYPRESS"}]})
        with self.assertRaises(ValueError):c.send_key("factory_reset")

    def test_six_themes_and_studio_assets(self):
        self.assertEqual(len(l.THEME_GALLERY),6)
        for theme in l.THEMES:
            self.assertIn('data-theme="'+theme+'"',l.render_page(l.Settings(theme=theme),True).decode())
        self.assertEqual(self.handle("/test/studio")[0],200)
        self.assertTrue((Path(l.WEB)/"studio.js").exists())

if __name__=="__main__":
    unittest.main()
