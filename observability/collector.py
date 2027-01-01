"""Metadata-only sampler for the standard full installation."""

import os
import re
import stat
import time
from concurrent.futures import ThreadPoolExecutor, wait
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

ROOTS = ("cache", "hls", "dvr")
if os.getenv("INSTALL_TARGET", "full") == "full":
    ROOTS = ("relay", *ROOTS)
CATEGORIES = (*ROOTS, "staging")
SCAN_INTERVAL = 900
MAX_ENTRIES = 500_000
snapshot = b"fluxomni_storage_scan_success 0\n"


def classify(root, parent, name):
    if root == "hls" and parent and name.endswith((".ts", ".m3u8")):
        return "hls"
    if root == "dvr" and parent and name.endswith((".flv", ".mp4", ".mkv", ".ts")):
        return "dvr"
    if root == "cache" and (
        parent in (".transfers", ".repairs")
        or (not parent and name.startswith(".") and name.endswith(".partial"))
    ):
        return "staging"
    if (
        root == "relay"
        and parent in (".uploads", ".downloads", ".preservations", ".thumbnails")
        and (
            name.endswith(".part")
            or (
                parent == ".uploads"
                and name.startswith("verified-")
                and name.endswith(".tmp")
            )
        )
    ):
        return "staging"
    if (
        root in ("relay", "cache")
        and not parent
        and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", name)
    ):
        return root
    return None


def scan(base, devices):
    totals = dict.fromkeys(CATEGORIES, 0)
    assigned = dict.fromkeys(devices.values(), 0)
    remaining = MAX_ENTRIES
    deadline = time.monotonic() + 120

    def visit(root, fd, parent=""):
        nonlocal remaining
        device = devices[root]
        if os.fstat(fd).st_dev != device:
            return
        with os.scandir(fd) as entries:
            for entry in entries:
                remaining -= 1
                if remaining < 0 or time.monotonic() > deadline:
                    raise TimeoutError
                try:
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode) and not parent:
                        child = os.open(
                            entry.name, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd
                        )
                        try:
                            visit(root, child, entry.name)
                        finally:
                            os.close(child)
                    elif (
                        stat.S_ISREG(info.st_mode)
                        and info.st_nlink == 1
                        and info.st_dev == device
                    ):
                        category = classify(root, parent, entry.name)
                        if category:
                            size = info.st_blocks * 512
                            totals[category] += size
                            assigned[device] += size
                except FileNotFoundError:
                    # An active writer may rename a transfer or expire an HLS segment.
                    continue

    for root in ROOTS:
        fd = os.open(base / root, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            visit(root, fd)
        finally:
            os.close(fd)
    return totals, assigned


def disk_samples(base, devices, assigned):
    # Use the first mount as a stable label when multiple roots share a device.
    seen = set()
    for root, device in devices.items():
        if device in seen:
            continue
        seen.add(device)
        fs = os.statvfs(base / root)
        yield f'fluxomni_storage_available_bytes{{filesystem="{root}"}} {fs.f_bavail * fs.f_frsize}'
        if assigned is not None:
            used = (fs.f_blocks - fs.f_bfree) * fs.f_frsize
            yield f'fluxomni_storage_unknown_or_shared_bytes{{filesystem="{root}"}} {max(0, used - assigned[device])}'


def sample(base):
    global snapshot
    devices = {root: (base / root).stat().st_dev for root in ROOTS}
    lines = ["fluxomni_storage_scan_success 0"]
    assigned = None
    with ThreadPoolExecutor(max_workers=1) as worker:
        while True:
            job = worker.submit(scan, base, devices)
            while not job.done():
                snapshot = (
                    "\n".join([*lines, *disk_samples(base, devices, assigned)]) + "\n"
                ).encode()
                wait([job], timeout=60)
            try:
                totals, assigned = job.result()
                lines = [
                    f'fluxomni_storage_allocated_bytes{{category="{key}"}} {value}'
                    for key, value in totals.items()
                ]
                lines.append(
                    f"fluxomni_storage_scan_timestamp_seconds {int(time.time())}"
                )
                lines.append("fluxomni_storage_scan_success 1")
            except OSError:
                assigned = None
                lines = ["fluxomni_storage_scan_success 0"]
            for _ in range(SCAN_INTERVAL // 60):
                snapshot = (
                    "\n".join([*lines, *disk_samples(base, devices, assigned)]) + "\n"
                ).encode()
                time.sleep(60)


class Metrics(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.send_response(code)
        self.end_headers()

    def do_GET(self):
        body = snapshot if self.path == "/metrics" else b""
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Server(HTTPServer):
    def get_request(self):
        conn, address = super().get_request()
        conn.settimeout(3)
        return conn, address

    def handle_error(self, request, client_address):
        # Do not log request data or client addresses.
        pass


if __name__ == "__main__":
    with Server(("0.0.0.0", 9817), Metrics) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        sample(Path("/"))
