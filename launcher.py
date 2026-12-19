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
import ssl
import sys
import threading
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

__version__ = "0.1.0"
WEB = Path(__file__).resolve().parent / "web"
INPUT_PATH = "/menu_native/dynamic/tv_settings/devices/current_input"
INPUTS = {"hdmi1": "HDMI 1", "hdmi2": "HDMI 2", "hdmi3": "HDMI 3"}
THEMES = ("matrix", "amber", "ice")
LAN_NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"))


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


def local_tv_ip(value: str) -> str:
    """Only accept explicit, numeric LAN IPv4 addresses; never follow redirects."""
    address = ipaddress.IPv4Address(value.strip())
    if not any(address in net for net in LAN_NETWORKS):
        raise ValueError("Use the TV's private IPv4 address from its Network Information screen.")
    return str(address)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class TvClient:
    """Fixed-destination SmartCast client. Does not cache, log or transmit credentials elsewhere."""

    def __init__(self, ip: str, port: int = 7345, token: str = ""):
        self.ip = local_tv_ip(ip)
        if port not in (7345, 9000):
            raise ValueError("Supported SmartCast API ports are 7345 and 9000.")
        self.port = port
        self.token = token
        # Retail SmartCast commonly presents a non-matching local certificate.
        # Trust is limited to the owner-specified numeric LAN destination.
        context = ssl._create_unverified_context()
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(context=context),
            NoRedirect(),
        )

    def request(self, path: str, payload: dict | None = None, authenticated: bool = True) -> dict:
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("Invalid API path.")
        headers = {"Content-Type": "application/json"}
        if authenticated and self.token:
            headers["AUTH"] = self.token
        req = urllib.request.Request(
            f"https://{self.ip}:{self.port}{path}",
            data=json.dumps(payload).encode() if payload is not None else None,
            headers=headers,
            method="PUT" if payload is not None else "GET",
        )
        with self.opener.open(req, timeout=10) as response:
            result = json.loads(response.read(1024 * 1024))
        status = result.get("STATUS", {}).get("RESULT")
        if status != "SUCCESS":
            raise RuntimeError("TV rejected request: " + str(status or "unknown")[:80])
        return result

    def pair(self) -> None:
        if not sys.stdin.isatty():
            raise RuntimeError("Interactive PIN pairing requires a Terminal; alternatively provide TV_AUTH in the environment.")
        identity = "VizioForge-" + uuid.uuid4().hex
        reply = self.request("/pairing/start", {"DEVICE_ID": identity, "DEVICE_NAME": "VizioForge"}, False)
        challenge = reply["ITEM"]
        try:
            pin = getpass.getpass("Enter the four-digit PIN displayed on your TV: ")
        except (KeyboardInterrupt, EOFError):
            pin = ""
        if not re.fullmatch(r"[0-9]{4}", pin):
            raise ValueError("Pairing cancelled or PIN invalid. Restart to request a new PIN.")
        response = self.request("/pairing/pair", {
            "DEVICE_ID": identity,
            "CHALLENGE_TYPE": challenge["CHALLENGE_TYPE"],
            "PAIRING_REQ_TOKEN": challenge["PAIRING_REQ_TOKEN"],
            "RESPONSE_VALUE": pin,
        }, False)
        token = response.get("ITEM", {}).get("AUTH_TOKEN")
        if not isinstance(token, str) or not token:
            raise RuntimeError("Pairing did not return an authentication token.")
        self.token = token
        print("Pairing successful. Token retained in memory only.")

    def launch(self, ns: int, app_id: str, message: str = "") -> None:
        self.request("/app/launch", {"VALUE": {"APP_ID": app_id, "NAME_SPACE": ns, "MESSAGE": message}})

    def switch_input(self, cname: str) -> None:
        if cname not in INPUTS:
            raise ValueError("Unsupported input.")
        current = self.request(INPUT_PATH)
        self.request(INPUT_PATH, {"REQUEST": "MODIFY", "VALUE": cname, "HASHVAL": current["ITEMS"][0]["HASHVAL"]})

    def report(self) -> dict:
        return safe_report(self.request("/state/device/deviceinfo", authenticated=False))


def safe_report(result: dict) -> dict:
    """Explicit allowlist. Never return raw TV info, serial, MAC, ESN, DIID, IP or advertising IDs."""
    items = result.get("ITEMS") or [{}]
    info = items[0].get("VALUE") or {}
    system = info.get("SYSTEM_INFO") or {}
    capabilities = info.get("CAPABILITIES") or {}
    binaries = info.get("BINARIES") or {}
    def safe_scalar(value):
        return value if isinstance(value, (str, int, bool)) and len(str(value)) <= 120 else None
    return {
        "model": safe_scalar(info.get("MODEL_NAME") or system.get("MODEL_NAME")),
        "model_group": safe_scalar(system.get("MODEL_GROUP")),
        "firmware": safe_scalar(system.get("VERSION")),
        "api_version": safe_scalar(info.get("API_VERSION")),
        "vizio_os": safe_scalar(binaries.get("VIZIOS")),
        "conjure_version": safe_scalar(binaries.get("CONJURE")),
        "conjure_system_ui": safe_scalar(capabilities.get("CONJURE_SYSTEM_UI")),
    }


