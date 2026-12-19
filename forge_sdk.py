"""VizioForge Python SDK. Owner-authorized local SmartCast operations only."""
from __future__ import annotations

import getpass
import http.client
import ipaddress
import json
import re
import ssl
import socket
import sys
import urllib.request
import uuid

INPUT_PATH = "/menu_native/dynamic/tv_settings/devices/current_input"
INPUTS = {"hdmi1": "HDMI 1", "hdmi2": "HDMI 2", "hdmi3": "HDMI 3"}
LAN_NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"))
# Established SmartCast mappings; intentionally no factory/service menu keys.
REMOTE_KEYS = {
    "up": (3, 8), "down": (3, 0), "left": (3, 1), "right": (3, 7), "ok": (3, 2),
    "back": (4, 0), "home": (4, 3),
    "volume_down": (5, 0), "volume_up": (5, 1), "mute": (5, 4),
    "input": (7, 1), "channel_down": (8, 0), "channel_up": (8, 1),
}

def local_tv_ip(value: str) -> str:
    """Only accept explicit, numeric LAN IPv4 addresses; never follow redirects."""
    address = ipaddress.IPv4Address(value.strip())
    if not any(address in net for net in LAN_NETWORKS):
        raise ValueError("Use the TV's private IPv4 address from its Network Information screen.")
    return str(address)


class RouteChanged(RuntimeError):
    """Saved local source no longer matches OS routing; don't send credentials."""


def route_source(ip: str, port: int = 7345) -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect((ip, port))
        return sock.getsockname()[0]


def require_source(ip: str, port: int, source: str):
    try:
        matches = route_source(ip, port) == source
    except OSError:
        matches = False
    if not matches:
        raise RouteChanged("Local route does not match the saved host address.")


class SourceHTTPSHandler(urllib.request.HTTPSHandler):
    """Bind the outbound socket to the explicitly approved local host IP."""
    def __init__(self, source: str, context):
        super().__init__(context=context)
        self.source = source

    def https_open(self, req):
        def connection(host, **kwargs):
            return http.client.HTTPSConnection(host, source_address=(self.source, 0), **kwargs)
        return self.do_open(connection, req, context=self._context)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class TvClient:
    """Fixed-destination SmartCast client. Does not cache, log or transmit credentials elsewhere."""

    def __init__(self, ip: str, port: int = 7345, token: str = "", *, timeout: float = 10, source_ip: str | None = None):
        self.ip = local_tv_ip(ip)
        if port not in (7345, 9000):
            raise ValueError("Supported SmartCast API ports are 7345 and 9000.")
        self.port = port
        self.token = token
        if not 1 <= timeout <= 30:
            raise ValueError("API timeout must be between 1 and 30 seconds.")
        self.timeout = timeout
        self.source_ip = local_tv_ip(source_ip) if source_ip is not None else None
        if self.source_ip == self.ip:
            raise ValueError("Host and TV addresses must differ.")
        # Retail SmartCast commonly presents a non-matching local certificate.
        # Trust is limited to the owner-specified numeric LAN destination.
        context = ssl._create_unverified_context()
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            SourceHTTPSHandler(self.source_ip, context) if self.source_ip else urllib.request.HTTPSHandler(context=context),
            NoRedirect(),
        )

    def request(self, path: str, payload: dict | None = None, authenticated: bool = True) -> dict:
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("Invalid API path.")
        if self.source_ip:
            require_source(self.ip, self.port, self.source_ip)
        headers = {"Content-Type": "application/json"}
        if authenticated and self.token:
            headers["AUTH"] = self.token
        req = urllib.request.Request(
            f"https://{self.ip}:{self.port}{path}",
            data=json.dumps(payload).encode() if payload is not None else None,
            headers=headers,
            method="PUT" if payload is not None else "GET",
        )
        with self.opener.open(req, timeout=self.timeout) as response:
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
        print("Pairing successful.")

    def launch(self, ns: int, app_id: str, message: str = "") -> None:
        self.request("/app/launch", {"VALUE": {"APP_ID": app_id, "NAME_SPACE": ns, "MESSAGE": message}})

    def switch_input(self, cname: str) -> None:
        if cname not in INPUTS:
            raise ValueError("Unsupported input.")
        current = self.request(INPUT_PATH)
        self.request(INPUT_PATH, {"REQUEST": "MODIFY", "VALUE": cname, "HASHVAL": current["ITEMS"][0]["HASHVAL"]})

    def send_key(self, name: str) -> None:
        """Request an allowlisted remote button press. Codes vary by TV generation."""
        if name not in REMOTE_KEYS:
            raise ValueError("Unknown remote key.")
        codeset, code = REMOTE_KEYS[name]
        self.request("/key_command/", {"KEYLIST": [{"CODESET": codeset, "CODE": code, "ACTION": "KEYPRESS"}]})

    def power_state(self) -> str:
        """Read power status if the TV API is reachable and paired."""
        response = self.request("/state/device/power_mode")
        value = (response.get("ITEMS") or [{}])[0].get("VALUE")
        if type(value) is int and value in (0, 1):
            return "on" if value == 1 else "standby"
        return "unknown"

    def current_app(self) -> tuple[int, str] | None:
        """Read app identity only, deliberately discarding the MESSAGE (which may contain a private URL)."""
        value = self.request("/app/current").get("ITEM", {}).get("VALUE")
        if not isinstance(value, dict):
            return None
        ns, app = value.get("NAME_SPACE"), value.get("APP_ID")
        if type(ns) is int and isinstance(app, str) and len(app) <= 64:
            return ns, app
        return None

    def current_input(self) -> str:
        """Classify the current input; never return a custom input name."""
        value = (self.request(INPUT_PATH).get("ITEMS") or [{}])[0].get("VALUE")
        if not isinstance(value, str):
            return "unknown"
        if value.upper() in ("CAST", "SMARTCAST", "VIZIO HOME"):
            return "smartcast"
        if value.upper() in ("HDMI-1", "HDMI-2", "HDMI-3", "HDMI-4", "HDMI1", "HDMI2", "HDMI3", "HDMI4", "COMP", "TV", "TUNER"):
            return "other"
        return "unknown"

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
        "airplay_version": safe_scalar(binaries.get("AIRPLAY")),
        "ethernet_capable": capabilities.get("RJ45") if type(capabilities.get("RJ45")) is bool else None,
        "conjure_system_ui": safe_scalar(capabilities.get("CONJURE_SYSTEM_UI")),
    }


