"""Overlay presets, field labels and per-user preferences."""

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import uuid4

ROOM_OVERLAY = "room-group"
COMPACT = "Kompakt"
DETAIL = "Aufgeklappt"
HIDDEN = "Aus"
MODES = (COMPACT, DETAIL, HIDDEN)
ROOM_FIELDS = {
    "room.name": "Anzeigename",
    "room.health": "Gesundheit (HP)",
    "room.status": "Status",
}
OXYGEN = "local.oxygen_percent"
OXYGEN_PATH = "actor.vitals.oxygen"
PRESETS = {
    "Raum, Gruppeninfo Overlay": ("Gruppe", {key: COMPACT for key in ROOM_FIELDS}),
    "Schiffswerte": ("Schiffswerte", {
        "vehicle.state.flight.instruments.speed": COMPACT,
        "vehicle.state.flight.instruments.hydrogen_fuel": COMPACT,
        "vehicle.state.flight.instruments.boost.reserves": COMPACT,
        "vehicle.state.flight.instruments.quantum_fuel": DETAIL,
        "vehicle.state.flight.instruments.altitude": DETAIL,
        "vehicle.state.flight.state.gear": DETAIL,
        "vehicle.state.master_mode.mode": DETAIL,
    }),
    "Umgebung": ("Umgebung", {
        OXYGEN: COMPACT,
        "actor.vitals.pressure": COMPACT,
        "actor.vitals.gravity": COMPACT,
        "actor.environment.external_temperature": DETAIL,
        "actor.environment.breathable_atmosphere": DETAIL,
        "actor.environment.ambient_radiation_rate": DETAIL,
        "vehicle.state.flight.instruments.g_meter.current": DETAIL,
    }),
    "Benutzerdefiniert": ("", {}),
}
FIELD_LABELS = {
    **ROOM_FIELDS,
    OXYGEN: "Sauerstoff (%)",
    "vehicle.state.flight.instruments.speed": "Tempo",
    "vehicle.state.flight.instruments.hydrogen_fuel": "Wasserstoff",
    "vehicle.state.flight.instruments.boost.reserves": "Boost-Reserve",
    "vehicle.state.flight.instruments.quantum_fuel": "Quantum-Treibstoff",
    "vehicle.state.flight.instruments.altitude": "Flughöhe",
    "vehicle.state.flight.state.gear": "Fahrwerk",
    "vehicle.state.master_mode.mode": "Flugmodus",
    "vehicle.state.flight.instruments.g_meter.current": "G-Last im Cockpit",
    "actor.vitals.pressure": "Druck",
    "actor.vitals.gravity": "Lokale Gravitation",
    "actor.environment.external_temperature": "Außentemperatur",
    "actor.environment.breathable_atmosphere": "Atembare Atmosphäre",
    "actor.environment.ambient_radiation_rate": "Umgebungsstrahlung",
}


def field_label(key):
    return FIELD_LABELS.get(key, " · ".join(key.split(".")[-2:]))


def game_fields(keys):
    paths = {key for key in keys if key not in ROOM_FIELDS and key != OXYGEN}
    if OXYGEN in keys:
        paths.update((f"{OXYGEN_PATH}.current", f"{OXYGEN_PATH}.max"))
    return paths


@dataclass
class OverlayProfile:
    id: str
    preset: str
    title: str
    fields: dict[str, str]
    border: bool = False
    opacity: int = 86
    position: tuple[int, int] | None = None

    @classmethod
    def from_preset(cls, preset, profile_id=None):
        title, fields = PRESETS[preset]
        return cls(profile_id or uuid4().hex, preset, title, fields.copy())


def config_directory():
    default = Path.home() / ".config"
    base = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CONFIG_HOME") or default)
    return base / "Telemetrie Helfer" / "overlays"


class OverlayStore:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory is not None else config_directory()

    def load(self):
        profiles = {}
        for path in sorted(self.directory.glob("*.json")):
            try:
                profile = self._load(path)
                profiles[profile.id] = profile
            except (OSError, ValueError, TypeError, KeyError):
                continue
        profiles.setdefault(ROOM_OVERLAY, OverlayProfile.from_preset(next(iter(PRESETS)), ROOM_OVERLAY))
        return profiles

    @staticmethod
    def _load(path):
        if not re.fullmatch(r"room-group|[0-9a-f]{32}", path.stem):
            raise ValueError("Ungültige Overlay-ID.")
        data = json.loads(path.read_text(encoding="utf-8"))
        preset = data["preset"]
        title = data["title"]
        modes = data["fields"]
        if preset not in PRESETS or not isinstance(title, str) or not isinstance(modes, dict):
            raise ValueError("Ungültige Overlay-Einstellungen.")
        opacity = data.get("opacity", 86)
        if type(opacity) is not int or not 20 <= opacity <= 100:
            opacity = 86
        position = data.get("position")
        if isinstance(position, list) and len(position) == 2 and all(type(c) is int for c in position):
            position = tuple(position)
        else:
            position = None
        fields = {key: mode for key, mode in modes.items() if mode in (COMPACT, DETAIL)}
        return OverlayProfile(path.stem, preset, title[:80], fields, data.get("border") is True, opacity, position)

    def save(self, profile):
        self.directory.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.directory, delete=False) as temp:
                temp_path = Path(temp.name)
                json.dump(asdict(profile), temp, ensure_ascii=False, indent=2)
            temp_path.replace(self.directory / f"{profile.id}.json")
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def delete(self, profile_id):
        (self.directory / f"{profile_id}.json").unlink(missing_ok=True)
