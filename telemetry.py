"""Read and inspect the Star Citizen telemetry stream using its descriptor set."""

import base64
import math
from pathlib import Path
import sys
from threading import Event, Thread
from time import monotonic

import grpc
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
from google.protobuf.descriptor import FieldDescriptor

ADDRESS = "127.0.0.1:2942"
SERVICE = "sc.game.telemetry.v1.GameTelemetryService"
METHOD = f"/{SERVICE}/TelemetryStream"
STALE_AFTER = 3
MISSING = object()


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


class TelemetryReader:
    def __init__(self, response_type, publish):
        self.stop_event = Event()
        self.channel = grpc.insecure_channel(ADDRESS)
        Thread(target=self._run, args=(response_type, publish), daemon=True).start()

    def close(self):
        self.stop_event.set()
        self.channel.close()

    def _run(self, response_type, publish):
        try:
            while not self.stop_event.is_set():
                publish("Verbinde mit Star Citizen …", None)
                try:
                    start = monotonic()
                    for frame in read_stream(self.channel, response_type):
                        publish("Stream verbunden", frame)
                    if not self.stop_event.is_set():
                        publish("Stream beendet · neuer Versuch …", None)
                except grpc.RpcError as error:
                    if not self.stop_event.is_set():
                        if error.code() == grpc.StatusCode.DEADLINE_EXCEEDED and monotonic() - start >= 29:
                            continue
                        publish(f"Neuer Verbindungsversuch ({error.code().name})", None)
                self.stop_event.wait(2)
        finally:
            self.channel.close()
