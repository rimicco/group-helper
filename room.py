"""Private loopback rooms for the desktop helper."""

from dataclasses import dataclass
from hmac import compare_digest
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import re
from secrets import token_hex, token_urlsafe
from threading import Event, Lock, Thread
from time import monotonic

HOST = "127.0.0.1"
POLL = 0.4
FRESH_FOR = 2.5
LEAVE_AFTER = 8
NAME_LENGTH = 24
MAX_MEMBERS = 32
LIFE_LABELS = {"alive": "Lebt", "downed": "Kampfunfähig", "dead": "Tot"}


def life_state(value):
    return value if isinstance(value, str) and value in LIFE_LABELS else None


class RoomError(Exception):
    pass


def player_name(name):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= NAME_LENGTH:
        raise RoomError(f"Gib einen Anzeigenamen mit 1 bis {NAME_LENGTH} Zeichen ein.")
    if not name.strip().isprintable():
        raise RoomError("Der Anzeigename enthält ungültige Zeichen.")
    return name.strip()


def parse_code(code):
    match = re.fullmatch(r"([1-9][0-9]{0,4})-([0-9A-F]{12})", code.strip().upper())
    if match is None or not 1024 <= int(match[1]) <= 65535:
        raise RoomError("Der Raumcode ist ungültig. Kopiere ihn aus dem Gastgeberfenster.")
    return int(match[1]), match[2]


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
            if path == "/join":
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
            player.health = as_percent(body.get("health")) if player.sharing else None
            player.status = life_state(body.get("status")) if player.sharing else None
            return {"members": [
                self._member_view(other, player, now, body.get("receive") is True)
                for other in self.players.values()
            ]}

    def _join(self, body, now):
        secret = body.get("secret")
        if not isinstance(secret, str) or not secret.isascii() or not compare_digest(self.secret, secret):
            raise RoomError("Der Raumcode passt nicht zu diesem Raum.")
        if len(self.players) >= MAX_MEMBERS:
            raise RoomError("Der Raum ist voll.")
        name = player_name(body.get("name"))
        token = token_urlsafe(24)
        self.players[token] = _Player(token_hex(8), name, now)
        return {"token": token}

    @staticmethod
    def _member_view(other, player, now, receive):
        online = now - other.seen < FRESH_FOR
        visible = receive and online and other.sharing and other is not player
        return {
            "id": other.id, "name": other.name, "own": other is player, "online": online,
            "sharing": other.sharing, "health": other.health if visible else None,
            "status": other.status if visible else None,
        }


class _RoomHandler(BaseHTTPRequestHandler):
    timeout = 2

    def do_POST(self):
        if self.headers.get("Host") != f"{HOST}:{self.server.server_port}" or "Origin" in self.headers:
            self._reply(403, {"error": "Diese Anfrage ist für den lokalen Helfer nicht vorgesehen."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096 or self.headers.get_content_type() != "application/json":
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
    def __init__(self):
        secret = token_hex(6).upper()
        self.server = ThreadingHTTPServer((HOST, 0), _RoomHandler)
        self.server.room = _Room(secret)
        self.code = f"{self.server.server_port}-{secret}"
        Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class _RoomClient:
    def __init__(self, code, name):
        self.port, secret = parse_code(code)
        self.token = self._post("/join", {"secret": secret, "name": name})["token"]

    def sync(self, send, receive, health, status):
        return self._post("/sync", {"token": self.token, "send": send, "receive": receive,
                                    "health": health, "status": status})

    def close(self):
        self._post("/leave", {"token": self.token})

    def _post(self, path, body):
        connection = HTTPConnection(HOST, self.port, timeout=1.5)
        try:
            connection.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
            response = connection.getresponse()
            payload = json.loads(response.read(65536))
            if response.status != 200:
                raise RoomError(payload.get("error", "Der Raum hat die Anfrage abgelehnt."))
            return payload
        finally:
            connection.close()


@dataclass(frozen=True)
class RoomMember:
    id: str
    name: str
    own: bool
    online: bool
    sharing: bool
    health: float | None
    status: str | None = None

    @classmethod
    def from_wire(cls, entry):
        return cls(entry["id"], entry["name"], entry["own"], entry["online"],
                   entry["sharing"], as_percent(entry["health"]), life_state(entry.get("status")))


@dataclass(frozen=True)
class RoomState:
    code: str = ""
    members: tuple[RoomMember, ...] = ()
    error: str = ""


class RoomSession:
    """Maintain one participant without doing network I/O on the UI thread."""

    def __init__(self, name, code=None):
        name = player_name(name)
        if code is not None:
            parse_code(code)
            code = code.strip().upper()
        self.stop = Event()
        self.lock = Lock()
        self.state = RoomState()
        self.options = (False, True, None, None, 0.0)
        Thread(target=self._run, args=(name, code), daemon=True).start()

    def update(self, send, receive, health, status):
        with self.lock:
            self.options = (send, receive, health, status, monotonic())

    def snapshot(self):
        with self.lock:
            return self.state

    def close(self):
        self.stop.set()

    def _run(self, name, code):
        host = client = None
        try:
            if code is None:
                host = _LocalRoom()
                code = host.code
            client = _RoomClient(code, name)
            while not self.stop.is_set():
                with self.lock:
                    send, receive, health, status, updated = self.options
                if not send or monotonic() - updated >= FRESH_FOR:
                    health = status = None
                response = client.sync(send, receive, health, status)
                members = tuple(RoomMember.from_wire(entry) for entry in response["members"])
                with self.lock:
                    self.state = RoomState(code, members)
                self.stop.wait(POLL)
        except RoomError as error:
            with self.lock:
                self.state = RoomState(error=str(error))
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
            with self.lock:
                self.state = RoomState(error="Raum nicht erreichbar. Prüfe den Code und das Gastgeberfenster.")
        finally:
            if client is not None:
                try:
                    client.close()
                except (RoomError, OSError, HTTPException, ValueError, TypeError, AttributeError):
                    pass
            if host is not None:
                host.close()
