#!/usr/bin/env python3
"""VizioForge — unofficial, local-first Vizio SmartCast customization toolkit."""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import getpass
import html
import ipaddress
import json
import os
import re
import secrets
import socket
import sys
import threading
import urllib.error
from dataclasses import dataclass, asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from forge_artwork import ArtworkStore
from forge_network import NetworkMeter, UPLOAD
from forge_cast import MediaStore, CastController, MIME_TYPES, MAX_MEDIA, CHUNK, media_range

from forge_sdk import TvClient, safe_report, local_tv_ip, INPUT_PATH, INPUTS, REMOTE_KEYS

__version__ = "0.9.0"
WEB = Path(__file__).resolve().parent / "web"
THEMES = ("matrix", "amber", "ice", "violet", "ember", "mono")


@dataclass(frozen=True)
class App:
    slug: str
    label: str
    mark: str
    accent: str
    namespace: int
    app_id: str
    message: str = ""


# Public catalog IDs referenced in docs/PROTOCOL.md; not guaranteed on all TVs.
APPS = (
    App("netflix", "Netflix", "N", "#ff424b", 3, "1"),
    App("youtube", "YouTube", "▶", "#ff4354", 5, "1"),
    App("prime", "Prime Video", "prime", "#61c6ff", 2, "4"),
    App("hulu", "Hulu", "hulu", "#55ef9f", 2, "3"),
    App("disney", "Disney+", "D+", "#8cafff", 2, "75"),
    App("apple", "Apple TV", "tv", "#e5f0f8", 3, "4"),
    App("max", "Max", "max", "#a9a0ff", 2, "128"),
    App("paramount", "Paramount+", "P+", "#70aaff", 2, "37"),
    App("peacock", "Peacock", "● ● ●", "#f5d278", 2, "88"),
    App("plex", "Plex", "❯", "#edbb5a", 2, "9"),
    App("watchfree", "WatchFree+", "WF+", "#55efb4", 2, "22"),
    App("vizio", "VIZIO Home", "V", "#d1e4df", 4, "1"),
)


THEME_GALLERY = (
    {"id": "matrix", "name": "Matrix", "description": "Green data rain", "accent": "#7affad", "background": "#020906"},
    {"id": "amber", "name": "Amber", "description": "Retro oscilloscope", "accent": "#ffca7b", "background": "#100900"},
    {"id": "ice", "name": "Ice", "description": "Drifting crystal flurries", "accent": "#91d7ff", "background": "#02090f"},
    {"id": "violet", "name": "Violet", "description": "Flowing neon aurora", "accent": "#cfacff", "background": "#0c0615"},
    {"id": "ember", "name": "Ember", "description": "Floating fire sparks", "accent": "#ff9069", "background": "#130805"},
    {"id": "mono", "name": "Mono", "description": "Orbiting geometric lines", "accent": "#e4e8f0", "background": "#080a0c"},
)
WEB_TILE = App("web-library", "Web Library", "WWW", "#7affad", 0, "")
LINEUP = APPS + (WEB_TILE,)
APP_SLUGS = tuple(app.slug for app in LINEUP)
MAX_PHOTO_BASE64 = 480_000
MAX_PHOTOS = 6
MAX_DESIGN_BYTES = 3_100_000
MAX_APPS, MAX_QUICK = 24, 16
DEFAULT_QUICK = ("hdmi1", "hdmi2", "hdmi3", "network-test")
QUICK_KEYS = {"tvkey:volume_up": ("Volume +", "+"),
              "tvkey:volume_down": ("Volume −", "−"),
              "tvkey:mute": ("Mute", "×"),
              "tvkey:channel_up": ("Channel +", "↑"),
              "tvkey:channel_down": ("Channel −", "↓"),
              "tvkey:input": ("Input menu", "↔")}
TOOLS = {**{key: (label, str(i+1).zfill(2)) for i,(key,label) in enumerate(INPUTS.items())},
         "network-test": ("Network", "↕"), **QUICK_KEYS}



def photo_bytes(value: str) -> bytes:
    if not isinstance(value, str) or len(value) > MAX_PHOTO_BASE64:
        raise ValueError("Background photo is too large.")
    if not value:
        return b""
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Invalid background photo.") from None
    if len(raw) < 4 or not raw.startswith(b"\xff\xd8\xff") or not raw.endswith(b"\xff\xd9"):
        raise ValueError("Background photo must be JPEG.")
    # Reject oversized decoded dimensions and non-image payloads before TV delivery.
    pos = 2
    while pos < len(raw) - 3:
        if raw[pos] != 0xff:
            break
        pos += 1
        while pos < len(raw) and raw[pos] == 0xff:
            pos += 1
        if pos + 3 > len(raw):
            break
        marker = raw[pos]
        pos += 1
        if marker in (0xd9, 0xda):
            break
        size = int.from_bytes(raw[pos:pos+2], "big")
        if size < 2 or pos + size > len(raw):
            break
        if marker in (0xc0, 0xc1, 0xc2):
            if size < 8 or raw[pos+2] != 8:
                break
            height = int.from_bytes(raw[pos+3:pos+5], "big")
            width = int.from_bytes(raw[pos+5:pos+7], "big")
            if 1 <= width <= 1920 and 1 <= height <= 1920:
                return raw
            break
        pos += size
    raise ValueError("JPEG dimensions or structure are invalid.")


