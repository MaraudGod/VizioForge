#!/usr/bin/env python3
"""VizioForge — unofficial, local-first Vizio SmartCast customization toolkit."""
from __future__ import annotations

import argparse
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
from urllib.parse import urlsplit

from forge_sdk import TvClient, safe_report, local_tv_ip, INPUT_PATH, INPUTS, REMOTE_KEYS

__version__ = "0.5.0"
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
    {"id": "amber", "name": "Amber", "description": "Retro terminal", "accent": "#ffca7b", "background": "#100900"},
    {"id": "ice", "name": "Ice", "description": "Cold blue circuits", "accent": "#91d7ff", "background": "#02090f"},
    {"id": "violet", "name": "Violet", "description": "Midnight ultraviolet", "accent": "#cfacff", "background": "#0c0615"},
    {"id": "ember", "name": "Ember", "description": "Red-orange signal", "accent": "#ff9069", "background": "#130805"},
    {"id": "mono", "name": "Mono", "description": "Precision monochrome", "accent": "#e4e8f0", "background": "#080a0c"},
)
APP_SLUGS = tuple(app.slug for app in APPS)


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
class Settings:
    title: str = "YOUR TV"
    message: str = "Make it yours."
    theme: str = "matrix"
    apps: tuple[str, ...] = APP_SLUGS
    websites: tuple[Website, ...] = ()


def validate_settings(data: dict) -> Settings:
    if not isinstance(data, dict):
        raise ValueError("Config must be a JSON object.")
    unknown = set(data) - {"title", "message", "theme", "apps", "websites"}
    if unknown:
        raise ValueError("Unexpected config keys.")
    title = data.get("title", "YOUR TV")
    message = data.get("message", "Make it yours.")
    theme = data.get("theme", "matrix")
    apps = data.get("apps", list(APP_SLUGS))
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 32:
        raise ValueError("Title must contain 1–32 characters.")
    if not isinstance(message, str) or not 1 <= len(message.strip()) <= 180:
        raise ValueError("Message must contain 1–180 characters.")
    if theme not in THEMES:
        raise ValueError("Unknown theme.")
    if not isinstance(apps, (list, tuple)) or len(apps) > len(APP_SLUGS):
        raise ValueError("Apps must be a list of known app names.")
    if any(not isinstance(a, str) or a not in APP_SLUGS for a in apps):
        raise ValueError("Unknown app slug.")
    if len(set(apps)) != len(apps):
        raise ValueError("App shortcuts must not contain duplicates.")
    # Always preserve an escape route to stock VIZIO Home.
    if "vizio" not in apps:
        apps = list(apps) + ["vizio"]
    return Settings(title.strip(), message.strip(), theme, tuple(apps), validate_websites(data.get("websites", [])))


def read_settings(args) -> Settings:
    data = {}
    if args.config:
        data = json.loads(Path(args.config).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Config must be a JSON object.")
    for key in ("title", "message", "theme"):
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
            "apps": [{"id": a.slug, "label": a.label, "mark": a.mark, "accent": a.accent} for a in APPS],
            "inputs": INPUTS,
            "keys": list(REMOTE_KEYS),
        }


