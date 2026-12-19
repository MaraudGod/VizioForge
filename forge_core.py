#!/usr/bin/env python3
"""Forge Core: persistent, LAN-only VizioForge host and opt-in wake restoration."""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import socket
import errno
import signal
import stat
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from forge_sdk import TvClient, NoRedirect, RouteChanged, local_tv_ip, require_source, route_source
from forge_artwork import ArtworkStore
from launcher import Bridge, Settings, StudioState, handler_factory, local_address, validate_settings

DEFAULT_PROFILE = Path.home() / ".config" / "vizioforge" / "core.local.json"
STOCK_HOME = (4, "1")
POLL_SECONDS = 5
WAKE_SETTLE_SECONDS = 45
RECONNECT_MIN_SECONDS = 20
RECONNECT_MIN_FAILURES = 3
PRESENCE_MAX_AGE = 14
RESUME_TRANSITION_SECONDS = 30
RESUME_STARTUP_SECONDS = 60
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

    def client(self, *, timeout=10):
        return TvClient(self.tv, self.api_port, self.token, timeout=timeout, source_ip=self.host)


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
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 3_300_000:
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
    """Bounded one-shot restore after confirmed standby and stock Home."""
    def __init__(self):
        self.armed = False
        self.home_samples = 0
        self.deadline = None
        self.state = "idle"

    def reset(self, reason="idle"):
        self.armed = False
        self.home_samples = 0
        self.deadline = None
        self.state = reason

    def observe(self, power, input_kind="unknown", app_kind="unknown", *, now=None):
        now = time.monotonic() if now is None else now
        if power == "standby":
            self.armed, self.home_samples = True, 0
            self.deadline = now + WAKE_SETTLE_SECONDS
            self.state = "confirmed standby"
            return False
        if not self.armed:
            return False
        if now > self.deadline:
            self.reset("wake window expired")
            return False
        if power == "transport-unavailable":
            # A transient startup outage may occur only AFTER explicit standby.
            self.home_samples = 0
            self.state = "waiting for TV during wake"
            return False
        if power != "on":
            self.reset("wake canceled: unknown power or route")
            return False
        if input_kind == "other" or app_kind in ("other", "conjure"):
            self.reset("wake canceled: non-stock input or app")
            return False
        if input_kind != "smartcast" or app_kind != "stock-home":
            # Firmware may briefly report unknown while its UI comes online.
            # Never launch on unknown; only wait within the bounded window.
            self.home_samples = 0
            self.state = "waiting for stock Home"
            return False
        self.home_samples += 1
        if self.home_samples < 2:
            self.state = "stock Home observed; confirming"
            return False
        self.reset("stock Home confirmed")
        return True


def watch_wake(bridge: Bridge, probe_client: TvClient, url: str, stopped: threading.Event):
    policy = WakePolicy()
    last_state = None
    while not stopped.is_set():
        try:
            power = probe_client.power_state()
            inp = probe_client.current_input() if power == "on" and policy.armed else "unknown"
            app = classify_app(probe_client.current_app()) if power == "on" and policy.armed else "unknown"
            ready = policy.observe(power, inp, app)
            if ready:
                # Recheck immediately and never retry an ambiguous/rejected launch.
                with bridge.lock:
                    if (not stopped.is_set() and probe_client.power_state() == "on"
                            and probe_client.current_input() == "smartcast"
                            and classify_app(probe_client.current_app()) == "stock-home"):
                        bridge.client.launch(4, "17", url)
                        policy.state = "Wake restoration requested; verify on the TV."
                    else:
                        policy.state = "wake canceled: stock Home no longer confirmed"
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as exc:
            if isinstance(exc, RouteChanged):
                policy.reset("wake paused: LAN route changed")
            elif transport_unavailable(exc) and policy.armed:
                policy.observe("transport-unavailable")
            elif policy.armed:
                policy.reset("wake canceled: API state read failed")
            else:
                policy.state = "TV not confirmed reachable"
        if policy.state != last_state:
            print("Forge Core wake: " + policy.state, flush=True)
            last_state = policy.state
        stopped.wait(POLL_SECONDS)


