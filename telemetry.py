"""Read the local, server-streaming Star Citizen telemetry RPC."""

import math

import grpc
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

ADDRESS = "127.0.0.1:2942"
METHOD = "/sc.game.telemetry.v1.GameTelemetryService/TelemetryStream"


def _response_type():
    # Only the fields used by this app. Other fields are ignored by Protobuf.
    schema = descriptor_pb2.FileDescriptorProto(name="telemetry_subset.proto", syntax="proto3")
    field = descriptor_pb2.FieldDescriptorProto
    for name, fields in {
        "Gauge": [("current", 1, None), ("max", 2, None)],
        "ActorVitals": [("health", 1, "Gauge"), ("oxygen", 2, "Gauge")],
        "ActorFrame": [("vitals", 1, "ActorVitals")],
        "Response": [("actor", 6, "ActorFrame")],
    }.items():
        message = schema.message_type.add(name=name)
        for key, number, target in fields:
            value = message.field.add(name=key, number=number, label=field.LABEL_OPTIONAL)
            value.type = field.TYPE_MESSAGE if target else field.TYPE_FLOAT
            if target:
                value.type_name = "." + target
    pool = descriptor_pool.DescriptorPool()
    pool.Add(schema)
    return message_factory.GetMessageClass(pool.FindMessageTypeByName("Response"))


Response = _response_type()


def _percentage(vitals, name):
    if not vitals.HasField(name):
        return None
    gauge = getattr(vitals, name)
    if not math.isfinite(gauge.current) or not math.isfinite(gauge.max) or gauge.max <= 0:
        return None
    return min(100, max(0, 100 * gauge.current / gauge.max))


def read_stream(channel):
    call = channel.unary_stream(METHOD, response_deserializer=Response.FromString)
    # TelemetryStreamRequest is an empty Protobuf message.
    for frame in call(b"", timeout=30):
        if frame.HasField("actor") and frame.actor.HasField("vitals"):
            yield tuple(_percentage(frame.actor.vitals, key) for key in ("health", "oxygen"))
        else:
            yield None


class TelemetryReader:
    def __init__(self, publish):
        from threading import Event, Thread

        self.stop_event = Event()
        self.channel = grpc.insecure_channel(ADDRESS)
        Thread(target=self._run, args=(publish,), daemon=True).start()

    def close(self):
        self.stop_event.set()
        self.channel.close()

    def _run(self, publish):
        from time import monotonic

        try:
            while not self.stop_event.is_set():
                publish("Verbinde mit Star Citizen …", None)
                last_vitals = None
                last_received = 0.0
                try:
                    for reading in read_stream(self.channel):
                        now = monotonic()
                        if reading is not None:
                            last_vitals, last_received = reading, now
                        if now - last_received > 3:
                            last_vitals = None
                        status = "Stream verbunden" if last_vitals is not None else "Warte auf Charakterdaten …"
                        publish(status, last_vitals)
                    if not self.stop_event.is_set():
                        publish("Stream beendet · neuer Versuch …", None)
                except grpc.RpcError as error:
                    if not self.stop_event.is_set():
                        publish(f"Verbindung wird erneut versucht ({error.code().name})", None)
                self.stop_event.wait(2)
        finally:
            self.channel.close()
