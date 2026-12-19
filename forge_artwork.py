"""Opt-in private raster artwork cache and VIZIO catalog importer."""
from __future__ import annotations
import base64
import binascii
import concurrent.futures
import json
import os
import stat
import tempfile
import threading
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

CATALOG = "https://scfs.vizio.com/appservice/vizio_apps_prod.json"
ALIASES = {
    "netflix": ("netflix",), "youtube": ("youtube",), "prime": ("prime video", "amazon prime video"),
    "hulu": ("hulu",), "disney": ("disney+",), "apple": ("apple tv+", "apple tv"),
    "max": ("max", "hbo max"), "paramount": ("paramount+",), "peacock": ("peacock",),
    "plex": ("plex",), "watchfree": ("watchfree+", "watchfree"), "vizio": ("vizio home",),
}
MAX_IMAGE = 320_000
MAX_CACHE = 6_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def artwork_url(url):
    """Only known VIZIO-owned HTTPS hostnames. Never follow redirects or accept user URLs."""
    if not isinstance(url, str) or len(url) > 1200 or any(ord(c)<33 for c in url):
        raise ValueError("Invalid artwork address.")
    p=urlsplit(url)
    host=p.hostname or ""
    if p.scheme not in ("http","https") or p.port not in (None,443) or p.username is not None or p.password is not None or not (host=="vizio.com" or host.endswith(".vizio.com")):
        raise ValueError("Artwork origin not allowed.")
    # Upgrade legacy public catalog HTTP image references; never request plain HTTP.
    return urlunsplit(("https",host,p.path,p.query,""))

def raster(raw):
    if not isinstance(raw, bytes) or not 12 <= len(raw) <= MAX_IMAGE:
        raise ValueError("Artwork must be bounded PNG or JPEG.")
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16]==b"IHDR" and len(raw)>=33 and raw.endswith(b"IEND\xaeB`\x82"):
        w,h=int.from_bytes(raw[16:20],"big"),int.from_bytes(raw[20:24],"big")
        if 1<=w<=2048 and 1<=h<=2048:
            return "image/png"
    if raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9"):
        pos=2
        while pos<len(raw)-3 and raw[pos]==255:
            pos+=1
            while pos<len(raw) and raw[pos]==255:pos+=1
            if pos+3>len(raw):break
            marker=raw[pos];pos+=1
            if marker in (0xd9,0xda):break
            size=int.from_bytes(raw[pos:pos+2],"big")
            if size<2 or pos+size>len(raw):break
            if marker in (0xc0,0xc1,0xc2) and size>=8:
                h,w=int.from_bytes(raw[pos+3:pos+5],"big"),int.from_bytes(raw[pos+5:pos+7],"big")
                if raw[pos+2]==8 and 1<=w<=2048 and 1<=h<=2048:return "image/jpeg"
                break
            pos+=size
    raise ValueError("Invalid or oversized raster artwork.")

def decode_image(encoded):
    if not isinstance(encoded,str) or len(encoded) > 428_000:raise ValueError("Artwork too large.")
    try: raw=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error):raise ValueError("Invalid artwork.") from None
    return raw,raster(raw)

def catalog_links(data):
    if not isinstance(data,list):raise ValueError("Unexpected VIZIO catalog format.")
    result={}
    names={name:slug for slug,aliases in ALIASES.items() for name in aliases}
    for item in data[:2500]:
        if not isinstance(item,dict) or not isinstance(item.get("name"),str):continue
        slug=names.get(item["name"].strip().lower())
        info=item.get("mobileAppInfo")
        if not slug or slug in result or not isinstance(info,dict):continue
        try:result[slug]=artwork_url(info.get("app_icon_image_url"))
        except (ValueError,TypeError):continue
    return result

def fetch(url, limit):
    opener=urllib.request.build_opener(NoRedirect)
    req=urllib.request.Request(url,headers={"User-Agent":"VizioForge artwork importer","Accept":"application/json,image/png,image/jpeg"})
    with opener.open(req,timeout=5) as res:
        raw=res.read(limit+1)
        if len(raw)>limit:raise ValueError("Response too large.")
        return raw

class ArtworkStore:
    def __init__(self,path=None):
        self.path=Path(path) if path else None
        self.lock=threading.Lock()
        self.import_lock=threading.Lock()
        self.images={}
        if self.path:
            try:
                fd=os.open(self.path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
                with os.fdopen(fd,"r",encoding="utf-8") as f:
                    info=os.fstat(f.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077 or info.st_size>MAX_CACHE:
                        raise ValueError("Invalid private cache.")
                    data=json.load(f)
                self.images={key:decode_image(value) for key,value in data.items() if key in ALIASES}
            except (OSError,ValueError,TypeError,AttributeError):
                self.images={}

    def _save(self, images):
        if not self.path:return
        fd,tmp=tempfile.mkstemp(prefix=".artwork-",dir=self.path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                os.fchmod(f.fileno(),0o600)
                json.dump({key:base64.b64encode(value[0]).decode("ascii") for key,value in images.items()},f)
                f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def keys(self):
        with self.lock:return sorted(self.images)

    def get(self,slug):
        with self.lock:return self.images.get(slug)

    def set(self,slug,encoded):
        if slug not in ALIASES:raise ValueError("Unknown app.")
        with self.lock:
            updated=dict(self.images)
            if encoded:updated[slug]=decode_image(encoded)
            else:updated.pop(slug,None)
            self._save(updated);self.images=updated

    def refresh(self):
        if not self.import_lock.acquire(blocking=False):raise RuntimeError("Artwork import already running.")
        try:
            links=catalog_links(json.loads(fetch(CATALOG,4_000_000)))
            if not links:raise ValueError("No supported HTTPS logo references returned.")
            def retrieve(pair):
                slug,url=pair
                try:
                    raw=fetch(url,MAX_IMAGE)
                    return slug,(raw,raster(raw))
                except (OSError,ValueError,RuntimeError):
                    return slug,None
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                imported={key:value for key,value in pool.map(retrieve,links.items()) if value}
            with self.lock:
                # Preserve old artwork for unavailable entries.
                updated={**self.images,**imported}
                self._save(updated);self.images=updated
            return len(imported)
        finally:self.import_lock.release()