class ReconnectPolicy:
    """Opt-in, one-shot restore after a sustained API outage and stock Home.

    A reconnect is NOT proof of a power cycle. A longer network outage followed
    by stock Home can also qualify, which is why the mode is explicit opt-in.
    """
    def __init__(self):
        self.seen_on = False
        self.first_failure = None
        self.failures = 0
        self.armed = False
        self.home_samples = 0

    def reset(self, *, seen_on=False):
        self.seen_on = seen_on
        self.first_failure = None
        self.failures = 0
        self.armed = False
        self.home_samples = 0

    def observe(self, power, now, input_kind="unknown", app_kind="unknown"):
        if power == "transport-unavailable":
            if self.home_samples:
                # Connection flapped while recovering: cancel this attempt.
                self.reset()
                return False
            if not self.seen_on:
                return False
            if self.first_failure is None:
                self.first_failure = now
            self.failures += 1
            if self.failures >= RECONNECT_MIN_FAILURES and now - self.first_failure >= RECONNECT_MIN_SECONDS:
                self.armed = True
            return False
        if power != "on":
            # Rejected authentication, unknown state, or real standby is not
            # the reconnect signal. Standby-capable TVs can use --on-wake.
            self.reset()
            return False
        if not self.armed:
            self.reset(seen_on=True)
            return False
        if input_kind != "smartcast" or app_kind != "stock-home":
            self.reset(seen_on=True)
            return False
        self.home_samples += 1
        if self.home_samples < 2:
            return False
        self.reset(seen_on=True)
        return True


def transport_unavailable(exc):
    """Only connection-level errors count; API/HTTP failures don't."""
    if isinstance(exc, urllib.error.HTTPError):
        return False
    if isinstance(exc, urllib.error.URLError):
        exc = exc.reason
    return isinstance(exc, (TimeoutError, ConnectionError)) or (
        isinstance(exc, OSError) and exc.errno in (
            errno.EHOSTUNREACH, errno.ENETUNREACH, errno.ENETDOWN,
            errno.ECONNREFUSED, errno.ECONNRESET, errno.ETIMEDOUT, errno.EPIPE
        ))


def watch_reconnect(bridge: Bridge, probe_client: TvClient, url: str, stopped: threading.Event):
    policy = ReconnectPolicy()
    route_paused = False
    while not stopped.is_set():
        try:
            power = probe_client.power_state()
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as exc:
            if isinstance(exc, RouteChanged):
                if not route_paused:
                    print("TV route changed: automatic restoration paused. Check VPN LAN access.", flush=True)
                route_paused = True
                policy.reset()
                stopped.wait(POLL_SECONDS)
                continue
            was_armed = policy.armed
            policy.observe("transport-unavailable" if transport_unavailable(exc) else "unknown", time.monotonic())
            if policy.armed and not was_armed:
                print("Sustained TV API outage detected; waiting for stock Home after reconnect.", flush=True)
        else:
            route_paused = False
            try:
                was_seen = policy.seen_on
                was_armed = policy.armed
                inp = probe_client.current_input() if power == "on" and policy.armed else "unknown"
                app = classify_app(probe_client.current_app()) if power == "on" and policy.armed else "unknown"
                ready = policy.observe(power, time.monotonic(), inp, app)
                if power == "on" and not was_seen:
                    print("TV is reachable; monitoring for a sustained outage.", flush=True)
                if ready:
                    # Re-check under the live bridge lock; never wake the TV,
                    # switch inputs, or retry a rejected launch automatically.
                    with bridge.lock:
                        if (not stopped.is_set() and probe_client.power_state() == "on"
                                and probe_client.current_input() == "smartcast"
                                and classify_app(probe_client.current_app()) == "stock-home"):
                            bridge.client.launch(4, "17", url)
                            print("Reconnect restoration requested; verify on the TV.", flush=True)
                        else:
                            print("Reconnect restoration skipped: stock Home no longer confirmed.", flush=True)
                elif was_armed and not policy.armed:
                    print("Reconnect restoration skipped: stock Home not confirmed.", flush=True)
            except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
                policy.reset()
        stopped.wait(POLL_SECONDS)


