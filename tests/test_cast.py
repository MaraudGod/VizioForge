"""Offline contract tests for private media delivery and explicit casting."""
import io
import json
import os
import unittest
from email.message import Message
from unittest.mock import Mock, patch
from types import SimpleNamespace
from urllib.parse import urlsplit

from forge_cast import MediaStore, media_range, CastController, MAX_MEDIA
from launcher import Bridge, Settings, handler_factory

MP4 = bytes.fromhex("00000018667479706d70343200000000") + bytes(range(64))
MP3 = b"ID3" + bytes(48)


class MediaTests(unittest.TestCase):
    def test_range(self):
        self.assertEqual(media_range(None,100),(0,99,False))
        for header,expected in [("bytes=0-0",(0,0,True)),("bytes=10-",(10,99,True)),
                                ("bytes=-5",(95,99,True)),("bytes=50-200",(50,99,True))]:
            self.assertEqual(media_range(header,100),expected)
        for bad in ("bytes=100-","bytes=2-1","bytes=-0","bytes=0-1,4-5","bytes=-","items=0-1"):
            with self.assertRaises(ValueError):media_range(bad,100)

    def test_private_store_and_replacement(self):
        store=MediaStore()
        try:
            a=store.upload(io.BytesIO(MP4),len(MP4),"video/mp4")
            item,fd=store.open(a.id)
            try:
                self.assertEqual(os.pread(fd,5,3),MP4[3:8])
                b=store.upload(io.BytesIO(MP3),len(MP3),"audio/mpeg")
                self.assertIsNone(store.open(a.id))
                self.assertEqual(os.pread(fd,5,3),MP4[3:8])
                self.assertEqual(store.current(),b)
            finally:os.close(fd)
            store.clear()
            self.assertIsNone(store.open(b.id))
        finally:store.clear()

    def test_rejected_upload_does_not_replace_current(self):
        store=MediaStore()
        try:
            good=store.upload(io.BytesIO(MP4),len(MP4),"video/mp4")
            for data,size,mime in [(b"<html>not media",15,"video/mp4"),(MP4,MAX_MEDIA+1,"video/mp4"),(MP4,len(MP4)+1,"video/mp4"),(MP4,len(MP4),"text/html")]:
                with self.assertRaises(ValueError):store.upload(io.BytesIO(data),size,mime)
            self.assertEqual(store.current(),good)
        finally:store.clear()


