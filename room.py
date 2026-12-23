"""Room membership and consent over loopback or the temporary HTTPS endpoint."""

from dataclasses import dataclass, field
from hmac import compare_digest
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import re
from secrets import token_hex, token_urlsafe
from socket import gaierror
from threading import Event, Lock, Thread
from time import monotonic

from internet_tunnel import QuickTunnel, TUNNEL_DOMAIN, TUNNEL_LABEL, TunnelError, TunnelHTTPSConnection

HOST = "127.0.0.1"
POLL = 0.4
INTERNET_POLL = 0.65
INTERNET_READY_POLL = 2
INTERNET_JOIN_DNS_SECONDS = 20
FRESH_FOR = 2.5
LEAVE_AFTER = 14
NAME_LENGTH = 24
MAX_MEMBERS = 32
MAX_TELEMETRY_BYTES = 48_000
_ALLOWED_FIELDS = None
LIFE_LABELS = {"alive": "Lebt", "downed": "Kampfunfähig", "dead": "Tot"}


def allowed_fields():
    global _ALLOWED_FIELDS
    if _ALLOWED_FIELDS is None:
        from telemetry import catalog, load_response_type
        _ALLOWED_FIELDS = frozenset(".".join(f.name for f in path) for path in catalog(load_response_type().DESCRIPTOR))
    return _ALLOWED_FIELDS


def shared_values(values, permitted):
    """Filter before upload and again on the host. Never forward a raw frame."""
    if not isinstance(values, dict): return {}
    permitted = set(permitted) & allowed_fields()
    def valid(value):
        if isinstance(value, bool) or value is None: return True
        if type(value) in (int, float): return math.isfinite(value) and abs(value) <= 1e20
        if isinstance(value, str): return len(value) <= 2048 and value.isprintable()
        return isinstance(value, list) and len(value) <= 32 and all(not isinstance(v, (list, dict)) and valid(v) for v in value)
    result = {key: value for key, value in values.items() if key in permitted and valid(value)}
    return result if len(json.dumps(result, ensure_ascii=False).encode("utf-8")) <= MAX_TELEMETRY_BYTES else {}


def life_state(value):
    return value if isinstance(value, str) and value in LIFE_LABELS else None


class RoomError(Exception):
    pass


class RoomUnavailable(Exception):
    pass


class RoomDNSUnavailable(RoomUnavailable):
    pass


def player_name(name):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= NAME_LENGTH:
        raise RoomError(f"Gib einen Anzeigenamen mit 1 bis {NAME_LENGTH} Zeichen ein.")
    if not name.strip().isprintable():
        raise RoomError("Der Anzeigename enthält ungültige Zeichen.")
    return name.strip()


@dataclass(frozen=True)
class RoomAddress:
    host: str
    port: int
    secret: str
    internet: bool = False


def parse_code(code):
    code = code.strip()
    net = re.fullmatch(rf"NET\.({TUNNEL_LABEL})\.([0-9a-f]{{32}})", code, re.IGNORECASE | re.ASCII)
    if net:
        label, secret = net.groups()
        return RoomAddress(f"{label.lower()}.{TUNNEL_DOMAIN}", 443, secret.upper(), internet=True)
    match = re.fullmatch(r"([1-9][0-9]{0,4})-([0-9A-F]{12}|[0-9A-F]{32})", code.upper())
    if match is None or not 1024 <= int(match[1]) <= 65535:
        raise RoomError("Der Raumcode ist ungültig. Kopiere ihn aus dem Gastgeberfenster.")
    return RoomAddress(HOST, int(match[1]), match[2])


def as_percent(value):
    if type(value) in (int, float) and 0 <= value <= 100:
        return float(value)
    return None


def gauge_percent(current, maximum):
    if type(current) not in (int, float) or type(maximum) not in (int, float):
        return None
    if not math.isfinite(current) or not math.isfinite(maximum) or maximum <= 0:
        return None
    return round(100 * (min(max(current, 0), maximum) / maximum), 1)


@dataclass
class _Player:
    id: str
    name: str
    seen: float
    sharing: bool = False
    health: float | None = None
    status: str | None = None
    telemetry: dict = field(default_factory=dict)


