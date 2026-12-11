"""Temporary HTTPS exposure of the room's loopback server."""

import atexit
from http.client import HTTPException, HTTPSConnection
from ipaddress import ip_address
import json
from pathlib import Path
from queue import Empty, SimpleQueue
import re
import shutil
import socket
import subprocess
import sys
from threading import Event, Lock, Thread
from time import monotonic
from urllib.parse import urlencode

TUNNEL_DOMAIN = "trycloudflare.com"
TUNNEL_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
TUNNEL_URL = re.compile(rf"https://({TUNNEL_LABEL})\.trycloudflare\.com(?=[\s\"|/]|$)", re.IGNORECASE)
START_TIMEOUT = 30
DNS_HOST = "cloudflare-dns.com"
DNS_CACHE_SECONDS = 30

_active = set()
_active_lock = Lock()


class TunnelError(Exception):
    pass


def cloudflare_addresses(host, record_type, timeout):
    connection = HTTPSConnection(DNS_HOST, timeout=timeout)
    try:
        query = urlencode({"name": host, "type": record_type})
        connection.request("GET", f"/dns-query?{query}", headers={"Accept": "application/dns-json"})
        response = connection.getresponse()
        if response.status != 200:
            return (), 0
        result = json.loads(response.read(16384))
        if result.get("Status") != 0:
            return (), 0
        addresses = []
        ttl = DNS_CACHE_SECONDS
        for answer in result.get("Answer", []):
            if answer["type"] != record_type:
                continue
            ip = ip_address(answer["data"])
            if ip.is_global and not ip.is_multicast:
                addresses.append(str(ip))
                ttl = min(ttl, answer["TTL"])
        return tuple(addresses), max(ttl, 0)
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
        return (), 0
    finally:
        connection.close()


class TunnelHTTPSConnection(HTTPSConnection):
    def __init__(self, host, port, *, timeout):
        super().__init__(host, port, timeout=timeout)
        self._dns_answers = {}
        # Replace only TCP dialing. HTTPSConnection still sets Host and validates TLS against the hostname.
        self._create_connection = self._connect_with_dns_fallback

    def _connect_with_dns_fallback(self, address, timeout, source_address):
        host, port = address
        try:
            return socket.create_connection(address, timeout, source_address)
        except socket.gaierror as error:
            if host != self.host or not host.endswith(f".{TUNNEL_DOMAIN}"):
                raise
            last_error = error

        for record_type in (1, 28):  # A and AAAA
            addresses, expiry = self._dns_answers.get(record_type, ((), 0))
            if monotonic() >= expiry:
                addresses, ttl = cloudflare_addresses(host, record_type, timeout)
                self._dns_answers[record_type] = addresses, monotonic() + ttl
            for ip in addresses:
                try:
                    return socket.create_connection((ip, port), timeout, source_address)
                except OSError as error:
                    last_error = error
        raise last_error


def cloudflared_binary():
    folder = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    filename = "cloudflared.exe" if sys.platform == "win32" else "cloudflared"
    bundled = folder / filename
    if bundled.is_file():
        return str(bundled)
    installed = shutil.which(filename)
    if installed:
        return installed
    raise TunnelError("Cloudflare-Komponente fehlt. Entpacke die gesamte ZIP des Helfers in einen Ordner.")


def stop_process(process):
    if process.poll() is not None:
        return
    try:
        process.terminate()
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
            process.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            pass
    except OSError:
        pass


@atexit.register
def close_active_tunnels():
    with _active_lock:
        active = tuple(_active)
    for process in active:
        stop_process(process)


class QuickTunnel:
    def __init__(self, port):
        command = [
            cloudflared_binary(), "tunnel", "--no-autoupdate", "--protocol", "auto",
            "--metrics", "127.0.0.1:0", "--http-host-header", f"127.0.0.1:{port}",
            "--url", f"http://127.0.0.1:{port}",
        ]
        self.labels = SimpleQueue()
        self.registered = Event()
        try:
            self.process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as error:
            raise TunnelError("Cloudflare-Komponente konnte nicht gestartet werden.") from error
        with _active_lock:
            _active.add(self.process)
        Thread(target=self._read_hostname, daemon=True).start()

    def _read_hostname(self):
        with self.process.stdout as output:
            first = True
            for line in output:
                if "Registered tunnel connection" in line:
                    self.registered.set()
                if first:
                    match = TUNNEL_URL.search(line)
                    if match:
                        self.labels.put(match[1].lower())
                        first = False

    def wait_label(self, stop):
        deadline = monotonic() + START_TIMEOUT
        while not stop.is_set() and monotonic() < deadline:
            try:
                return self.labels.get(timeout=0.2)
            except Empty:
                if not self.running():
                    raise TunnelError("Der Cloudflare-Tunnel konnte nicht aufgebaut werden.") from None
        raise TunnelError("Der Cloudflare-Tunnel ist nach 30 Sekunden nicht bereit.")

    def wait_registration(self, stop):
        deadline = monotonic() + 12
        while self.running() and not stop.is_set() and monotonic() < deadline:
            if self.registered.wait(0.2):
                return

    def running(self):
        return self.process.poll() is None

    def close(self):
        stop_process(self.process)
        with _active_lock:
            _active.discard(self.process)
