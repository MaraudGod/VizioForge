import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import forge_artwork as art
import forge_network as net
import launcher as l

# Minimal JPEG marker fixture; dimensions checked without decoding image content.
JPEG = bytes.fromhex("ffd8ffc0000b080001000101011100ffd9")
ENCODED=base64.b64encode(JPEG).decode()

class NewFeatures(unittest.TestCase):
    def test_crop_roundtrip_and_bounds(self):
        s=l.validate_settings({"photo":ENCODED,"photo_x":12,"photo_y":85,"photo_zoom":160})
        page=l.render_page(s,True)
        self.assertIn(b"object-position:12% 85%",page)
        self.assertIn(b"transform:scale(1.60)",page)
        self.assertEqual(l.validate_settings({}).photo_x,50)
        for key,value in (("photo_x",-1),("photo_y",101),("photo_zoom",251),("photo_zoom",True),("photo_x",1.2)):
            with self.assertRaises(ValueError):l.validate_settings({key:value})

    def test_artwork_migration_persistence_and_globe(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"artwork.local.json"
            store=art.ArtworkStore(p)
            store.set("netflix",ENCODED)
            self.assertEqual(art.ArtworkStore(p).get("netflix"),(JPEG,"image/jpeg"))
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            page=l.render_page(l.Settings(),True,artwork=store.keys())
            self.assertIn(b'src="artwork/netflix"',page)
            self.assertIn(b'class="globe"',page)
            with self.assertRaises(ValueError):store.set("../bad",ENCODED)
            with self.assertRaises(ValueError):store.set("netflix","abc")
            store.set("netflix","")
            self.assertIsNone(art.ArtworkStore(p).get("netflix"))

    def test_catalog_only_vizio_https_assets(self):
        data=[{"name":"Netflix","mobileAppInfo":{"app_icon_image_url":"http://cdn.vizio.com/example.png"}},
              {"name":"Hulu","mobileAppInfo":{"app_icon_image_url":"https://not-vizio.com/example.png"}},
              {"name":"YouTube","mobileAppInfo":{"app_icon_image_url":"https://user@cdn.vizio.com/example.png"}}]
        self.assertEqual(art.catalog_links(data),{"netflix":"https://cdn.vizio.com/example.png"})
        with patch("forge_artwork.fetch",side_effect=[json.dumps(data).encode(),JPEG]):
            store=art.ArtworkStore()
            self.assertEqual(store.refresh(),1)
            self.assertEqual(store.keys(),["netflix"])

    def test_network_bounds_and_results(self):
        m=net.NetworkMeter()
        ticket=m.start()
        with self.assertRaises(ValueError):m.start()
        with self.assertRaises(ValueError):m.take("incorrect","ping")
        for _ in range(5):self.assertEqual(m.take(ticket,"ping"),b"ok")
        with self.assertRaises(ValueError):m.take(ticket,"ping")
        self.assertEqual(len(m.take(ticket,"download")),net.DOWNLOAD)
        m.take(ticket,"upload")
        with self.assertRaises(ValueError):m.finish(ticket,{"latency_ms":-1,"download_mbps":5,"upload_mbps":5})
        result=m.finish(ticket,{"latency_ms":10.0,"download_mbps":30.0,"upload_mbps":10.0})
        self.assertEqual(result["download_mbps"],30)
        self.assertEqual(m.latest(),result)
        with self.assertRaises(ValueError):m.take(ticket,"download")