class _Room:
    def __init__(self, secret):
        self.secret = secret
        self.players = {}
        self.lock = Lock()

    def request(self, path, body):
        with self.lock:
            now = monotonic()
            self.players = {token: player for token, player in self.players.items()
                            if now - player.seen < LEAVE_AFTER}
            if path in ("/ready", "/join"):
                self.require_secret(body.get("secret"))
                if path == "/ready":
                    return {"ready": True}
                return self._join(body, now)
            token = body.get("token")
            player = self.players.get(token) if isinstance(token, str) else None
            if player is None:
                raise RoomError("Die Raumsitzung ist abgelaufen. Tritt erneut bei.")
            if path == "/leave":
                del self.players[token]
                return {}
            if path != "/sync":
                raise RoomError("Unbekannte Raumanfrage.")
            player.seen = now
            player.sharing = body.get("send") is True
            permissions = body.get("shared_fields", ["room.health", "room.status"])
            permissions = {key for key in permissions if isinstance(key, str)} if isinstance(permissions, list) else set()
            player.health = as_percent(body.get("health")) if player.sharing and "room.health" in permissions else None
            player.status = life_state(body.get("status")) if player.sharing and "room.status" in permissions else None
            player.telemetry = shared_values(body.get("telemetry", {}), permissions) if player.sharing else {}
            return {"members": [
                self._member_view(other, player, now, body.get("receive") is True)
                for other in self.players.values()
            ]}

    def require_secret(self, secret):
        if not isinstance(secret, str) or not secret.isascii() or not compare_digest(self.secret, secret):
            raise RoomError("Der Raumcode passt nicht zu diesem Raum.")

    def _join(self, body, now):
        if len(self.players) >= MAX_MEMBERS:
            raise RoomError("Der Raum ist voll.")
        name = player_name(body.get("name"))
        token = token_urlsafe(24)
        self.players[token] = _Player(token_hex(8), name, now)
        return {"token": token}

    @staticmethod
    def _member_view(other, player, now, receive):
        online = now - other.seen < FRESH_FOR
        visible = receive and online and other.sharing
        return {
            "id": other.id, "name": other.name, "own": other is player, "online": online,
            "sharing": other.sharing, "health": other.health if visible else None,
            "status": other.status if visible else None,
            "telemetry": other.telemetry if visible else {},
        }