def render_page(settings: Settings, preview: bool, resume=False, web_library=False) -> bytes:
    title = settings.title.upper()
    words = title.split(maxsplit=1)
    heading, subheading = words[0], words[1] if len(words) > 1 else ""
    max_line = max(len(heading), len(subheading) + 1)
    title_size = min(7.45, 44 / max(6, max_line))
    tiles = []
    app_index = {a.slug: a for a in APPS}
    for slug in settings.apps:
        a = app_index[slug]
        tiles.append(f'<button class="tile" data-action="{html.escape(a.slug)}" style="--accent:{a.accent}" aria-label="{html.escape(a.label)}"><span class="mark" aria-hidden="true">{html.escape(a.mark)}</span><span class="name">{html.escape(a.label)}</span></button>')
    if web_library:
        heading, subheading, title_size = "FORGE", "WEB", 7.45
        tiles = [f'<button class="tile" data-action="web:{html.escape(site.id)}" style="--accent:var(--bright)" aria-label="{html.escape(site.label)}"><span class="mark" aria-hidden="true">WWW</span><span class="name">{html.escape(site.label)}</span></button>' for site in settings.websites]
        if not tiles:
            tiles = ['<p class="web-empty">No bookmarks yet. Add websites in Forge Studio.</p>']
        quick = '<button class="quick" data-action="return-forge"><span class="qicon">←</span><span>Forge Home</span></button><button class="quick" data-action="vizio"><span class="qicon">V</span><span>VIZIO Home</span></button>'
    else:
        quick = '<button class="quick" data-action="hdmi1"><span class="qicon">01</span><span>HDMI 1</span></button><button class="quick" data-action="hdmi2"><span class="qicon">02</span><span>HDMI 2</span></button><button class="quick" data-action="hdmi3"><span class="qicon">03</span><span>HDMI 3</span></button><button class="quick" data-action="web-library"><span class="qicon">WEB</span><span>Web Library</span></button><button class="quick" data-action="love"><span class="qicon">◆</span><span>Message</span></button>'
    replacements = {
        "__TILES__": "\n".join(tiles),
        "__QUICK__": quick,
        "__SECTION__": "Website bookmarks" if web_library else "Streaming &amp; TV",
        "__SUBTITLE__": "WEB LIBRARY" if web_library else "CUSTOM HOME",
        "__WEB__": "true" if web_library else "false",
        "__MODE__": "PREVIEW" if preview else "LOCAL SESSION",
        "__TITLE__": html.escape(title),
        "__HEADING__": html.escape(heading),
        "__SUBHEADING__": html.escape(subheading + "." if subheading else ""),
        "__TITLE_SIZE__": f"{title_size:.2f}",
        "__THEME__": html.escape(settings.theme),
        "__MESSAGE__": html.escape(settings.message),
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


def handler_factory(bridge: Bridge, settings: Settings, base: str, allowed: set[str], origin: str, state=None, presence=None, departure=None, arrival=None):
    studio = state if state is not None else StudioState(settings)
    expected_host = urlsplit(origin).netloc
    host_ip = urlsplit(origin).hostname
    public_assets = {
        base + "style.css": ((WEB / "style.css").read_bytes(), "text/css; charset=utf-8"),
        base + "app.js": ((WEB / "app.js").read_bytes(), "text/javascript; charset=utf-8"),
    }
    studio_assets = {
        base + "studio": ((WEB / "studio.html").read_bytes(), "text/html; charset=utf-8"),
        base + "studio.css": ((WEB / "studio.css").read_bytes(), "text/css; charset=utf-8"),
        base + "studio.js": ((WEB / "studio.js").read_bytes(), "text/javascript; charset=utf-8"),
    }

    class Handler(BaseHTTPRequestHandler):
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
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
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

        def do_GET(self):
            path = urlsplit(self.path).path
            if not self.authorized():
                self.send_data(404, b"Not found", "text/plain")
                return
            if path in (base, base + "web"):
                if arrival is not None and bridge.client is not None and self.client_address[0] == bridge.client.ip:
                    arrival()
                self.send_data(200, render_page(studio.get(), bridge.client is None, presence is not None, path.endswith("/web")), "text/html; charset=utf-8")
            elif path in public_assets:
                self.send_data(200, *public_assets[path])
            elif self.studio_authorized() and path in (base + "preview", base + "preview-web"):
                self.send_data(200, render_page(studio.get(), True, web_library=path.endswith("preview-web")), "text/html; charset=utf-8")
            elif self.studio_authorized() and path == base + "studio/state":
                self.json_response(200, studio.payload(bridge.client is None))
            elif self.studio_authorized() and path in studio_assets:
                self.send_data(200, *studio_assets[path])
            else:
                self.send_data(404, b"Not found", "text/plain")

        def do_POST(self):
            path = urlsplit(self.path).path
            allowed_host_paths = {base + "preview-action", base + "studio/config", base + "studio/action",
                                  base + "studio/diagnostics", base + "studio/relaunch"}
            presence_route = (path == base + "presence" and presence is not None and bridge.client is not None
                              and self.client_address[0] == bridge.client.ip)
            if not self.authorized() or (path != base + "action" and not presence_route and
                    not (self.studio_authorized() and path in allowed_host_paths)):
                self.reply(404, False, "Not found.")
                return
            supplied_origin = self.headers.get("Origin")
            if supplied_origin and supplied_origin != origin:
                self.reply(403, False, "Origin not allowed.")
                return
            try:
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("Expected JSON.")
                size = int(self.headers.get("Content-Length", "0"))
                limit = 8192 if path == base + "studio/config" else 256
                if not 1 <= size <= limit:
                    raise ValueError("Invalid request size.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Expected object.")
                if presence_route:
                    if data:
                        raise ValueError("Invalid presence message.")
                    presence()
                    self.reply(200, True, "OK")
                elif path == base + "studio/config":
                    updated = studio.update(data)
                    self.json_response(200, {"ok": True, "message": "Design saved to the private Core profile." if studio._save is not None else "Design applied to this session.", "settings": asdict(updated)})
                elif path == base + "studio/diagnostics":
                    self.json_response(200, {"ok": True, "report": bridge.diagnostics()})
                elif path == base + "studio/relaunch":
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
                        result = selected.web_launch(site)
                    elif path == base + "studio/action" and action.startswith("key:"):
                        if action == "key:home" and departure is not None:
                            departure()
                        result = bridge.remote(action[4:])
                    else:
                        if not simulated and departure is not None and (action in bridge.apps or action in INPUTS):
                            departure()
                        result = selected.action(action)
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
    parser.add_argument("--config", help="local JSON containing title, message and theme")
    parser.add_argument("--title", help="custom heading; overrides config")
    parser.add_argument("--message", help="text for the message tile; overrides config")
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
