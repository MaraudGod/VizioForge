"""Private, bounded media delivery and optional Google Cast to the paired TV."""
from __future__ import annotations

import importlib.util
import os
import math
import re
import secrets
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from typing import BinaryIO

from forge_sdk import local_tv_ip, require_source

MAX_MEDIA = 1024 * 1024 * 1024
CHUNK = 256 * 1024
MIME_TYPES = {"video/mp4", "audio/mpeg"}
MEDIA_RECEIVER = "CC1AD845"


@dataclass(frozen=True)
class Media:
    id: str
    mime: str
    size: int


def media_range(header: str | None, size: int) -> tuple[int, int, bool]:
    """Single inclusive byte range; reject multipart and unsatisfiable ranges."""
    if not header:
        return 0, size - 1, False
    match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", header)
    if not match or not any(match.groups()) or size <= 0:
        raise ValueError("Invalid range.")
    first, last = match.groups()
    if not first:
        count = int(last)
        if count <= 0:
            raise ValueError("Invalid range.")
        return max(0, size - count), size - 1, True
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    if start >= size or end < start:
        raise ValueError("Invalid range.")
    return start, end, True


def valid_media_header(data: bytes, mime: str) -> bool:
    if mime == "video/mp4":
        return len(data) >= 12 and data[4:8] == b"ftyp" and int.from_bytes(data[:4], "big") >= 12
    return mime == "audio/mpeg" and (data.startswith(b"ID3") or
        (len(data) >= 2 and data[0] == 0xff and data[1] & 0xe0 == 0xe0))


class MediaStore:
    """One explicitly selected media file, anonymous temporary storage, no filename."""
    def __init__(self):
        self._lock = threading.Lock()
        self._upload = threading.Lock()
        self._file: BinaryIO | None = None
        self._media: Media | None = None

    def current(self):
        with self._lock:
            return self._media

    def upload(self, stream, size, mime):
        if type(size) is not int or not 12 <= size <= MAX_MEDIA or mime not in MIME_TYPES:
            raise ValueError("Choose an MP4 or MP3 under 1 GiB.")
        if not self._upload.acquire(blocking=False):
            raise ValueError("Another upload is running.")
        f = None
        try:
            f = tempfile.TemporaryFile(mode="w+b")
            remaining = size
            deadline = time.monotonic() + 600
            while remaining:
                if time.monotonic() > deadline:
                    raise ValueError("Upload timed out.")
                part = stream.read(min(remaining, CHUNK))
                if not part or len(part) > remaining:
                    raise ValueError("Incomplete upload.")
                if remaining == size and not valid_media_header(part, mime):
                    raise ValueError("Unsupported media container.")
                f.write(part)
                remaining -= len(part)
            f.flush()
            item = Media(secrets.token_urlsafe(24), mime, size)
            with self._lock:
                old = self._file
                self._file, self._media = f, item
                f = None
                if old:
                    old.close()
            return item
        finally:
            if f:
                f.close()
            self._upload.release()

    def open(self, id_):
        """Duplicate a descriptor; pread keeps simultaneous range offsets independent."""
        with self._lock:
            if not self._media or self._media.id != id_ or not self._file:
                return None
            return self._media, os.dup(self._file.fileno())

    def clear(self):
        if not self._upload.acquire(blocking=False):
            raise ValueError("Upload in progress.")
        try:
            with self._lock:
                if self._file:
                    self._file.close()
                self._file = self._media = None
        finally:
            self._upload.release()


class CastController:
    """Optional adapter; no discovery, only the paired TV's known LAN address."""
    def __init__(self, client, host_ip):
        self.client, self.host_ip = client, host_ip
        self._lock = threading.Lock()
        self._cast = None
        self._url = None

    @staticmethod
    def available():
        try:
            return importlib.util.find_spec("pychromecast") is not None
        except (ImportError, ValueError):
            return False

    def _disconnect(self):
        cast, self._cast, self._url = self._cast, None, None
        if cast:
            try:
                cast.disconnect(timeout=2)
            except Exception:
                pass

    def start(self, url, mime):
        if not self.client or not self.available():
            raise ValueError("Google Cast requires a paired TV and optional PyChromecast.")
        if mime not in MIME_TYPES:
            raise ValueError("Unsupported media type.")
        with self._lock:
            self._disconnect()
            ip = local_tv_ip(self.client.ip)
            require_source(ip, 8009, self.host_ip)
            try:
                import pychromecast
                # A local synthetic ID labels this connection; never discover or target other devices.
                cast = pychromecast.get_chromecast_from_host(
                    (ip, 8009, uuid.uuid4(), "VIZIO", "Paired TV"),
                    tries=1, retry_wait=1, timeout=5)
                self._cast = cast
                cast.wait(timeout=8)
                cast.media_controller.play_media(url, mime, autoplay=True)
                self._url = url
            except Exception:
                self._disconnect()
                raise RuntimeError("Google Cast connection or launch failed.") from None

    def _owned(self):
        cast = self._cast
        return bool(cast and self._url and getattr(getattr(cast,"status",None), "app_id", None) == MEDIA_RECEIVER
                    and getattr(cast.media_controller.status,"content_id",None) == self._url)

    def state(self):
        with self._lock:
            if not self._cast:
                return {"state": "idle"}
            if not self._owned():
                return {"state": "unconfirmed"}
            state = self._cast.media_controller.status.player_state
            return {"state": state.lower() if state in ("PLAYING","PAUSED","BUFFERING","IDLE") else "unconfirmed"}

    def control(self, action):
        if action not in ("play", "pause", "stop", "rewind", "forward"):
            raise ValueError("Unknown playback action.")
        with self._lock:
            if not self._owned():
                raise ValueError("No confirmed Forge Cast session.")
            require_source(local_tv_ip(self.client.ip),8009,self.host_ip)
            try:
                controller=self._cast.media_controller
                if action in ("rewind","forward"):
                    pos=controller.status.current_time
                    duration=controller.status.duration
                    if not isinstance(pos,(int,float)) or not math.isfinite(pos):
                        raise ValueError("Playback position unavailable.")
                    target=max(0,pos+(10 if action=="forward" else -10))
                    if isinstance(duration,(int,float)) and math.isfinite(duration):
                        target=min(target,duration)
                    controller.seek(target)
                else:
                    getattr(controller, action)()
            except Exception:
                raise RuntimeError("Google Cast control failed.") from None
            if action == "stop":
                self._disconnect()

    def close(self):
        with self._lock:
            self._disconnect()
