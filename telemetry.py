"""Read and inspect the Star Citizen telemetry stream using its descriptor set."""

import base64
from dataclasses import dataclass
import math
import os
from pathlib import Path
import socket
import sys
from threading import Event, Lock, Thread

import grpc
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
from google.protobuf.descriptor import FieldDescriptor

from game_session import GameSession, inspect_game_session
from telemetry_fields import THEMES, present, theme_for

HOST = "127.0.0.1"
PORT = 2942
ADDRESS = f"{HOST}:{PORT}"
SERVICE = "sc.game.telemetry.v1.GameTelemetryService"
METHOD = f"/{SERVICE}/TelemetryStream"
STALE_AFTER = 3
CHECK_SECONDS = 5
MISSING = object()
LIVE_TELEMETRY_FLAG = "GRPC_CLIENT_SERVER_ENABLED"
WINDOWS_USER_ENVIRONMENT = "Environment"
VITAL_SIGN_PATHS = {
    "Gesundheit": "actor.vitals.health",
    "Sauerstoff": "actor.vitals.oxygen",
}
VITAL_FIELDS = frozenset(
    f"{path}.{part}" for path in VITAL_SIGN_PATHS.values() for part in ("current", "max")
)


def load_response_type():
    # A descriptor matching a newer build can be supplied alongside the portable app.
    app_dir = Path(sys.executable if getattr(sys, "frozen", False) else __file__).parent
    override = app_dir / "telemetry-schema.desc"
    if override.is_file():
        data = override.read_bytes()
    else:
        bundled = Path(__file__).with_name("telemetry-schema.b64")
        data = base64.b64decode(bundled.read_bytes())

    files = descriptor_pb2.FileDescriptorSet.FromString(data)
    pool = descriptor_pool.DescriptorPool()
    pending = {file.name: file for file in files.file}
    while pending:
        ready = [file for file in pending.values() if not any(dep in pending for dep in file.dependency)]
        if not ready:
            raise ValueError("Zyklische Abhängigkeiten im Telemetrieschema.")
        for file in ready:
            pool.Add(file)
            del pending[file.name]
    method = pool.FindServiceByName(SERVICE).FindMethodByName("TelemetryStream")
    if not method.server_streaming or method.client_streaming or method.input_type.fields:
        raise ValueError("Dieses Schema beschreibt einen inkompatiblen Telemetriestream.")
    return message_factory.GetMessageClass(method.output_type)


def catalog(descriptor, prefix=(), ancestors=()):
    for field in descriptor.fields:
        path = (*prefix, field)
        if field.message_type and not field.message_type.GetOptions().map_entry:
            if field.message_type not in (*ancestors, descriptor):
                yield from catalog(field.message_type, path, (*ancestors, descriptor))
        else:
            yield path


def field_value(message, path):
    field, *tail = path
    if field.has_presence and not message.HasField(field.name):
        return MISSING
    value = getattr(message, field.name)
    if field.is_repeated:
        if field.message_type and field.message_type.GetOptions().map_entry:
            return dict(value)
        if not value:
            return []
        if tail:
            items = [field_value(item, tail) for item in value]
            return [None if item is MISSING else item for item in items]
        return [scalar(item, field) for item in value]
    if tail:
        return field_value(value, tail)
    return scalar(value, field)


def scalar(value, field):
    if field.type == FieldDescriptor.TYPE_ENUM:
        entry = field.enum_type.values_by_number.get(value)
        return entry.name if entry else value
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def read_stream(channel, response_type, passphrase=""):
    call = channel.unary_stream(METHOD, response_deserializer=response_type.FromString)
    metadata = (("authorization", f"Bearer {passphrase}"),) if passphrase else ()
    return call(b"", timeout=30, metadata=metadata)


def port_error(port=None):
    try:
        with socket.create_connection((HOST, PORT if port is None else port), timeout=0.5):
            return None
    except ConnectionRefusedError:
        return "Kein Dienst am lokalen Telemetrie-Port"
    except OSError:
        return "Lokaler Telemetrie-Port nicht erreichbar"


def windows_user_setting(name):
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINDOWS_USER_ENVIRONMENT) as key:
        return winreg.QueryValueEx(key, name)[0]


def live_setting_status():
    if sys.platform != "win32":
        return None
    try:
        value = windows_user_setting(LIVE_TELEMETRY_FLAG)
    except FileNotFoundError:
        return "fehlt"
    except OSError:
        return "nicht lesbar"
    return "aktiviert" if str(value).casefold() == "true" else "steht auf einem anderen Wert als true"


def setting_value(name):
    if sys.platform == "win32":
        try:
            return str(windows_user_setting(name))
        except OSError:
            pass
    return os.environ.get(name, "")


def valid_port(value):
    value = value.strip()
    if value.isascii() and value.isdecimal() and len(value) <= 5:
        port = int(value)
        if 1 <= port <= 65535:
            return port
    return None


