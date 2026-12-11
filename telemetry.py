"""Read and inspect the Star Citizen telemetry stream using its descriptor set."""

import base64
import math
from pathlib import Path
import socket
import sys
from threading import Event, Thread

import grpc
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
from google.protobuf.descriptor import FieldDescriptor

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


def read_stream(channel, response_type):
    call = channel.unary_stream(METHOD, response_deserializer=response_type.FromString)
    return call(b"", timeout=30)


def port_error():
    try:
        with socket.create_connection((HOST, PORT), timeout=0.5):
            return None
    except ConnectionRefusedError:
        return "Kein Dienst am lokalen Telemetrie-Port"
    except OSError:
        return "Lokaler Telemetrie-Port nicht erreichbar"


def live_setting_status():
    if sys.platform != "win32":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINDOWS_USER_ENVIRONMENT) as key:
            value, _ = winreg.QueryValueEx(key, LIVE_TELEMETRY_FLAG)
    except FileNotFoundError:
        return "fehlt"
    except OSError:
        return "nicht lesbar"
    return "aktiviert" if str(value).casefold() == "true" else "steht auf einem anderen Wert als true"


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
        self.paths = {key: fields[key] for key in VITAL_FIELDS if key in fields}
        self.frames = 0
        self.values = {}
        self.changed = set()
        self.probe = None

    def observe(self, frame):
        self.frames += 1
        for key, path in self.paths.items():
            value = field_value(frame, path)
            if type(value) in (int, float):
                previous = self.values.get(key, value)
                if previous != value:
                    self.changed.add(key)
                self.values[key] = value

    def report(self, connection):
        tcp, setting = "Prüfung ausstehend", None
        if self.probe is not None:
            error, setting = self.probe
            tcp = error or "erreichbar"
        if self.frames:
            tcp = "erreichbar"
        lines = [
            f"TCP {ADDRESS} · {tcp}",
            f"Telemetriestream · {self.frames} Frames in {CHECK_SECONDS} Sekunden",
        ]
        if not self.frames:
            lines.append(connection)
        for name, path in VITAL_SIGN_PATHS.items():
            current_key = f"{path}.current"
            maximum_key = f"{path}.max"
            current = self.values.get(current_key)
            maximum = self.values.get(maximum_key)
            if current_key not in self.paths:
                result = "Feld fehlt im geladenen Schema"
            elif current is None:
                result = "kein aktueller Wert empfangen"
            else:
                result = f"{current:.6g}"
                if maximum is not None:
                    result += f" / {maximum:.6g}"
                if current_key in self.changed:
                    result += " (Änderung beobachtet)"
            lines.append(f"{name} · {result}")
        if setting is not None:
            lines.append(f"Windows-Benutzereinstellung für LIVE · {setting}")
        return "\n".join(lines)


def connection_status(error):
    code = error.code()
    if code == grpc.StatusCode.UNAVAILABLE:
        return port_error() or "TCP-Port offen, gRPC-Stream nicht erreichbar"
    if code == grpc.StatusCode.UNIMPLEMENTED:
        return "Gegenstelle bietet den Star-Citizen-Telemetriestream nicht an"
    if code == grpc.StatusCode.DEADLINE_EXCEEDED:
        return "Noch keine Telemetrie-Frames empfangen"
    return f"gRPC-Fehler ({code.name})"


class TelemetryReader:
    def __init__(self, response_type, publish):
        self.stop_event = Event()
        # This endpoint is loopback-only and should bypass configured HTTP proxies.
        self.channel = grpc.insecure_channel(ADDRESS, options=(("grpc.enable_http_proxy", 0),))
        Thread(target=self._run, args=(response_type, publish), daemon=True).start()

    def close(self):
        self.stop_event.set()
        self.channel.close()

    def _run(self, response_type, publish):
        try:
            while not self.stop_event.is_set():
                received_frame = False
                try:
                    for frame in read_stream(self.channel, response_type):
                        received_frame = True
                        publish("Stream verbunden", frame)
                    if not self.stop_event.is_set():
                        publish("Stream beendet · neuer Versuch …", None)
                except grpc.RpcError as error:
                    if self.stop_event.is_set():
                        break
                    if received_frame and error.code() == grpc.StatusCode.DEADLINE_EXCEEDED:
                        continue
                    publish(connection_status(error), None)
                self.stop_event.wait(2)
        finally:
            self.channel.close()
