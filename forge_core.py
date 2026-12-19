#!/usr/bin/env python3
"""Forge Core: persistent, LAN-only VizioForge host and opt-in wake restoration."""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import signal
import stat
import sys
import tempfile
import threading
import urllib.request
from dataclasses import asdict, dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from forge_sdk import TvClient, NoRedirect, local_tv_ip
from launcher import Bridge, Settings, StudioState, handler_factory, local_address, validate_settings

DEFAULT_PROFILE = Path.home() / ".config" / "vizioforge" / "core.local.json"
STOCK_HOME = (4, "1")
POLL_SECONDS = 5
# Inert content only. No script, external resource, credential, or exploit.
INLINE_PROBE = "data:text/html,%3Chtml%3E%3Cbody%3E%3Ch1%3EVizioForge%20Offline%20Probe%3C%2Fh1%3E%3Cp%3EPress%20Home%20to%20exit.%3C%2Fp%3E%3C%2Fbody%3E%3C%2Fhtml%3E"
EXPECTED_FIELDS = {"schema", "tv", "api_port", "host", "port", "session", "token", "design"}


@dataclass
class Profile:
    tv: str
    api_port: int
    host: str
    port: int
    session: str
    token: str
    design: Settings

    @property
    def origin(self):
        return f"http://{self.host}:{self.port}"

    @property
    def base(self):
        return f"/{self.session}/"

    @property
    def url(self):
        return self.origin + self.base

    def client(self):
        return TvClient(self.tv, self.api_port, self.token)


def parse_profile(data: dict) -> Profile:
    if not isinstance(data, dict) or set(data) != EXPECTED_FIELDS or data["schema"] != 1:
        raise ValueError("Invalid Core profile schema.")
    tv, host = local_tv_ip(data["tv"]), local_tv_ip(data["host"])
    if tv == host or type(data["api_port"]) is not int or data["api_port"] not in (7345, 9000):
        raise ValueError("Invalid TV or API port.")
    if type(data["port"]) is not int or not 1024 <= data["port"] <= 65535:
        raise ValueError("Core requires a fixed unprivileged port.")
    if not isinstance(data["session"], str) or not re.fullmatch(r"[A-Za-z0-9_-]{32}", data["session"]):
        raise ValueError("Invalid private session.")
    if not isinstance(data["token"], str) or not re.fullmatch(r"[\x21-\x7e]{1,512}", data["token"]):
        raise ValueError("Invalid private pairing token.")
    return Profile(tv, data["api_port"], host, data["port"], data["session"], data["token"], validate_settings(data["design"]))


def private_directory(path: Path, create=False):
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Core profile directory must be owned by you, non-symlink, and mode 0700.")


def read_profile(path: Path) -> Profile:
    private_directory(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "r", encoding="utf-8") as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 16384:
            raise ValueError("Core profile must be an owner-only regular file (0600).")
        return parse_profile(json.load(f))