def configured_port():
    port = valid_port(setting_value("GRPC_CLIENT_SERVER_PORT"))
    if port is not None:
        return port
    host, _, value = setting_value("GRPC_CLIENT_SERVER_ADDRESS").lower().partition(":")
    if host.strip() in (HOST, "localhost"):
        return valid_port(value)
    return None


@dataclass(frozen=True)
class TelemetryTarget:
    port: int
    game: GameSession = GameSession()

    @property
    def address(self):
        return f"{HOST}:{self.port}"


def telemetry_target():
    game = inspect_game_session()
    return TelemetryTarget(game.port or configured_port() or PORT, game)


def windows_bind_problem(port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind((HOST, port))
    except OSError as error:
        code = getattr(error, "winerror", None) or error.errno
        if code == 10013 or isinstance(error, PermissionError):
            return "Windows verweigert das Öffnen dieses Ports (z. B. durch eine Portreservierung)."
        if code == 10048:
            return "Der lokale Port ist bereits belegt."
    return None


@dataclass(frozen=True)
class TelemetryProbe:
    target: TelemetryTarget
    port_problem: str | None
    live_setting: str | None
    bind_problem: str | None = None


def probe_telemetry():
    target = telemetry_target()
    error = port_error(target.port)
    binding = windows_bind_problem(target.port) if error and sys.platform == "win32" else None
    return TelemetryProbe(target, error, live_setting_status(), binding)


def enable_live_telemetry():
    import winreg

    if live_setting_status() == "aktiviert":
        return
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, WINDOWS_USER_ENVIRONMENT, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, LIVE_TELEMETRY_FLAG, 0, winreg.REG_SZ, "true")
    if live_setting_status() != "aktiviert":
        raise OSError("Die Windows-Benutzereinstellung konnte nicht bestätigt werden.")
    _notify_windows_environment_changed()


def _notify_windows_environment_changed():
    import ctypes
    from ctypes import wintypes

    broadcast = 0xFFFF  # HWND_BROADCAST
    setting_change = 0x001A  # WM_SETTINGCHANGE
    abort_if_hung = 0x0002  # SMTO_ABORTIFHUNG
    environment = ctypes.c_wchar_p("Environment")
    send_message = ctypes.WinDLL("user32").SendMessageTimeoutW
    send_message.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                             wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t))
    send_message.restype = ctypes.c_ssize_t
    send_message(broadcast, setting_change, 0, ctypes.cast(environment, ctypes.c_void_p).value,
                 abort_if_hung, 250, None)


class TelemetryCheck:
    def __init__(self, fields):
        self.paths = dict(fields)
        self.frames = 0
        self.values = {}
        self.changed = set()
        self.probe = None
        self.last_sequence = None
        self.sequence_frames = 0
        self.repeated_frames = 0

    def observe(self, frame):
        self.frames += 1
        sequence_path = self.paths.get("header.sequence")
        if sequence_path:
            sequence = field_value(frame, sequence_path)
            if sequence is not MISSING:
                self.sequence_frames += 1
                if sequence == self.last_sequence:
                    self.repeated_frames += 1
                    return
                self.last_sequence = sequence
        for key, path in self.paths.items():
            value = field_value(frame, path)
            if value is not MISSING and present(value):
                previous = self.values.get(key, value)
                if previous != value:
                    self.changed.add(key)
                self.values[key] = value

    def report(self, connection, target):
        probe = self.probe
        tcp = "erreichbar" if self.frames else "Prüfung ausstehend"
        if probe is not None and not self.frames:
            target = probe.target
            tcp = probe.port_problem or "erreichbar"
        lines = ["Stream empfangen · Datentransport im Test erfolgreich" if self.frames else "Kein Stream empfangen · Verbindung prüfen", "",
            f"TCP {target.address} · {tcp}",
            f"Telemetriestream · {self.frames} Frames in {CHECK_SECONDS} Sekunden",
        ]
        if self.sequence_frames:
            lines.append(f"Frame-Folge · {self.sequence_frames - self.repeated_frames} neue Folgen, {self.repeated_frames} Wiederholungen")
            if self.sequence_frames > 1 and self.repeated_frames == self.sequence_frames - 1:
                lines.append("Hinweis · Stream liefert wiederholt denselben Frame; Messwerte können eingefroren sein.")
        else:
            lines.append("Frame-Folge · ohne gelieferte Frame-Nummer nicht prüfbar")
        lines.append(f"Aktueller Verbindungsstatus · {connection}")
        game = target.game
        if game.running is False:
            lines.append("Spielclient · nicht gestartet")
        if game.running is True:
            lines.append(f"Spielclient · {game.channel or 'Kanal unbekannt'}")
            if not self.frames and game.port is not None:
                lines.append(f"Game.log · Dienststart auf Port {game.port} protokolliert")
            elif not self.frames and game.log_readable:
                lines.append("Game.log · kein Start des Telemetriedienstes protokolliert")
            elif not self.frames:
                lines.append("Game.log · für den Helfer nicht verfügbar")
        if probe is not None and probe.bind_problem and not self.frames:
            lines.append(probe.bind_problem)
        lines.extend(("", f"Empfangene Messfelder · {len(self.values)} von {len(self.paths)} Schema-Pfaden im Testzeitraum"))
        for theme, title in THEMES.items():
            keys = [key for key in self.paths if theme_for(key) == theme]
            if keys:
                lines.append(f"{title} · {sum(key in self.values for key in keys)} / {len(keys)} geliefert")
        lines.append("")
        for name, path in VITAL_SIGN_PATHS.items():
            current_key = f"{path}.current"
            maximum_key = f"{path}.max"
            current = self.values.get(current_key)
            maximum = self.values.get(maximum_key)
            if current_key not in self.paths:
                result = "Feld fehlt im geladenen Schema"
            elif current is None:
                result = "im Testzeitraum nicht geliefert"
            else:
                result = f"{current:.6g}"
                if maximum is not None:
                    result += f" / {maximum:.6g}"
                if current_key in self.changed:
                    result += " (Änderung beobachtet)"
            lines.append(f"{name} · {result}")
        lines.extend(("", "Fehlende Spielwerte hängen von Spielzustand und Build ab und bedeuten bei laufendem Stream keinen Verbindungsfehler.",
                      "Für Sitzungs-, Leistungs- und Netzwerkdaten im Spiel zusätzlich Game Telemetry Debug Info aktivieren."))
        return "\n".join(lines)


