"""Bounded, TV-origin-only LAN benchmark; no external requests or persistent telemetry."""
from __future__ import annotations
import math
import secrets
import threading
import time

DOWNLOAD=2*1024*1024
UPLOAD=512*1024
COUNTS={"ping":5,"download":3,"upload":2}

class NetworkMeter:
    def __init__(self):
        self.lock=threading.Lock()
        self.ticket=None
        self.started=0.
        self.counts={}
        self.result=None
        self.payload=None

    def start(self):
        with self.lock:
            now=time.monotonic()
            if self.ticket and now-self.started<10:raise ValueError("Test already running.")
            self.ticket=secrets.token_urlsafe(18);self.started=now;self.counts=dict(COUNTS)
            if self.payload is None:self.payload=secrets.token_bytes(DOWNLOAD)
            return self.ticket

    def _valid(self,ticket):
        return self.ticket is not None and ticket==self.ticket and time.monotonic()-self.started<150

    def take(self,ticket,kind):
        with self.lock:
            if not self._valid(ticket) or kind not in self.counts or self.counts[kind]<1:raise ValueError("Invalid or expired network test.")
            self.counts[kind]-=1
            return self.payload if kind=="download" else b"ok"

    def finish(self,ticket, data):
        with self.lock:
            if not self._valid(ticket):raise ValueError("Invalid or expired network test.")
            if set(data)!={"latency_ms","download_mbps","upload_mbps"}:raise ValueError("Invalid results.")
            for key,value in data.items():
                if value is not None and (type(value) not in (int,float) or not 0<=value<=100_000 or not math.isfinite(value)):raise ValueError("Invalid measurement.")
            kinds={"latency_ms":"ping","download_mbps":"download","upload_mbps":"upload"}
            for key,kind in kinds.items():
                if data[key] is not None and self.counts[kind]==COUNTS[kind]:raise ValueError("No matching sample.")
            self.result={**data,"scope":"TV ↔ Forge host (LAN)","recorded_at":int(time.time())}
            self.ticket=None
            return dict(self.result)

    def latest(self):
        with self.lock:return dict(self.result) if self.result else None