class _RoomHandler(BaseHTTPRequestHandler):
    timeout = 2

    def do_POST(self):
        permitted = (f"{HOST}:{self.server.server_port}", self.server.public_host)
        if self.headers.get("Host") not in permitted or "Origin" in self.headers:
            self._reply(403, {"error": "Diese Anfrage ist für den Raumdienst nicht vorgesehen."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 65536 or self.headers.get_content_type() != "application/json":
                raise ValueError
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError
            response = self.server.room.request(self.path, body)
        except (ValueError, OSError):
            self._reply(400, {"error": "Ungültige Anfrage an den Raum."})
        except RoomError as error:
            self._reply(409, {"error": str(error)})
        else:
            self._reply(200, response)

    def _reply(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            pass

    def log_message(self, _format, *_args):
        pass


class _LocalRoom:
    def __init__(self, internet=False):
        self.secret = token_hex(16 if internet else 6).upper()
        self.server = ThreadingHTTPServer((HOST, 0), _RoomHandler)
        self.server.public_host = ""
        self.server.room = _Room(self.secret)
        self.port = self.server.server_port
        self.code = f"{self.port}-{self.secret}"
        Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def room_connection(address, timeout=None):
    if address.internet:
        return TunnelHTTPSConnection(address.host, address.port, timeout=timeout or 4)
    return HTTPConnection(address.host, address.port, timeout=timeout or 1.5)


def post_json(connection, path, body):
    try:
        connection.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
        response = connection.getresponse()
        data = response.read(2_000_001)
        if response.status >= 500 or response.status == 429 or len(data) > 2_000_000:
            raise RoomUnavailable(f"HTTP {response.status}")
        if not response.getheader("Content-Type", "").lower().startswith("application/json"):
            raise RoomUnavailable(f"HTTP {response.status} ohne Antwort des Raumdienstes")
        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise ValueError
        if response.status != 200:
            error = payload.get("error")
            raise RoomError(error[:200] if isinstance(error, str) else "Der Raum hat die Anfrage abgelehnt.")
        return payload
    except gaierror as error:
        connection.close()
        raise RoomDNSUnavailable("Tunneladresse per DNS nicht auflösbar") from error
    except (OSError, HTTPException, ValueError) as error:
        connection.close()
        raise RoomUnavailable(type(error).__name__) from error
    except RoomUnavailable:
        connection.close()
        raise


class _RoomClient:
    def __init__(self, code, name):
        address = parse_code(code)
        self.connection = room_connection(address)
        try:
            self.token = self._post("/join", {"secret": address.secret, "name": name})["token"]
        except Exception:
            self.connection.close()
            raise

    def sync(self, send, receive, health, status, telemetry=None, shared_fields=None):
        body = {"token": self.token, "send": send, "receive": receive,
                "health": health, "status": status}
        if shared_fields is not None:
            permitted = set(shared_fields) if send else set()
            body.update(shared_fields=sorted(permitted), telemetry=shared_values(telemetry, permitted))
            if "room.health" not in permitted: body["health"] = None
            if "room.status" not in permitted: body["status"] = None
        return self._post("/sync", body)

    def close(self):
        try:
            self._post("/leave", {"token": self.token})
        finally:
            self.connection.close()

    def _post(self, path, body):
        return post_json(self.connection, path, body)


def internet_code(host, tunnel, stop, progress=None):
    started = monotonic()
    label = tunnel.wait_label(stop)
    if label is None or stop.is_set():
        return None
    code = f"NET.{label}.{host.secret}"
    address = parse_code(code)
    host.server.public_host = address.host
    tunnel.wait_registration(stop)
    connection = room_connection(address, timeout=2)
    try:
        while not stop.is_set():
            if not tunnel.running():
                raise TunnelError("Der Cloudflare-Tunnel wurde beendet. Öffne einen neuen Raum.")
            waiting_for = "Cloudflare-Verbindung"
            try:
                if post_json(connection, "/ready", {"secret": address.secret}).get("ready") is True:
                    return code
            except RoomDNSUnavailable:
                waiting_for = "Cloudflare-Raumadresse"
            except RoomUnavailable:
                pass
            if progress is not None and not stop.is_set():
                elapsed = max(0, int(monotonic() - started))
                progress(f"Warte auf {waiting_for} … Wartezeit: {elapsed // 60}:{elapsed % 60:02d}. "
                         "Der Aufbau läuft weiter, bis du ihn abbrichst.")
            stop.wait(INTERNET_READY_POLL)
    finally:
        connection.close()
    return None


@dataclass(frozen=True)
class RoomMember:
    id: str
    name: str
    own: bool
    online: bool
    sharing: bool
    health: float | None
    status: str | None = None
    telemetry: dict = field(default_factory=dict)

    @classmethod
    def from_wire(cls, entry):
        return cls(entry["id"], entry["name"], entry["own"], entry["online"],
                    entry["sharing"], as_percent(entry["health"]), life_state(entry.get("status")),
                    shared_values(entry.get("telemetry", {}), allowed_fields()))


@dataclass(frozen=True)
class RoomState:
    code: str = ""
    members: tuple[RoomMember, ...] = ()
    error: str = ""
    message: str = ""


class RoomSession:
    """Maintain one participant without doing network I/O on the UI thread."""

    def __init__(self, name, code=None, *, internet=False):
        name = player_name(name)
        if code is not None:
            code = code.strip()
        self.internet = parse_code(code).internet if code is not None else internet
        self.stop = Event()
        self.lock = Lock()
        self.state = RoomState()
        self.options = (False, True, None, None, 0.0, {}, None)
        self.worker = Thread(target=self._run, args=(name, code), daemon=True)
        self.worker.start()

    def update(self, send, receive, health, status, telemetry=None, shared_fields=None):
        with self.lock:
            self.options = (send, receive, health, status, monotonic(), dict(telemetry or {}),
                            None if shared_fields is None else frozenset(shared_fields))

    def snapshot(self):
        with self.lock:
            return self.state

    def close(self, wait=False):
        self.stop.set()
        if wait:
            self.worker.join(timeout=5)

    def _join(self, code, name):
        deadline = monotonic() + INTERNET_JOIN_DNS_SECONDS
        while not self.stop.is_set():
            try:
                return _RoomClient(code, name)
            except RoomDNSUnavailable:
                if not self.internet or monotonic() >= deadline:
                    raise
                self.stop.wait(0.8)
        return None

    def _run(self, name, code):
        host = client = tunnel = None
        try:
            if self.stop.is_set():
                return
            client_code = code
            if code is None:
                host = _LocalRoom(internet=self.internet)
                code = client_code = host.code
                if self.internet:
                    tunnel = QuickTunnel(host.port)
                    code = internet_code(host, tunnel, self.stop,
                                         lambda message: self._publish(RoomState(message=message)))
                    if code is None or self.stop.is_set():
                        return
            client = self._join(client_code, name)
            if client is None:
                return
            unavailable_since = None
            while not self.stop.is_set():
                if tunnel is not None and not tunnel.running():
                    raise TunnelError("Der Internet-Tunnel wurde beendet. Öffne einen neuen Internet-Raum.")
                with self.lock:
                    send, receive, health, status, updated, telemetry, permissions = self.options
                if not send or monotonic() - updated >= FRESH_FOR:
                    health = status = None
                    telemetry = {}
                try:
                    response = client.sync(send, receive, health, status, telemetry, permissions)
                except RoomUnavailable:
                    unavailable_since = unavailable_since or monotonic()
                    if host is not None or not self.internet or monotonic() - unavailable_since >= 6:
                        raise
                    self._publish(RoomState(code=code, message="Internetverbindung unterbrochen. Neuer Versuch …"))
                    self.stop.wait(0.7)
                    continue
                unavailable_since = None
                members = tuple(RoomMember.from_wire(entry) for entry in response["members"])
                self._publish(RoomState(code, members))
                self.stop.wait(INTERNET_POLL if self.internet and host is None else POLL)
        except (RoomError, TunnelError) as error:
            self._publish(RoomState(error=str(error)))
        except (RoomUnavailable, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            kind = "Internet-Raum" if self.internet else "Lokaler Raum"
            reason = f" ({error})" if self.internet and isinstance(error, RoomUnavailable) else ""
            self._publish(RoomState(error=f"{kind} nicht erreichbar{reason}. Prüfe den Code und das Gastgeberfenster."))
        finally:
            if tunnel is not None:
                tunnel.close()
            if client is not None:
                try:
                    client.close()
                except (RoomError, RoomUnavailable):
                    pass
            if host is not None:
                host.close()

    def _publish(self, state):
        with self.lock:
            self.state = state