def connection_status(error, port):
    code = error.code()
    if code == grpc.StatusCode.UNAVAILABLE:
        return port_error(port) or "TCP-Port offen, gRPC-Stream nicht erreichbar"
    if code == grpc.StatusCode.UNIMPLEMENTED:
        return "Gegenstelle bietet den Star-Citizen-Telemetriestream nicht an"
    if code == grpc.StatusCode.DEADLINE_EXCEEDED:
        return "Noch keine Telemetrie-Frames empfangen"
    if code == grpc.StatusCode.UNAUTHENTICATED:
        return "Passphrase prüfen · im Spiel erneuert oder ungültig"
    return f"gRPC-Fehler ({code.name})"


class TelemetryReader:
    def __init__(self, response_type, publish, passphrase=""):
        self.stop_event = Event()
        self.lock = Lock()
        self.channel = None
        self.target = TelemetryTarget(PORT)
        self.passphrase = passphrase
        Thread(target=self._run, args=(response_type, publish), daemon=True).start()

    def close(self):
        self.stop_event.set()
        with self.lock:
            channel, self.channel = self.channel, None
        if channel is not None:
            channel.close()

    def _run(self, response_type, publish):
        try:
            while not self.stop_event.is_set():
                target = telemetry_target()
                with self.lock:
                    if self.stop_event.is_set():
                        break
                    if self.channel is None or self.target.port != target.port:
                        if self.channel is not None:
                            self.channel.close()
                        # Telemetry stays on loopback and bypasses configured HTTP proxies.
                        self.channel = grpc.insecure_channel(target.address, options=(("grpc.enable_http_proxy", 0),))
                    self.target = target
                    channel = self.channel
                received_frame = False
                try:
                    for frame in read_stream(channel, response_type, self.passphrase):
                        received_frame = True
                        publish("Stream verbunden", frame)
                    if not self.stop_event.is_set():
                        publish("Stream beendet · neuer Versuch …", None)
                except grpc.RpcError as error:
                    if self.stop_event.is_set():
                        break
                    if received_frame and error.code() == grpc.StatusCode.DEADLINE_EXCEEDED:
                        continue
                    publish(connection_status(error, target.port), None)
                    if error.code() == grpc.StatusCode.UNAUTHENTICATED:
                        break  # Only an explicit restart with a corrected phrase may retry.
                self.stop_event.wait(2)
        finally:
            self.close()


class FrameCache:
    """Current situation data plus mission details retained for one revision only."""
    def __init__(self):
        self.values = {}
        self.contract_revision = None
        self.sequence = None

    def clear(self):
        self.values.clear()
        self.contract_revision = self.sequence = None

    def update(self, frame, fields, keys, now):
        if "header" in frame.DESCRIPTOR.fields_by_name and frame.HasField("header"):
            sequence = frame.header.sequence
            if sequence == self.sequence: return
            if self.sequence is not None and sequence < self.sequence: self.clear()
            self.sequence = sequence
        prefix = "actor.state.tracked_contract"
        revision_key = prefix + ".revision"
        revision = field_value(frame, fields[revision_key]) if revision_key in fields else MISSING
        if revision is MISSING or revision != self.contract_revision:
            self.values = {k: v for k, v in self.values.items() if not k.startswith(prefix + ".details.")}
        self.contract_revision = None if revision is MISSING else revision
        for key in keys:
            if key not in fields: continue
            value = field_value(frame, fields[key])
            if value is not MISSING: self.values[key] = (now, value)
            elif key.startswith(prefix + ".details.") and revision is not MISSING and key in self.values:
                self.values[key] = (now, self.values[key][1])
            else: self.values.pop(key, None)

