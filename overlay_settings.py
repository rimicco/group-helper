"""Overlay presets, field labels and per-user preferences."""

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import uuid4
from telemetry_fields import HUD_FIELDS, ROOM_FIELDS, field_label, theme_for

ROOM_OVERLAY = "room-group"
COMPACT = "Kompakt"
DETAIL = "Aufgeklappt"
HIDDEN = "Aus"
MODES = (COMPACT, DETAIL, HIDDEN)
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
PRESETS.update({
    "Vitalwerte": ("Vitalwerte", {"room.name": COMPACT, "room.health": COMPACT, "room.status": COMPACT,
        "actor.vitals.oxygen.current": DETAIL, "actor.vitals.oxygen.max": DETAIL, "actor.vitals.heart_rate": DETAIL}),
    "Quantum-Reise": ("Quantum-Reise", {f"vehicle.state.quantum_travel.{key}": COMPACT for key in
        ("state", "destination.display_name", "eta_seconds", "remaining_distance_m")}),
    "Schilde und Warnungen": ("Schilde und Warnungen", {"vehicle.state.shields.level": COMPACT,
        "vehicle.state.shields.faces": DETAIL, "vehicle.state.annunciators.misl": COMPACT, "vehicle.state.annunciators.hit": COMPACT}),
    "Missionen": ("Missionen", {f"actor.state.tracked_contract.details.{key}": COMPACT for key in
        ("title", "current_objective.text", "objectives_completed", "objectives_total")}),
    "Aufenthaltsort und Rechtslage": ("Aufenthaltsort", {
        "actor.state.location.hierarchy.display_name": COMPACT,
        "actor.state.location.jurisdiction.display_name": DETAIL,
        "actor.state.location.armistice_zone": DETAIL, "actor.state.crime_stat": COMPACT}),
    "Flugassistenz": ("Flugassistenz", {
        "vehicle.state.flight.settings.ifcs_coupled.active": COMPACT,
        "vehicle.state.flight.settings.ifcs_g_safe.active": COMPACT,
        "vehicle.state.flight.settings.ifcs_cruise_mode.active": DETAIL}),
    "Waffen und Gegenmaßnahmen": ("Waffen", {
        "weapons.preset_name": COMPACT, "weapons.weapons.name": DETAIL,
        "weapons.weapons.ready_to_fire": COMPACT, "weapons.countermeasures.amount": COMPACT}),
    "Spielereignisse": ("Ereignisse", {"events.events.type": COMPACT}),
    "Schiff und Systeme": ("Schiff und Systeme", {
        "vehicle.state.name": COMPACT, "vehicle.state.health": COMPACT,
        "vehicle.state.power.engines": COMPACT, "vehicle.state.doors.lock_state": DETAIL}),
})

PRESET_THEMES = {
    "Schiffswerte": {"flight"}, "Umgebung": {"environment"}, "Vitalwerte": {"vitals"},
    "Quantum-Reise": {"quantum"}, "Schilde und Warnungen": {"shields"},
    "Missionen": {"missions"}, "Aufenthaltsort und Rechtslage": {"location"},
    "Flugassistenz": {"assists"}, "Waffen und Gegenmaßnahmen": {"weapons"},
    "Spielereignisse": {"events"}, "Schiff und Systeme": {"ship"},
}


def preset_fields(preset, schema_keys):
    if preset == next(iter(PRESETS)):
        return set(ROOM_FIELDS)
    keys = set(schema_keys) | set(ROOM_FIELDS) | {OXYGEN}
    if preset == "Benutzerdefiniert":
        return {key for key in keys if theme_for(key) not in ("technical", "haptics")}
    return {key for key in keys if theme_for(key) in PRESET_THEMES[preset]}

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
    hide_own_hud: bool = True
    hud_fields: list[str] = field(default_factory=lambda: sorted(HUD_FIELDS))
    content_version: int = 0
    disabled_fields: list[str] = field(default_factory=list)

    def apply_catalog(self, schema_keys):
        if self.preset == "Benutzerdefiniert":
            self.content_version = 2
            return
        permitted = preset_fields(self.preset, schema_keys)
        if self.content_version < 2:
            self.fields = {key: COMPACT for key in sorted(permitted)}
            self.disabled_fields = []
        self.disabled_fields = sorted(set(self.disabled_fields) & permitted)
        self.fields = {key: self.fields.get(key, COMPACT) for key in sorted(permitted)
                       if key not in self.disabled_fields}
        self.content_version = 2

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
        if not (self.directory / ".room-group.deleted").exists():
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
        hud = data.get("hud_fields", sorted(HUD_FIELDS))
        hud = [key for key in hud if isinstance(key, str)] if isinstance(hud, list) else sorted(HUD_FIELDS)
        disabled = data.get("disabled_fields", [])
        disabled = [key for key in disabled if isinstance(key, str)] if isinstance(disabled, list) else []
        return OverlayProfile(path.stem, preset, title[:80], fields, data.get("border") is True, opacity, position,
                              data.get("hide_own_hud", True) is True, hud,
                              2 if data.get("content_version") == 2 else 0, disabled)

    def save(self, profile):
        self.directory.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.directory, delete=False) as temp:
                temp_path = Path(temp.name)
                json.dump(asdict(profile), temp, ensure_ascii=False, indent=2)
            temp_path.replace(self.directory / f"{profile.id}.json")
            if profile.id == ROOM_OVERLAY:
                (self.directory / ".room-group.deleted").unlink(missing_ok=True)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def delete(self, profile_id):
        if profile_id == ROOM_OVERLAY:
            self.directory.mkdir(parents=True, exist_ok=True)
            (self.directory / ".room-group.deleted").write_text("Vom Nutzer entfernt.\n", encoding="utf-8")
        (self.directory / f"{profile_id}.json").unlink(missing_ok=True)