class CastRouteTests(unittest.TestCase):
    def setUp(self):
        self.client=Mock(ip="192.168.50.20")
        self.departure=Mock();self.cancel=Mock()
        self.handler=handler_factory(Bridge(self.client),Settings(),"/test/",{"192.168.50.10","192.168.50.20"},"http://192.168.50.10:8080",departure=self.departure,cancel_return=self.cancel)
    def tearDown(self):self.handler.cleanup()

    def req(self,path,body=None,peer="192.168.50.10",method=None,mime="application/json",origin=None,range_=None):
        h=object.__new__(self.handler)
        h.path="/test/"+path;h.client_address=(peer,4000);h.headers=Message()
        h.headers["Host"]="192.168.50.10:8080"
        if origin:h.headers["Origin"]=origin
        if range_:h.headers["Range"]=range_
        if body is not None:
            raw=body if isinstance(body,bytes) else json.dumps(body).encode()
            h.headers["Content-Type"]=mime;h.headers["Content-Length"]=str(len(raw));h.rfile=io.BytesIO(raw)
        h.send_data=Mock();h.send_response=Mock();h.send_header=Mock();h.end_headers=Mock();h.send_error=Mock()
        h.wfile=io.BytesIO()
        getattr(h,"do_"+(method or ("POST" if body is not None else "GET")))()
        return h

    def upload(self):
        h=self.req("studio/cast/upload",MP4,mime="video/mp4")
        status,body,_=h.send_data.call_args.args
        self.assertEqual(status,200)
        return json.loads(body)["media"]["id"]

    def test_host_only_upload_and_private_media_range(self):
        self.assertEqual(self.req("studio/cast/upload",MP4,peer=self.client.ip,mime="video/mp4").send_data.call_args.args[0],404)
        self.assertEqual(self.req("studio/cast/upload",MP4,mime="video/mp4",origin="https://example.com").send_data.call_args.args[0],403)
        id_=self.upload()
        h=self.req("media/"+id_,peer=self.client.ip,range_="bytes=4-11")
        h.send_response.assert_called_once_with(206)
        self.assertEqual(h.wfile.getvalue(),MP4[4:12])
        h.send_header.assert_any_call("Content-Range",f"bytes 4-11/{len(MP4)}")
        h=self.req("media/"+id_,peer=self.client.ip,method="HEAD")
        h.send_response.assert_called_once_with(200)
        self.assertEqual(h.wfile.getvalue(),b"")
        h=self.req("media/"+id_,peer=self.client.ip,range_="bytes=999-")
        h.send_response.assert_called_once_with(416)
        h=self.req("media/"+id_,peer="192.168.50.30")
        self.assertEqual(h.send_data.call_args.args[0],404)
        self.assertEqual(self.req("studio/cast/state",peer=self.client.ip).send_data.call_args.args[0],404)
        self.req("studio/cast/clear",{})
        self.req("media/"+id_).send_error.assert_called_once_with(404)

    def test_tv_player_launch_and_escape(self):
        id_=self.upload()
        self.assertEqual(self.req("studio/cast/open",{"id":"unknown"}).send_data.call_args.args[0],400)
        h=self.req("studio/cast/open",{"id":id_})
        self.assertEqual(h.send_data.call_args.args[0],200)
        self.client.launch.assert_called_once_with(4,"17","http://192.168.50.10:8080/test/player/"+id_)
        self.departure.assert_called_once()
        self.cancel.assert_called_once()
        data=self.req("player/"+id_,peer=self.client.ip).send_data.call_args.args[1]
        self.assertIn(b"Back to Forge",data)
        self.assertIn(("../media/"+id_).encode(),data)

    def test_google_cast_only_explicit_and_no_proxy(self):
        id_=self.upload()
        with patch.object(CastController,"available",return_value=True),patch.object(CastController,"start") as start:
            h=self.req("studio/cast/start",{"id":id_},peer=self.client.ip)
            self.assertEqual(h.send_data.call_args.args[0],404)
            for body in ({"url":"https://192.168.50.20/movie.mp4","mime":"video/mp4"},{"url":"file:///tmp/a","mime":"video/mp4"},{"url":"https://example.com/a","mime":"text/html"}):
                self.assertEqual(self.req("studio/cast/start",body).send_data.call_args.args[0],400)
            start.assert_not_called()
            self.assertEqual(self.req("studio/cast/start",{"id":id_}).send_data.call_args.args[0],200)
            start.assert_called_once_with("http://192.168.50.10:8080/test/media/"+id_,"video/mp4")
        self.client.launch.assert_not_called()


class AdapterTests(unittest.TestCase):
    @patch("forge_cast.require_source")
    def test_controls_only_own_media_session(self,require):
        controller=CastController(Mock(ip="192.168.50.20"),"192.168.50.10")
        status=SimpleNamespace(content_id="https://example.com/video.mp4",player_state="PLAYING",current_time=17,duration=20)
        receiver=Mock(status=SimpleNamespace(app_id="CC1AD845"))
        receiver.media_controller.status=status
        controller._cast=receiver;controller._url=status.content_id
        self.assertEqual(controller.state(),{"state":"playing"})
        controller.control("forward")
        receiver.media_controller.seek.assert_called_once_with(20)
        controller.control("pause")
        receiver.media_controller.pause.assert_called_once()
        status.content_id="https://example.com/another.mp4"
        with self.assertRaises(ValueError):controller.control("stop")
        receiver.media_controller.stop.assert_not_called()
        controller.close()
        require.assert_called_with("192.168.50.20",8009,"192.168.50.10")

    @patch("forge_cast.require_source")
    @patch.object(CastController,"available",return_value=True)
    def test_direct_adapter_connection_no_discovery(self,available,require):
        import sys
        fake=Mock()
        controller=CastController(Mock(ip="192.168.50.20"),"192.168.50.10")
        with patch.dict(sys.modules,{"pychromecast":fake}):
            controller.start("https://example.com/movie.mp4","video/mp4")
            args,kwargs=fake.get_chromecast_from_host.call_args
            self.assertEqual(args[0][:2],("192.168.50.20",8009))
            self.assertEqual(kwargs["tries"],1)
            fake.get_chromecasts.assert_not_called()
            fake.get_chromecast_from_host.return_value.media_controller.play_media.assert_called_once_with("https://example.com/movie.mp4","video/mp4",autoplay=True)
            controller.close()
        require.assert_called_once_with("192.168.50.20",8009,"192.168.50.10")


if __name__=="__main__":unittest.main()