@dataclass(frozen=True)
class Settings:
    title: str = "YOUR TV"
    message: str = "Make it yours."
    theme: str = "matrix"


def read_settings(args) -> Settings:
    data = {}
    if args.config:
        data = json.loads(Path(args.config).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Config must be a JSON object.")
        unknown = set(data) - {"title", "message", "theme"}
        if unknown:
            raise ValueError("Unexpected config keys: " + ", ".join(sorted(unknown)))
    title = args.title if args.title is not None else data.get("title", "YOUR TV")
    message = args.message if args.message is not None else data.get("message", "Make it yours.")
    theme = args.theme if args.theme is not None else data.get("theme", "matrix")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 32:
        raise ValueError("Title must contain 1–32 characters.")
    if not isinstance(message, str) or not 1 <= len(message.strip()) <= 180:
        raise ValueError("Message must contain 1–180 characters.")
    if theme not in THEMES:
        raise ValueError("Unknown theme.")
    return Settings(title.strip(), message.strip(), theme)


def render_page(settings: Settings, preview: bool) -> bytes:
    title = settings.title.upper()
    words = title.split(maxsplit=1)
    heading, subheading = words[0], words[1] if len(words) > 1 else ""
    max_line = max(len(heading), len(subheading) + 1)
    title_size = min(7.45, 44 / max(6, max_line))
    tiles = []
    for a in APPS:
        tiles.append(f'<button class="tile" data-action="{html.escape(a.slug)}" style="--accent:{a.accent}" aria-label="{html.escape(a.label)}"><span class="mark" aria-hidden="true">{html.escape(a.mark)}</span><span class="name">{html.escape(a.label)}</span></button>')
    replacements = {
        "__TILES__": "\n".join(tiles),
        "__MODE__": "PREVIEW" if preview else "LOCAL SESSION",
        "__TITLE__": html.escape(title),
        "__HEADING__": html.escape(heading),
        "__SUBHEADING__": html.escape(subheading + "." if subheading else ""),
        "__TITLE_SIZE__": f"{title_size:.2f}",
        "__THEME__": html.escape(settings.theme),
        "__MESSAGE__": html.escape(settings.message),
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
        return f"{label}: TV accepted request. If it does not open, press the physical Home button."


def handler_factory(bridge: Bridge, settings: Settings, base: str, allowed: set[str], origin: str):
    page = render_page(settings, bridge.client is None)
    assets = {
        base: (page, "text/html; charset=utf-8"),
        base + "style.css": ((WEB / "style.css").read_bytes(), "text/css; charset=utf-8"),
        base + "app.js": ((WEB / "app.js").read_bytes(), "text/javascript; charset=utf-8"),
    }
    expected_host = urlsplit(origin).netloc

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"
        def log_message(self, fmt, *args):
            pass  # URL includes a random session capability; avoid logging it.
        def send_data(self, code, data, mime):
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass
        def reply(self, code, ok, message):
            self.send_data(code, json.dumps({"ok": ok, "message": message}).encode(), "application/json")
        def authorized(self):
            return self.client_address[0] in allowed and self.headers.get("Host") == expected_host
        def do_GET(self):
            asset = assets.get(urlsplit(self.path).path)
            if self.authorized() and asset:
                self.send_data(200, *asset)
            else:
                self.send_data(404, b"Not found", "text/plain")
        def do_POST(self):
            if not self.authorized() or urlsplit(self.path).path != base + "action":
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
                if not 1 <= size <= 200:
                    raise ValueError("Invalid request size.")
                data = json.loads(self.rfile.read(size))
                action = data.get("action")
                if not isinstance(action, str):
                    raise ValueError("Invalid action.")
                self.reply(200, True, bridge.action(action))
            except (ValueError, AttributeError, KeyError):
                self.reply(400, False, "Unknown action or unsupported TV response.")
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
    parser.add_argument("--config", help="local JSON containing title, message and theme")
    parser.add_argument("--title", help="custom heading; overrides config")
    parser.add_argument("--message", help="text for the message tile; overrides config")
    parser.add_argument("--theme", choices=THEMES, help="theme; overrides config")
    parser.add_argument("--port", type=int, default=0, help="local server port; zero selects an unused port")
    parser.add_argument("--no-launch", action="store_true", help="serve without launching automatically")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args()
    if args.preview and args.inspect:
        parser.error("Choose either --preview or --inspect.")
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
    print("Local preview:", url, flush=True)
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