@dataclass(frozen=True)
class Website:
    id: str
    label: str
    url: str


def validate_web_url(url: str) -> str:
    """Accept ordinary HTTPS domain URLs; never fetch, resolve or proxy them."""
    if not isinstance(url, str) or not 1 <= len(url) <= 384:
        raise ValueError("Website URL must be 1–384 characters.")
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url) or chr(92) in url or not url.isascii():
        raise ValueError("Website URL contains invalid characters.")
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if parsed.scheme != "https" or parsed.username is not None or parsed.password is not None or parsed.port not in (None, 443):
        raise ValueError("Use an HTTPS website without credentials or a custom port.")
    if len(host) > 253 or not re.fullmatch(r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z][a-zA-Z0-9-]{1,62}", host):
        raise ValueError("Use a public domain name, not a numeric or local address.")
    if host.lower().split(".")[-1] in {"local", "localhost", "internal", "home", "lan", "test", "invalid", "onion"}:
        raise ValueError("Local and special-use domain names are not supported.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP literals are not supported.")
    return url


def validate_websites(raw) -> tuple[Website, ...]:
    if not isinstance(raw, (list, tuple)) or len(raw) > 12:
        raise ValueError("Use at most 12 websites.")
    result = []
    ids = set()
    for entry in raw:
        if isinstance(entry, Website):
            entry = asdict(entry)
        if not isinstance(entry, dict) or set(entry) != {"id", "label", "url"}:
            raise ValueError("Website needs id, label and url.")
        id_, label = entry["id"], entry["label"]
        if not isinstance(id_, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", id_) or id_ in ids:
            raise ValueError("Website IDs must be unique lowercase slugs.")
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 24 or any(ord(c) < 32 for c in label):
            raise ValueError("Website title must contain 1–24 characters.")
        result.append(Website(id_, label.strip(), validate_web_url(entry["url"])))
        ids.add(id_)
    return tuple(result)


@dataclass(frozen=True)
class Photo:
    image: str
    x: int = 50
    y: int = 50
    zoom: int = 100


@dataclass(frozen=True)
class Settings:
    title: str = "YOUR TV"
    theme: str = "matrix"
    apps: tuple[str, ...] = APP_SLUGS
    websites: tuple[Website, ...] = ()
    photo: str = ""
    motion: bool = True
    return_on_home: bool = False
    photo_x: int = 50
    photo_y: int = 50
    photo_zoom: int = 100
    photos: tuple[Photo, ...] = ()
    photo_motion: bool = False
    photo_interval: int = 20
    quick: tuple[str, ...] = DEFAULT_QUICK
    app_size: int = 3
    quick_size: int = 4
    brand: str = ""
    subtitle: str = "CUSTOM HOME"

    def gallery(self):
        return ((Photo(self.photo, self.photo_x, self.photo_y, self.photo_zoom),) if self.photo else ()) + self.photos


def validate_settings(data: dict) -> Settings:
    if not isinstance(data, dict):
        raise ValueError("Config must be a JSON object.")
    unknown = set(data) - (set(Settings.__dataclass_fields__) | {"message"})
    if unknown:
        raise ValueError("Unexpected config keys.")
    def label(key, default, maximum, allow_empty=False):
        value = data.get(key, default)
        if not isinstance(value,str) or not (0 if allow_empty else 1) <= len(value.strip()) <= maximum or any(ord(c)<32 for c in value):
            raise ValueError("Invalid display label.")
        return value.strip()
    def integer(value, low, high):
        if type(value) is not int or not low <= value <= high:
            raise ValueError("Invalid numeric setting.")
        return value
    def flag(key, default):
        value = data.get(key, default)
        if type(value) is not bool:
            raise ValueError("Invalid preference.")
        return value
    def framing(image,x,y,zoom):
        photo_bytes(image)
        return Photo(image,integer(x,0,100),integer(y,0,100),integer(zoom,100,250))
    title = label("title","YOUR TV",32)
    theme = data.get("theme", "matrix")
    if theme not in THEMES:
        raise ValueError("Unknown theme.")
    websites = validate_websites(data.get("websites", []))
    allowed = set(APP_SLUGS) | set(TOOLS) | {"web:"+w.id for w in websites}
    def shortcuts(key, default, limit):
        values = data.get(key, default)
        if not isinstance(values,(list,tuple)) or len(values)>limit or any(not isinstance(v,str) or v not in allowed for v in values) or len(set(values))!=len(values):
            raise ValueError("Invalid shortcut list.")
        return tuple(values)
    apps = shortcuts("apps",APP_SLUGS,MAX_APPS)
    if "message" in data:
        # Preserve legacy migration only, never force boxes into modern lineups.
        apps += tuple(a for a in ("web-library","vizio") if a not in apps)
        if len(apps)>MAX_APPS: raise ValueError("Too many shortcuts.")
    primary = framing(data.get("photo",""), data.get("photo_x",50),data.get("photo_y",50),data.get("photo_zoom",100))
    extra = data.get("photos", [])
    if not isinstance(extra,(list,tuple)) or len(extra)>MAX_PHOTOS-1 or (extra and not primary.image):
        raise ValueError("Invalid photo gallery.")
    photos=[]
    for entry in extra:
        if isinstance(entry,Photo): entry=asdict(entry)
        if not isinstance(entry,dict) or set(entry)!={"image","x","y","zoom"}:
            raise ValueError("Invalid photo.")
        photo=framing(entry["image"],entry["x"],entry["y"],entry["zoom"])
        if not photo.image: raise ValueError("Empty photo.")
        photos.append(photo)
    return Settings(title,theme,apps,websites,primary.image,flag("motion",True),flag("return_on_home",False),
        primary.x,primary.y,primary.zoom,tuple(photos),flag("photo_motion",False),
        integer(data.get("photo_interval",20),5,120),shortcuts("quick",DEFAULT_QUICK,MAX_QUICK),
        integer(data.get("app_size",3),1,7),integer(data.get("quick_size",4),1,7),
        label("brand","",60,True),label("subtitle","CUSTOM HOME",48,True))


def read_settings(args) -> Settings:
    data = {}
    if args.config:
        data = json.loads(Path(args.config).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Config must be a JSON object.")
    for key in ("title", "theme"):
        value = getattr(args, key)
        if value is not None:
            data[key] = value
    return validate_settings(data)


class StudioState:
    """Validated design changes; optional private persistence for Forge Core."""
    def __init__(self, settings: Settings, save=None):
        self._settings = settings
        self._save = save
        self._lock = threading.Lock()

    def get(self) -> Settings:
        with self._lock:
            return self._settings

    def update(self, data: dict) -> Settings:
        settings = validate_settings(data)
        with self._lock:
            if self._save is not None:
                self._save(settings)
            self._settings = settings
        return settings

    def payload(self, preview: bool) -> dict:
        return {
            "version": __version__,
            "preview": preview,
            "persistent": self._save is not None,
            "settings": asdict(self.get()),
            "themes": THEME_GALLERY,
            "apps": [{"id": a.slug, "label": a.label, "mark": a.mark, "accent": a.accent} for a in LINEUP],
            "inputs": INPUTS,
            "tools": [{"id": key, "label": label, "mark": mark} for key,(label,mark) in TOOLS.items()],
            "keys": list(REMOTE_KEYS),
        }


def render_page(settings: Settings, preview: bool, resume=False, web_library=False, artwork=()) -> bytes:
    title = settings.title.upper()
    words = title.split(maxsplit=1)
    heading, subheading = words[0], words[1] if len(words) > 1 else ""
    max_line = max(len(heading), len(subheading) + 1)
    title_size = min(7.45, 44 / max(6, max_line))
    app_index = {a.slug: a for a in LINEUP}
    web_index = {"web:"+w.id:w.label for w in settings.websites}
    def details(slug):
        if slug in app_index:
            a=app_index[slug]
            return a.label, a.mark, a.accent
        if slug in web_index:
            return web_index[slug], "↗", "var(--bright)"
        label,mark=TOOLS[slug]
        return label,mark,"var(--bright)"
    def tile(slug):
        name,mark,accent=details(slug)
        globe=slug=="web-library" or slug.startswith("web:")
        art_kind="image" if slug in artwork else "globe" if globe else "tool" if slug in TOOLS else "fallback"
        mark=(f'<img class="app-icon" src="artwork/{slug}" alt="">' if art_kind=="image" else
              '<span class="globe" aria-hidden="true"></span>' if globe else html.escape(mark if slug in TOOLS else name))
        return f'<button class="tile" data-art="{art_kind}" data-action="{html.escape(slug)}" style="--accent:{accent}" aria-label="{html.escape(name)}"><span class="mark" aria-hidden="true">{mark}</span><span class="name">{html.escape(name)}</span></button>'
    def quick_tile(slug):
        name,mark,_=details(slug) if slug!="return-forge" else ("Forge Home","←","")
        icon=('<span class="globe" aria-hidden="true"></span>' if slug=="web-library" or slug.startswith("web:") else
              f'<img class="quick-icon" src="artwork/{slug}" alt="">' if slug in artwork else html.escape(mark))
        return f'<button class="quick" data-action="{html.escape(slug)}" aria-label="{html.escape(name)}"><span class="qicon" aria-hidden="true">{icon}</span><span class="quick-name">{html.escape(name)}</span></button>'
    if web_library:
        heading, subheading, title_size = "FORGE", "WEB", 7.45
        tiles = [tile("web:"+site.id) for site in settings.websites] or ['<p class="web-empty">No bookmarks yet. Add websites in Forge Studio.</p>']
        quick = quick_tile("return-forge")+quick_tile("vizio")
    else:
        tiles = [tile(slug) for slug in settings.apps]
        quick = "".join(quick_tile(slug) for slug in settings.quick)
    # Keep a non-tile way to leave Forge even if every box is hidden.
    escape = '' if web_library or "vizio" in settings.apps or "vizio" in settings.quick else '<button class="quick escape-home" data-action="vizio">VIZIO Home</button>'
    gallery = settings.gallery()
    photos = "".join(
        f'<img class="wallpaper-photo{" active" if i==0 else ""}" src="background{"-"+str(i) if i else ""}.jpg?v={hashlib.sha256(p.image.encode()).hexdigest()[:12]}" alt="" style="object-position:{p.x}% {p.y}%;transform-origin:{p.x}% {p.y}%;--crop-scale:{p.zoom/100:.2f};--motion-scale:{p.zoom/100*1.045:.4f};transform:scale({p.zoom/100:.2f})">'
        for i,p in enumerate(gallery))
    replacements = {
        "__TILES__": "\n".join(tiles),
        "__QUICK__": quick,
        "__SECTION__": "Website bookmarks" if web_library else "Streaming &amp; TV",
        "__SUBTITLE__": "WEB LIBRARY" if web_library else html.escape(settings.subtitle),
        "__BRAND__": html.escape(settings.brand or title+" / LOCAL TV"),
        "__ESCAPE__": escape,
        "__APP_HIDDEN__": "" if web_library or tiles else "hidden",
        "__QUICK_HIDDEN__": "" if quick else "hidden",
        "__APP_COLS__": str(6 if web_library else 10-settings.app_size),
        "__QUICK_COLS__": str(2 if web_library else 8-settings.quick_size),
        "__APP_HEIGHT__": str(9+settings.app_size*1.8),
        "__QUICK_HEIGHT__": str(5+settings.quick_size*.7),
        "__PHOTO_INTERVAL__": str(settings.photo_interval),
        "__PHOTO_MOTION__": "true" if settings.photo_motion else "false",
        "__WEB__": "true" if web_library else "false",
        "__MODE__": "PREVIEW" if preview else "LOCAL SESSION",
        "__TITLE__": html.escape(title),
        "__HEADING__": html.escape(heading),
        "__SUBHEADING__": html.escape(subheading + "." if subheading else ""),
        "__TITLE_SIZE__": f"{title_size:.2f}",
        "__THEME__": html.escape(settings.theme),
        "__PHOTO__": '<div id="wallpaper">'+photos+'</div>' if gallery else "",
        "__MOTION__": "true" if settings.motion and not settings.photo else "false",
        "__WIDE__": "true" if not web_library and len(settings.apps) > 12 else "false",
        "__KEYS__": "← ↑ ↓ → NAVIGATE · OK SELECT · BACK FORGE" if web_library else "← ↑ ↓ → NAVIGATE · OK SELECT · HOME VIZIO",
        "__STATUS__": "Choose a website. Back returns to Forge." if web_library else "Select an app or input.",
        "__DEMO__": "true" if preview else "false",
        "__RESUME__": "true" if resume and not preview else "false",
    }
    # Single substitution pass, so text input cannot inject another replacement marker.
    page = (WEB / "index.html").read_text(encoding="utf-8")
    page = re.sub(r"__[A-Z_]+__", lambda match: replacements.get(match.group(), match.group()), page)
    return page.encode("utf-8")


class Bridge:
    def __init__(self, client: TvClient | None):
        self.client = client
        self.lock = threading.Lock()
        self.apps = {app.slug: app for app in APPS}

    def launch_home(self, url: str) -> None:
        if self.client:
            with self.lock:
                self.client.launch(4, "17", url)

    def action(self, action: str) -> str:
        if action in QUICK_KEYS:
            return self.remote(action.split(":",1)[1])
        if action not in self.apps and action not in INPUTS:
            raise ValueError("Unknown action.")
        app = self.apps.get(action)
        label = app.label if app else INPUTS[action]
        if self.client is None:
            return f"Preview: {label} would open on your TV."
        with self.lock:
            if app:
                self.client.launch(app.namespace, app.app_id, app.message)
            else:
                self.client.switch_input(action)
        return f"{label}: TV accepted request. Confirm the result on the physical screen."

    def web_launch(self, website: Website) -> str:
        url = validate_web_url(website.url)
        if self.client is None:
            return f"Preview: {website.label} would open on your TV."
        with self.lock:
            self.client.launch(4, "17", url)
        return f"{website.label}: TV accepted website launch. Confirm rendering."

    def remote(self, key: str) -> str:
        if key not in REMOTE_KEYS:
            raise ValueError("Unknown remote key.")
        label = key.replace("_", " ").title()
        if self.client is None:
            return f"Preview: {label} remote key simulated."
        with self.lock:
            self.client.send_key(key)
        return f"{label}: key request accepted. Behavior depends on firmware."

    def diagnostics(self) -> dict:
        if self.client is None:
            return {"mode": "preview", "version": __version__, "api_reachable": None,
                    "device": None, "power": "not connected", "note": "Preview never contacts a TV."}
        return diagnose_client(self.client, self.lock)


def diagnose_client(client: TvClient, lock=None) -> dict:
    """Privacy-filtered, read-only diagnostic result. No raw responses or exception URLs."""
    lock = lock or threading.Lock()
    report = {"mode": "local TV", "version": __version__, "api_port": client.port,
              "api_reachable": False, "device": None, "power": "not checked"}
    with lock:
        try:
            report["device"] = client.report()
            report["api_reachable"] = True
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, urllib.error.URLError):
            report["note"] = "Device information unavailable; check TV power, IP and API port."
            return report
        if client.token:
            try:
                report["power"] = client.power_state()
            except (ValueError, KeyError, TypeError, OSError, RuntimeError, urllib.error.URLError):
                report["power"] = "unavailable"
        else:
            report["note"] = "Pairing not required for this report; authenticated controls were not tested."
    return report


def handler_factory(bridge: Bridge, settings: Settings, base: str, allowed: set[str], origin: str, state=None, presence=None, departure=None, arrival=None, external=None, cancel_return=None, artwork=None):
    studio = state if state is not None else StudioState(settings)
    art = artwork if artwork is not None else ArtworkStore()
    meter = NetworkMeter()
    expected_host = urlsplit(origin).netloc
    host_ip = urlsplit(origin).hostname
    media = MediaStore()
    casting = CastController(bridge.client, host_ip)
    public_assets = {
        base + "style.css": ((WEB / "style.css").read_bytes(), "text/css; charset=utf-8"),
        base + "network.js": ((WEB / "network.js").read_bytes(), "text/javascript; charset=utf-8"),
        base + "player.js": ((WEB / "player.js").read_bytes(), "text/javascript; charset=utf-8"),
        base + "app.js": ((WEB / "app.js").read_bytes(), "text/javascript; charset=utf-8"),
    }
    studio_assets = {
        base + "studio": ((WEB / "studio.html").read_bytes(), "text/html; charset=utf-8"),
        base + "studio.css": ((WEB / "studio.css").read_bytes(), "text/css; charset=utf-8"),
        base + "cast.js": ((WEB / "cast.js").read_bytes(), "text/javascript; charset=utf-8"),
        base + "studio.js": ((WEB / "studio.js").read_bytes(), "text/javascript; charset=utf-8"),
    }

    class Handler(BaseHTTPRequestHandler):
        @staticmethod
        def cleanup():
            casting.close()
            try:media.clear()
            except ValueError:pass

        protocol_version = "HTTP/1.0"
        def log_message(self, fmt, *args):
            pass  # Never log the random session URL or credentials.

        def send_data(self, code, data, mime):
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            media_policy = "https: 'self'" if urlsplit(self.path).path == base+"studio" else "'self'"
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; media-src "+media_policy+"; frame-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def reply(self, code, ok, message):
            self.json_response(code, {"ok": ok, "message": message})

        def json_response(self, code, result):
            self.send_data(code, json.dumps(result).encode(), "application/json")

        def authorized(self):
            return self.client_address[0] in allowed and self.headers.get("Host") == expected_host

        def studio_authorized(self):
            return self.authorized() and self.client_address[0] == host_ip

        def tv_authorized(self):
            return self.authorized() and bridge.client is not None and self.client_address[0] == bridge.client.ip

        def media_request(self, path, *, head=False, options=False):
            id_ = path[len(base+"media/"):]
            if not self.authorized() or not re.fullmatch(r"[A-Za-z0-9_-]{32}",id_):
                self.send_error(404); return
            opened = media.open(id_)
            if not opened:
                self.send_error(404); return
            item, fd = opened
            try:
                try:
                    start,end,partial = media_range(self.headers.get("Range"),item.size)
                except ValueError:
                    self.send_response(416)
                    self.send_header("Content-Range",f"bytes */{item.size}")
                    self.send_header("Content-Length","0")
                    self.end_headers();return
                self.send_response(204 if options else 206 if partial else 200)
                self.send_header("Content-Type",item.mime)
                self.send_header("Content-Length",str(0 if options else end-start+1))
                self.send_header("Accept-Ranges","bytes")
                self.send_header("Cache-Control","no-store")
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Content-Security-Policy","default-src 'none'; sandbox")
                self.send_header("Referrer-Policy","no-referrer")
                # Only the already-authorized host and paired TV can reach this opaque route.
                self.send_header("Access-Control-Allow-Origin","*")
                self.send_header("Access-Control-Allow-Methods","GET, HEAD, OPTIONS")
                self.send_header("Access-Control-Allow-Headers","Range")
                self.send_header("Access-Control-Expose-Headers","Content-Range, Accept-Ranges, Content-Length")
                if partial and not options:
                    self.send_header("Content-Range",f"bytes {start}-{end}/{item.size}")
                self.end_headers()
                if not head and not options:
                    try:
                        while start<=end:
                            part=os.pread(fd,min(CHUNK,end-start+1),start)
                            if not part:break
                            self.wfile.write(part)
                            start+=len(part)
                    except (OSError,ConnectionResetError,BrokenPipeError):
                        pass
            finally:
                os.close(fd)

        def do_HEAD(self):
            path=urlsplit(self.path).path
            if path.startswith(base+"media/"):self.media_request(path,head=True)
            else:self.send_error(404)

        def do_OPTIONS(self):
            path=urlsplit(self.path).path
            if path.startswith(base+"media/"):self.media_request(path,options=True)
            else:self.send_error(404)

        def cast_source(self, data):
            if set(data)=={"id"}:
                item=media.current()
                if not item or data["id"]!=item.id:raise ValueError("No selected media.")
                return origin+base+"media/"+item.id,item.mime
            if set(data)=={"url","mime"} and data["mime"] in MIME_TYPES:
                # The receiver fetches the source. Forge is never an external media proxy.
                return validate_web_url(data["url"]),data["mime"]
            raise ValueError("Invalid media selection.")

        def do_GET(self):
            parsed = urlsplit(self.path)
            path = parsed.path
            if not self.authorized():
                self.send_data(404, b"Not found", "text/plain")
                return
            if path.startswith(base+"media/"):
                self.media_request(path)
            elif path.startswith(base+"player/"):
                item=media.current()
                if not item or path!=base+"player/"+item.id:
                    self.send_data(404,b"Not found","text/plain");return
                body=(WEB/"player.html").read_text(encoding="utf-8").replace("__MEDIA_ID__",item.id).replace("__MEDIA_TAG__","video" if item.mime=="video/mp4" else "audio")
                self.send_data(200,body.encode(),"text/html; charset=utf-8")
            elif path in (base, base + "web"):
                if arrival is not None and bridge.client is not None and self.client_address[0] == bridge.client.ip:
                    arrival()
                self.send_data(200, render_page(studio.get(), bridge.client is None, presence is not None, path.endswith("/web"),art.keys()), "text/html; charset=utf-8")
            elif path in (base+"network",base+"preview-network"):
                if path.endswith("preview-network") and not self.studio_authorized():
                    self.send_data(404,b"Not found","text/plain");return
                preview = path.endswith("preview-network") or not self.tv_authorized()
                if not preview and arrival is not None:arrival()
                body=(WEB/"network.html").read_text().replace("__DEMO__","true" if preview else "false").replace("__RESUME__","true" if not preview and presence else "false").replace("__THEME__",studio.get().theme)
                self.send_data(200,body.encode(),"text/html; charset=utf-8")
            elif path in (base+"net/ping",base+"net/download"):
                if not self.tv_authorized():
                    self.send_data(404,b"Not found","text/plain");return
                try:
                    ticket=parse_qs(parsed.query).get("ticket",[""])[0]
                    kind=path.rsplit("/",1)[-1]
                    self.send_data(200,meter.take(ticket,kind),"application/octet-stream")
                except ValueError:self.send_data(400,b"Invalid test","text/plain")
            elif path.startswith(base+"artwork/"):
                image=art.get(path[len(base+"artwork/"):])
                if image:self.send_data(200,*image)
                else:self.send_data(404,b"Not found","text/plain")
            elif re.fullmatch(re.escape(base)+r"background(?:-[1-5])?\.jpg",path):
                index = int(path.rsplit("-",1)[-1].split(".")[0]) if path != base+"background.jpg" else 0
                gallery = studio.get().gallery()
                image = photo_bytes(gallery[index].image) if index < len(gallery) else b""
                self.send_data(200 if image else 404, image or b"Not found", "image/jpeg" if image else "text/plain")
            elif path in public_assets:
                self.send_data(200, *public_assets[path])
            elif self.studio_authorized() and path in (base + "preview", base + "preview-web"):
                self.send_data(200, render_page(studio.get(), True, web_library=path.endswith("preview-web"),artwork=art.keys()), "text/html; charset=utf-8")
            elif self.studio_authorized() and path == base + "studio/state":
                self.json_response(200, {**studio.payload(bridge.client is None),"artwork":art.keys()})
            elif self.studio_authorized() and path == base+"studio/cast/state":
                item=media.current()
                self.json_response(200,{"ok":True,"media":asdict(item) if item else None,"google_cast":casting.available(),"paired":bridge.client is not None,"websites":[asdict(w) for w in studio.get().websites],**casting.state()})
            elif self.studio_authorized() and path == base+"studio/network":
                self.json_response(200,{"ok":True,"result":meter.latest()})
            elif self.studio_authorized() and path in studio_assets:
                self.send_data(200, *studio_assets[path])
            else:
                self.send_data(404, b"Not found", "text/plain")

        def do_POST(self):
            parsed=urlsplit(self.path);path=parsed.path
            allowed_host_paths = {base + "preview-action", base + "studio/config", base + "studio/action",
                                  base + "studio/diagnostics", base + "studio/relaunch",base+"studio/artwork",base+"studio/artwork-refresh",base+"studio/network-open",base+"studio/cast/upload",base+"studio/cast/clear",base+"studio/cast/start",base+"studio/cast/control",base+"studio/cast/open"}
            presence_route = (path == base + "presence" and presence is not None and bridge.client is not None
                              and self.client_address[0] == bridge.client.ip)
            net_route=path in (base+"net/start",base+"net/upload",base+"net/finish") and self.tv_authorized()
            if not self.authorized() or (path != base + "action" and not presence_route and not net_route and
                    not (self.studio_authorized() and path in allowed_host_paths)):
                self.reply(404, False, "Not found.")
                return
            supplied_origin = self.headers.get("Origin")
            if supplied_origin and supplied_origin != origin:
                self.reply(403, False, "Origin not allowed.")
                return
            try:
                if path==base+"studio/cast/upload":
                    size=int(self.headers.get("Content-Length","0"))
                    mime=self.headers.get_content_type()
                    if not 12<=size<=MAX_MEDIA or mime not in MIME_TYPES:raise ValueError("Invalid media upload.")
                    connection=getattr(self,"connection",None)
                    if connection:connection.settimeout(20)
                    item=media.upload(self.rfile,size,mime)
                    self.json_response(200,{"ok":True,"media":asdict(item)});return
                if path==base+"net/upload" and net_route:
                    if self.headers.get_content_type()!="application/octet-stream" or int(self.headers.get("Content-Length","0"))!=UPLOAD:
                        raise ValueError("Invalid upload size.")
                    ticket=parse_qs(parsed.query).get("ticket",[""])[0]
                    meter.take(ticket,"upload")
                    if len(self.rfile.read(UPLOAD))!=UPLOAD:raise ValueError("Incomplete upload.")
                    self.reply(200,True,"OK");return
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("Expected JSON.")
                size = int(self.headers.get("Content-Length", "0"))
                limit = MAX_DESIGN_BYTES if path == base+"studio/config" else 512_000 if path == base+"studio/artwork" else 1024 if net_route or path==base+"studio/cast/start" else 256
                if not 1 <= size <= limit:
                    raise ValueError("Invalid request size.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Expected object.")
                if net_route and path==base+"net/start":
                    if data:raise ValueError("Expected empty data.")
                    self.json_response(200,{"ok":True,"ticket":meter.start()})
                elif net_route and path==base+"net/finish":
                    if set(data)!={"ticket","results"} or not isinstance(data["results"],dict):raise ValueError("Invalid results.")
                    self.json_response(200,{"ok":True,"result":meter.finish(data["ticket"],data["results"])})
                elif path==base+"studio/cast/clear":
                    if data:raise ValueError("Expected empty object.")
                    media.clear()
                    self.reply(200,True,"Temporary media cleared.")
                elif path==base+"studio/cast/start":
                    if bridge.client is None:raise ValueError("Connect a TV first.")
                    url,mime=self.cast_source(data)
                    if not casting.available():
                        self.reply(400,False,"Optional Google Cast adapter not installed. Use AirPlay or TV Player.");return
                    if departure is not None:departure()
                    if cancel_return is not None:cancel_return()
                    casting.start(url,mime)
                    self.reply(200,True,"Cast request sent. Confirm playback on the TV or refresh status.")
                elif path==base+"studio/cast/control":
                    if set(data)!={"control"}:raise ValueError("Expected playback control.")
                    casting.control(data["control"])
                    self.reply(200,True,"Playback command requested.")
                elif path==base+"studio/cast/open":
                    item=media.current()
                    if bridge.client is None or not item or data!={"id":item.id}:raise ValueError("Select a local file and pair a TV.")
                    if departure is not None:departure()
                    if cancel_return is not None:cancel_return()
                    bridge.launch_home(origin+base+"player/"+item.id)
                    self.reply(200,True,"TV player requested. Select Play on the TV if required.")
                elif path==base+"studio/artwork":
                    if set(data)!={"slug","image"} or not isinstance(data["image"],str):raise ValueError("Invalid artwork.")
                    art.set(data["slug"],data["image"])
                    self.json_response(200,{"ok":True,"artwork":art.keys()})
                elif path==base+"studio/artwork-refresh":
                    if data:raise ValueError("Expected empty data.")
                    count=art.refresh()
                    self.json_response(200,{"ok":True,"count":count,"artwork":art.keys()})
                elif path==base+"studio/network-open":
                    if cancel_return is not None:cancel_return()
                    bridge.launch_home(origin+base+"network")
                    self.reply(200,True,"Select Run test on the TV." if bridge.client else "Network test requires a paired TV.")
                elif presence_route:
                    if data:
                        raise ValueError("Invalid presence message.")
                    presence()
                    self.reply(200, True, "OK")
                elif path == base + "studio/config":
                    updated = studio.update(data)
                    if not updated.return_on_home and cancel_return is not None:
                        cancel_return()
                    self.json_response(200, {"ok": True, "message": "Design saved to the private Core profile." if studio._save is not None else "Design applied to this session.", "settings": asdict(updated)})
                elif path == base + "studio/diagnostics":
                    self.json_response(200, {"ok": True, "report": bridge.diagnostics()})
                elif path == base + "studio/relaunch":
                    if cancel_return is not None:
                        cancel_return()
                    bridge.launch_home(origin + base)
                    self.reply(200, True, "Preview refreshed." if bridge.client is None else "TV accepted launcher request. Confirm the screen.")
                else:
                    action = data.get("action")
                    if not isinstance(action, str):
                        raise ValueError("Invalid action.")
                    simulated = path == base + "preview-action"
                    selected = Bridge(None) if simulated else bridge
                    if action.startswith("web:"):
                        site = next((w for w in studio.get().websites if w.id == action[4:]), None)
                        if site is None:
                            raise ValueError("Unknown website bookmark.")
                        if not simulated and departure is not None:
                            departure()
                        if not simulated and cancel_return is not None:
                            cancel_return()
                        result = selected.web_launch(site)
                        if not simulated and external is not None and studio.get().return_on_home:
                            external((4, "17"), origin + base + ("" if data.get("source")=="home" else "web"))
                    elif path == base + "studio/action" and action.startswith("key:"):
                        if action == "key:home" and departure is not None:
                            departure()
                        if action in ("key:home", "key:input") and cancel_return is not None:
                            cancel_return()
                        result = bridge.remote(action[4:])
                    else:
                        if not simulated and departure is not None and (action in bridge.apps or action in INPUTS):
                            departure()
                        if not simulated and cancel_return is not None and (action in bridge.apps or action in INPUTS):
                            cancel_return()
                        result = selected.action(action)
                        if not simulated and external is not None and studio.get().return_on_home and action in bridge.apps and action != "vizio":
                            app = bridge.apps[action]
                            external((app.namespace, app.app_id), origin + base)
                    self.reply(200, True, result)
            except (ValueError, AttributeError, KeyError, TypeError):
                self.reply(400, False, "Invalid action or configuration.")
            except (RuntimeError, OSError, urllib.error.URLError):
                self.reply(502, False, "TV request failed. Check the TV and try again.")
    return Handler


def local_address(tv_ip: str) -> str:
    # Determine route's source IP without broadcasting or probing any other device.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect((tv_ip, 7345))
        return sock.getsockname()[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tv", default=os.environ.get("TV_IP"), help="TV's private IPv4 address")
    parser.add_argument("--api-port", type=int, choices=(7345, 9000), default=7345)
    parser.add_argument("--preview", action="store_true", help="local browser demo; never contacts a TV")
    parser.add_argument("--inspect", action="store_true", help="read-only privacy-safe compatibility report")
    parser.add_argument("--diagnose", action="store_true", help="read-only structured diagnostics; no pairing required")
    parser.add_argument("--config", help="local JSON containing a launcher design")
    parser.add_argument("--title", help="custom heading; overrides config")
    parser.add_argument("--message", help=argparse.SUPPRESS)  # legacy option ignored
    parser.add_argument("--theme", choices=THEMES, help="theme; overrides config")
    parser.add_argument("--port", type=int, default=0, help="local server port; zero selects an unused port")
    parser.add_argument("--no-launch", action="store_true", help="serve without launching automatically")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args()
    if sum((args.preview, args.inspect, args.diagnose)) > 1:
        parser.error("Choose one of --preview, --inspect or --diagnose.")
    try:
        settings = read_settings(args)
        if args.preview:
            bind, client = "127.0.0.1", None
        else:
            address = args.tv
            if not address and sys.stdin.isatty():
                address = input("TV IPv4 address (Settings > System Information > Network): ")
            if not address:
                parser.error("Provide --tv with your TV's private IPv4 address.")
            client = TvClient(address, args.api_port, os.environ.get("TV_AUTH", ""))
            if args.inspect:
                print(json.dumps(client.report(), indent=2))
                return 0
            if args.diagnose:
                report = diagnose_client(client)
                print(json.dumps(report, indent=2))
                return 0 if report["api_reachable"] else 1
            if not client.token:
                client.pair()
            bind = local_address(client.ip)
        bridge = Bridge(client)
        base = "/" + secrets.token_urlsafe(24) + "/"
        # Choose a free port before building the handler's exact Host/Origin checks.
        server = ThreadingHTTPServer((bind, args.port), BaseHTTPRequestHandler)
        server.daemon_threads = True
        origin = f"http://{bind}:{server.server_port}"
        server.RequestHandlerClass = handler_factory(bridge, settings, base, {bind, client.ip} if client else {bind}, origin)
        url = origin + base
    except (ValueError, KeyError, OSError, RuntimeError, urllib.error.URLError) as exc:
        print(f"Startup failed: {exc}", file=sys.stderr)
        return 1

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"\nVizioForge {__version__} — {settings.title}", flush=True)
    print("Forge Studio (host browser):", url + "studio", flush=True)
    print("TV launcher:", url, flush=True)
    print("Preview only. No TV contact." if client is None else "Keep this host awake, on the same LAN, and do not expose this URL.", flush=True)

    def launch():
        try:
            bridge.launch_home(url)
            print("TV accepted launcher request. Confirm on the screen.", flush=True)
        except (OSError, RuntimeError, urllib.error.URLError, ValueError):
            print("Launcher request failed. Confirm network, pairing, API port and compatibility.", flush=True)

    if client and not args.no_launch:
        launch()
    try:
        if sys.stdin.isatty():
            while True:
                cmd = input("\nEnter = relaunch TV Home; q = stop server: ").strip().lower()
                if cmd == "q":
                    break
                if client:
                    launch()
        else:
            threading.Event().wait()
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        server.shutdown()
        server.server_close()
        server.RequestHandlerClass.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