class SessionPresence:
    """Single RAM-only timestamp, only updated by the TV's private page."""
    def __init__(self):
        self._lock = threading.Lock()
        self._last = None
        self._enabled = True
        self._generation = 0

    def invalidate(self):
        with self._lock:
            self._enabled = False
            self._last = None
            self._generation += 1

    def activate(self):
        with self._lock:
            self._enabled = True

    def generation(self):
        with self._lock:
            return self._generation

    def mark(self):
        with self._lock:
            if self._enabled:
                self._last = time.monotonic()

    def fresh(self, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            return self._last is not None and 0 <= now - self._last <= PRESENCE_MAX_AGE


class ResumePolicy:
    """One-shot recovery of an observed local launcher session.

    Unknown foreground state is ambiguous, so this is separate opt-in policy
    and only follows recent own-page evidence plus a real standby or long outage.
    """
    def __init__(self):
        self.reset()

    def reset(self, state="waiting for this launcher session"):
        self.last_active = None
        self.loss_start = None
        self.loss_count = 0
        self.armed = False
        self.deadline = None
        self.candidate = None
        self.samples = 0
        self.state = state

    def observe(self, power, now, inp="unknown", app="unknown", fresh=False):
        # A healthy own page plus a confirmed on/conjure sample establishes ownership.
        if power == "on" and inp == "smartcast" and app == "conjure" and fresh:
            self.reset("own launcher session observed; monitoring")
            self.last_active = now
            return None
        if power == "on" and (inp == "other" or app == "other"):
            self.reset("resume canceled: native app or input")
            return None
        if self.armed:
            if power == "standby":
                self.deadline = None
                self.samples = 0
                self.candidate = None
                self.state = "standby confirmed; waiting for power on"
                return None
            if power in ("transport-unavailable", "unknown"):
                if self.deadline is not None and now > self.deadline:
                    self.reset("resume window expired")
                else:
                    self.samples = 0
                    self.candidate = None
                    self.state = "waiting for TV during resume"
                return None
            if power != "on":
                self.reset("resume canceled: invalid state")
                return None
            if self.deadline is None:
                self.deadline = now + RESUME_STARTUP_SECONDS
            if now > self.deadline:
                self.reset("resume window expired")
                return None
            if fresh:
                self.reset("page still responding; no relaunch")
                return None
            if app == "conjure":
                self.reset("resume canceled: another or unidentified Conjure session")
                return None
            if inp != "smartcast" or app not in ("stock-home", "unknown"):
                self.samples = 0
                self.candidate = None
                self.state = "waiting for SmartCast startup state"
                return None
            if app != self.candidate:
                self.candidate, self.samples = app, 0
            self.samples += 1
            minimum = 3 if app == "unknown" else 2
            self.state = f"resume candidate: {app} ({self.samples}/{minimum})"
            if self.samples < minimum:
                return None
            self.reset("resume candidate confirmed")
            return app
        # A successful but ambiguous power response may precede network loss.
        # Only keep evidence from a recent known active session, never arm on its own.
        if self.last_active is None:
            return None
        if power == "standby" and now - self.last_active <= RESUME_TRANSITION_SECONDS:
            self.armed = True
            self.state = "standby confirmed; waiting for power on"
            return None
        if power == "transport-unavailable":
            if self.loss_start is None:
                if now - self.last_active > RESUME_TRANSITION_SECONDS:
                    self.reset("resume canceled: session evidence expired")
                    return None
                self.loss_start = now
            self.loss_count += 1
            self.state = "API unavailable after own session; measuring outage"
            if self.loss_count >= RECONNECT_MIN_FAILURES and now - self.loss_start >= RECONNECT_MIN_SECONDS:
                self.armed = True
                self.state = "session outage confirmed; waiting for power on"
            return None
        if power == "unknown":
            self.loss_start = None
            self.loss_count = 0
            if now - self.last_active > RESUME_TRANSITION_SECONDS:
                self.reset("resume canceled: session evidence expired")
            else:
                self.state = "observed transitional power state"
            return None
        if power == "on" and inp in ("smartcast", "unknown") and app == "unknown" and now - self.last_active <= RESUME_TRANSITION_SECONDS:
            self.loss_start = None
            self.loss_count = 0
            self.state = "observed transitional app state"
            return None
        if power == "on":
            self.reset("resume idle: own launcher not confirmed")
            return None
        self.reset("resume canceled: unrecognized state")
        return None


def watch_resume(bridge: Bridge, client: TvClient, presence: SessionPresence, url: str, stopped: threading.Event):
    policy = ResumePolicy()
    last_state = None
    generation = presence.generation()
    while not stopped.is_set():
        if generation != presence.generation():
            generation = presence.generation()
            policy.reset("resume paused: left Forge")
        try:
            power = client.power_state()
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as exc:
            if isinstance(exc, RouteChanged):
                policy.reset("resume paused: LAN route changed")
            elif transport_unavailable(exc):
                policy.observe("transport-unavailable", time.monotonic())
            else:
                policy.reset("resume canceled: power state rejected")
        else:
            try:
                inp = client.current_input() if power == "on" else "unknown"
                app = classify_app(client.current_app()) if power == "on" else "unknown"
                now = time.monotonic()
                ready = policy.observe(power, now, inp, app, presence.fresh(now))
                if ready is not None:
                    with bridge.lock:
                        if (not stopped.is_set() and client.power_state() == "on"
                                and client.current_input() == "smartcast"
                                and classify_app(client.current_app()) == ready
                                and not presence.fresh()
                                and generation == presence.generation()):
                            bridge.client.launch(4, "17", url)
                            policy.state = "Resume launch requested; verify on the TV."
                        else:
                            policy.state = "resume canceled: final check changed"
            except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
                policy.reset("resume canceled: state read or launch failed")
        if policy.state != last_state:
            print("Forge Resume: " + policy.state, flush=True)
            last_state = policy.state
        stopped.wait(POLL_SECONDS)


class ReturnTracker:
    """One-shot, opt-in recovery only after a Forge-launched destination exits to stock Home."""
    def __init__(self):
        self.lock = threading.Lock()
        self.ticket = 0
        self.target = None
        self.url = None

    def cancel(self, ticket=None):
        with self.lock:
            if ticket is not None and ticket != self.ticket:
                return
            self.ticket += 1
            self.target = self.url = None

    def arm(self, target, url):
        with self.lock:
            self.ticket += 1
            self.target, self.url = target, url
            self.started = time.monotonic()
            self.seen = False
            self.samples = 0
            self.unknown_since = None

    def snapshot(self):
        with self.lock:
            return self.ticket if self.target is not None else None

    def observe(self, ticket, power, inp, app, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            if self.target is None or ticket != self.ticket:
                return False
            if power != "on" or inp == "other" or now - self.started > 8 * 3600:
                self.target = self.url = None
                return False
            if inp != "smartcast" or app is None:
                self.samples = 0
                if self.unknown_since is None:
                    self.unknown_since = now
                if now - self.unknown_since > 15:
                    self.target = self.url = None
                return False
            self.unknown_since = None
            if app == self.target:
                self.seen = True
                self.samples = 0
                return False
            if app == STOCK_HOME and self.seen:
                self.samples += 1
                return self.samples >= 2
            if not self.seen and now - self.started <= 45:
                return False
            self.target = self.url = None
            return False

    def consume(self, ticket):
        with self.lock:
            if self.target is None or ticket != self.ticket or self.samples < 2:
                return None
            url = self.url
            self.target = self.url = None
            return url


def watch_return(bridge, client, tracker, stopped):
    while not stopped.is_set():
        ticket = tracker.snapshot()
        if ticket is not None:
            try:
                power = client.power_state()
                inp = client.current_input() if power == "on" else "unknown"
                app = client.current_app() if inp == "smartcast" else None
                if tracker.observe(ticket, power, inp, app):
                    with bridge.lock:
                        if (not stopped.is_set() and client.power_state() == "on"
                                and client.current_input() == "smartcast"
                                and client.current_app() == STOCK_HOME):
                            url = tracker.consume(ticket)
                            if url is not None:
                                bridge.client.launch(4, "17", url)
                                print("Forge Return: launcher requested after confirmed stock Home.", flush=True)
                        else:
                            tracker.cancel(ticket)
            except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
                tracker.cancel(ticket)
        stopped.wait(3)



def setup(path, args):
    private_directory(path.parent, create=True)
    if path.exists() or path.is_symlink():
        raise ValueError("Profile already exists. Stop Core and remove the old profile explicitly before re-pairing.")
    design = validate_settings(json.loads(Path(args.config).read_text()) if args.config else {})
    client = TvClient(args.tv, args.api_port)
    host = local_tv_ip(route_source(client.ip, client.port))
    client = TvClient(client.ip, client.port, source_ip=host)
    # Test the requested port before pairing; no service is installed by setup.
    with ThreadingHTTPServer((host, args.port), BaseHTTPRequestHandler):
        pass
    client.pair()
    profile = parse_profile({"schema": 1, "tv": client.ip, "api_port": client.port,
                             "host": host, "port": args.port, "session": secrets.token_urlsafe(24),
                             "token": client.token, "design": asdict(design)})
    save_profile(path, profile, new=True)
    print("Core paired. Private profile saved outside the repository. Run Core to start serving.")


def serve(path, profile, on_wake, on_reconnect=False, resume_session=False):
    require_source(profile.tv, profile.api_port, profile.host)
    bridge = Bridge(profile.client())
    def persist(design):
        updated = Profile(profile.tv, profile.api_port, profile.host, profile.port,
                          profile.session, profile.token, design)
        save_profile(path, updated)
    state = StudioState(profile.design, save=persist)
    presence = SessionPresence() if resume_session else None
    server = ThreadingHTTPServer((profile.host, profile.port), BaseHTTPRequestHandler)
    server.daemon_threads = True
    tracker = ReturnTracker()
    def arrived():
        tracker.cancel()
        if presence:
            presence.activate()
    server.RequestHandlerClass = handler_factory(bridge, profile.design, profile.base,
                                                {profile.host, profile.tv}, profile.origin, state, presence.mark if presence else None,
                                                presence.invalidate if presence else None,
                                                arrived, tracker.arm, tracker.cancel, ArtworkStore(path.with_name(path.stem+".artwork.local.json")))
    stopped = threading.Event()
    stopping = False
    def stop(*_):
        nonlocal stopping
        stopping = True
    previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    threading.Thread(target=watch_return, args=(bridge, profile.client(timeout=3), tracker, stopped), daemon=True).start()
    mode = "session resume (experimental)" if resume_session else "reconnect (experimental)" if on_reconnect else "confirmed standby (experimental)" if on_wake else "disabled"
    print("Forge Core serving. Automatic restoration: " + mode + ".", flush=True)
    if on_wake:
        threading.Thread(target=watch_wake, args=(bridge, profile.client(timeout=3), profile.url, stopped), daemon=True).start()
    elif on_reconnect:
        threading.Thread(target=watch_reconnect, args=(bridge, profile.client(timeout=3), profile.url, stopped), daemon=True).start()
    elif resume_session:
        print("Forge Resume: allows recovery from an unknown app after a known own-page session; explicit opt-in.", flush=True)
        threading.Thread(target=watch_resume, args=(bridge, profile.client(timeout=3), presence, profile.url, stopped), daemon=True).start()
    try:
        while not stopping:
            stopped.wait(0.5)
    finally:
        stopped.set()
        server.shutdown()
        server.server_close()
        server.RequestHandlerClass.cleanup()
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def open_home(profile):
    require_source(profile.tv, profile.api_port, profile.host)
    # Don't switch the TV to a dead URL. Never follow a redirect or send the token to the web host.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(profile.url, timeout=3) as response:
        if response.status != 200 or b'data-demo="false"' not in response.read(65536):
            raise RuntimeError("Forge Core did not return the expected TV page.")
    profile.client().launch(4, "17", profile.url)
    print("Launcher request accepted. Confirm the TV screen.")


def probe(profile):
    client = profile.client(timeout=3)
    def read(fn):
        try:
            return fn()
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
            return "unavailable"
    power = read(client.power_state)
    if power == "unavailable":
        return {"power": power, "input": "unavailable", "app": "unavailable"}
    return {"power": power, "input": read(client.current_input),
            "app": read(lambda: classify_app(client.current_app()))}


def bind_state(host, port):
    """Categorize a local listener check without exposing any private address."""
    try:
        with ThreadingHTTPServer((host, port), BaseHTTPRequestHandler):
            return "available"
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            return "in-use"
        if exc.errno == errno.EADDRNOTAVAIL:
            return "address-unavailable"
        return "blocked"


def doctor(profile, show_addresses=False):
    """Read-only route/port diagnostics. Do not send the pairing token."""
    try:
        source = route_source(profile.tv, profile.api_port)
    except OSError:
        source = None
    matches = source == profile.host
    result = {"route": "matches" if matches else "changed" if source else "unavailable",
              "host_port": bind_state(profile.host, profile.port),
              "tv_tcp": "not-checked"}
    if matches:
        try:
            with socket.create_connection((profile.tv, profile.api_port), timeout=2,
                                          source_address=(profile.host, 0)):
                result["tv_tcp"] = "reachable"
        except OSError:
            result["tv_tcp"] = "unreachable"
    if show_addresses:
        result.update(saved_host=profile.host, selected_source=source)
    return result


def rebind(path, profile, host):
    """Explicit operator-approved local IP change, preserving pairing and design."""
    host = local_tv_ip(host)
    if host == profile.tv:
        raise ValueError("Host and TV addresses must differ.")
    require_source(profile.tv, profile.api_port, host)
    if host == profile.host:
        print("Core already uses this local address.")
        return
    if bind_state(profile.host, profile.port) == "in-use":
        raise RuntimeError("Stop the existing Core service before changing the host.")
    if bind_state(host, profile.port) != "available":
        raise RuntimeError("New local host address or port is unavailable.")
    updated = Profile(profile.tv, profile.api_port, host, profile.port,
                      profile.session, profile.token, profile.design)
    save_profile(path, updated)
    print("Core host address updated. Pairing and design preserved. The private URL changed.")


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
    restore = run.add_mutually_exclusive_group()
    restore.add_argument("--on-wake", action="store_true", help="experimental, only after confirmed standby and stock Home")
    restore.add_argument("--on-reconnect", action="store_true", help="experimental, prolonged API outage then stock Home; network loss may also trigger it")
    restore.add_argument("--resume-session", action="store_true", help="experimental, resume a recently observed Forge page after standby/outage, including unknown-app startup")
    sub.add_parser("open", help="explicitly launch a running Core instance on the TV")
    sub.add_parser("link", help="print private host Studio URL; do not share")
    sub.add_parser("status", help="read-only, categorized TV state; no IDs or URL")
    diag = sub.add_parser("doctor", help="read-only route, port and TCP diagnostics; no pairing token")
    diag.add_argument("--show-addresses", action="store_true", help="include private host IPs for local troubleshooting; do not share")
    bind = sub.add_parser("rebind", help="explicitly update an approved local host address; stop Core first")
    bind.add_argument("--host", required=True, type=local_tv_ip, help="your verified LAN IPv4 address, not a VPN tunnel address")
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
                serve(args.profile, profile, args.on_wake, args.on_reconnect, args.resume_session)
            elif args.command == "open":
                open_home(profile)
            elif args.command == "link":
                if not sys.stdout.isatty():
                    raise ValueError("Print the private link only to an interactive terminal.")
                print(profile.url + "studio")
            elif args.command == "status":
                print(json.dumps(probe(profile), indent=2))
            elif args.command == "doctor":
                if args.show_addresses and not sys.stdout.isatty():
                    raise ValueError("Print private addresses only to an interactive terminal.")
                print(json.dumps(doctor(profile, args.show_addresses), indent=2))
            elif args.command == "rebind":
                rebind(args.profile, profile, args.host)
            elif args.command == "probe-inline":
                profile.client().launch(4, "17", INLINE_PROBE)
                print("Inline probe request accepted. Observe the TV; press physical Home to exit. Acceptance is not success.")
        return 0
    except RouteChanged:
        print("Core paused: VPN or LAN route differs from the saved host. Run doctor; enable permitted LAN access or explicitly rebind a verified new LAN address.", file=sys.stderr)
        return 1
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
        # Exceptions may contain URLs, tokens, paths, or device identifiers.
        print("Core command failed. Check profile permissions, pairing, fixed LAN addresses and service status.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