def save_profile(path: Path, profile: Profile, *, new=False):
    private_directory(path.parent, create=new)
    data = {"schema": 1, **asdict(profile)}
    # Profile is created atomically without overwriting an existing pairing on setup.
    fd, temp = tempfile.mkstemp(prefix=".core-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            os.fchmod(f.fileno(), 0o600)
            json.dump(data, f, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        if new:
            os.link(temp, path)
        else:
            os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def classify_app(app):
    if app == STOCK_HOME:
        return "stock-home"
    if app == (4, "17"):
        return "conjure"
    return "other" if app is not None else "unknown"


class WakePolicy:
    """A launch is permitted once after observed standby, then two stock-home samples.

    A lost connection is not evidence of standby. Unknown, active apps, HDMI,
    restart, and a manual return to stock Home must not repeatedly relaunch.
    """
    def __init__(self):
        self.armed = False
        self.home_samples = 0

    def observe(self, power, input_kind="unknown", app_kind="unknown"):
        if power == "standby":
            self.armed, self.home_samples = True, 0
            return False
        if power != "on":
            self.armed, self.home_samples = False, 0
            return False
        if not self.armed:
            return False
        if input_kind != "smartcast" or app_kind != "stock-home":
            self.armed, self.home_samples = False, 0
            return False
        self.home_samples += 1
        if self.home_samples < 2:
            return False
        self.armed, self.home_samples = False, 0
        return True


def watch_wake(bridge: Bridge, url: str, stopped: threading.Event):
    policy = WakePolicy()
    while not stopped.is_set():
        try:
            with bridge.lock:
                client = bridge.client
                power = client.power_state()
                inp = client.current_input() if power == "on" and policy.armed else "unknown"
                app = classify_app(client.current_app()) if power == "on" and policy.armed else "unknown"
                if policy.observe(power, inp, app):
                    # Recheck immediately, rather than overriding a newly selected native app.
                    if (not stopped.is_set() and client.power_state() == "on"
                            and client.current_input() == "smartcast"
                            and classify_app(client.current_app()) == "stock-home"):
                        client.launch(4, "17", url)
                        print("Wake restoration requested; verify on the TV.", flush=True)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
            policy.observe("unknown")
        stopped.wait(POLL_SECONDS)


def setup(path, args):
    private_directory(path.parent, create=True)
    if path.exists() or path.is_symlink():
        raise ValueError("Profile already exists. Stop Core and remove the old profile explicitly before re-pairing.")
    design = validate_settings(json.loads(Path(args.config).read_text()) if args.config else {})
    client = TvClient(args.tv, args.api_port)
    host = local_address(client.ip)
    # Test the requested port before pairing; no service is installed by setup.
    with ThreadingHTTPServer((host, args.port), BaseHTTPRequestHandler):
        pass
    client.pair()
    profile = parse_profile({"schema": 1, "tv": client.ip, "api_port": client.port,
                             "host": host, "port": args.port, "session": secrets.token_urlsafe(24),
                             "token": client.token, "design": asdict(design)})
    save_profile(path, profile, new=True)
    print("Core paired. Private profile saved outside the repository. Run Core to start serving.")


def serve(path, profile, on_wake):
    if local_address(profile.tv) != profile.host:
        raise ValueError("Host address has changed; reserve the original LAN IP or reconfigure Core.")
    bridge = Bridge(profile.client())
    def persist(design):
        updated = Profile(profile.tv, profile.api_port, profile.host, profile.port,
                          profile.session, profile.token, design)
        save_profile(path, updated)
    state = StudioState(profile.design, save=persist)
    server = ThreadingHTTPServer((profile.host, profile.port), BaseHTTPRequestHandler)
    server.daemon_threads = True
    server.RequestHandlerClass = handler_factory(bridge, profile.design, profile.base,
                                                {profile.host, profile.tv}, profile.origin, state)
    stopped = threading.Event()
    def stop(*_):
        stopped.set()
    previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    print("Forge Core serving. Wake restoration: " + ("experimental, enabled" if on_wake else "disabled") + ".", flush=True)
    if on_wake:
        threading.Thread(target=watch_wake, args=(bridge, profile.url, stopped), daemon=True).start()
    try:
        stopped.wait()
    finally:
        server.shutdown()
        server.server_close()
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def open_home(profile):
    if local_address(profile.tv) != profile.host:
        raise ValueError("Host address changed.")
    # Don't switch the TV to a dead URL. Never follow a redirect or send the token to the web host.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(profile.url, timeout=3) as response:
        if response.status != 200 or b'data-demo="false"' not in response.read(65536):
            raise RuntimeError("Forge Core did not return the expected TV page.")
    profile.client().launch(4, "17", profile.url)
    print("Launcher request accepted. Confirm the TV screen.")


def probe(profile):
    client = profile.client()
    def read(fn):
        try:
            return fn()
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
            return "unavailable"
    return {"power": read(client.power_state), "input": read(client.current_input),
            "app": read(lambda: classify_app(client.current_app()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE, help="private profile path (default outside checkout)")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("setup", help="pair interactively, save a private durable profile")
    init.add_argument("--tv", required=True, type=local_tv_ip)
    init.add_argument("--api-port", type=int, choices=(7345, 9000), default=7345)
    init.add_argument("--port", type=int, default=8745)
    init.add_argument("--config", help="optional exported design JSON")
    run = sub.add_parser("run", help="serve continuously; no automatic launch by default")
    run.add_argument("--on-wake", action="store_true", help="experimental, only after confirmed standby and stock Home")
    sub.add_parser("open", help="explicitly launch a running Core instance on the TV")
    sub.add_parser("link", help="print private host Studio URL; do not share")
    sub.add_parser("status", help="read-only, categorized TV state; no IDs or URL")
    sub.add_parser("probe-inline", help="experimental: request inert inline HTML on TV; does not install anything")
    args = parser.parse_args()
    try:
        # Never write a persistent credential profile into this source checkout.
        if args.profile.resolve().is_relative_to(Path(__file__).resolve().parent):
            raise ValueError("Place the Core profile outside the source checkout.")
        if args.command == "setup":
            if not 1024 <= args.port <= 65535:
                raise ValueError("Choose an unprivileged fixed port.")
            setup(args.profile, args)
        else:
            profile = read_profile(args.profile)
            if args.command == "run":
                serve(args.profile, profile, args.on_wake)
            elif args.command == "open":
                open_home(profile)
            elif args.command == "link":
                if not sys.stdout.isatty():
                    raise ValueError("Print the private link only to an interactive terminal.")
                print(profile.url + "studio")
            elif args.command == "status":
                print(json.dumps(probe(profile), indent=2))
            elif args.command == "probe-inline":
                profile.client().launch(4, "17", INLINE_PROBE)
                print("Inline probe request accepted. Observe the TV; press physical Home to exit. Acceptance is not success.")
        return 0
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
        # Exceptions may contain URLs, tokens, paths, or device identifiers.
        print("Core command failed. Check profile permissions, pairing, fixed LAN addresses and service status.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
