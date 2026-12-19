"""One German field catalogue for reading, sharing and both display types."""

import json
import math
from datetime import datetime, timezone

THEMES = {
    "vitals": "Spieler und Vitalwerte", "environment": "Umgebung",
    "location": "Aufenthaltsort und Rechtslage", "missions": "Missionen und Aufträge",
    "ship": "Schiff und Systeme", "flight": "Fluginstrumente und Treibstoff",
    "assists": "Flugassistenz und Cockpitanzeigen", "quantum": "Quantum-Reise",
    "shields": "Schilde und Warnungen", "weapons": "Waffen und Gegenmaßnahmen",
    "events": "Spielereignisse", "technical": "Sitzung, Leistung und Netzwerk",
    "haptics": "Force Feedback · derzeit nicht geliefert",
}
ROOM_FIELDS = {"room.name": "Anzeigename", "room.health": "Gesundheit (HP)", "room.status": "Lebensstatus"}
WORDS = dict(line.split("=", 1) for line in """
sequence=Frame-Nummer
game_time_unix_ms=Frame-Zeitpunkt
name=Name
class_name=Interne Fahrzeugklasse
manufacturer=Hersteller
type=Typ
lights_enabled=Außenbeleuchtung
open_state=Türöffnung
lock_state=Türverriegelung
pwr=Energiewarnung
wpn=Waffenwarnung
thr=Triebwerkswarnung
shld=Schildwarnung
cool=Kühlungswarnung
qdrv=Quantum-Antriebswarnung
radr=Radarwarnung
prox=Annäherungswarnung
hit=Trefferwarnung
misl=Raketenwarnung
is_landed=Gelandet
gear=Fahrwerk
vtol=VTOL-Stellung
transformation=Fahrzeugtransformation
ifcs_coupled=Gekoppelter Flug
ifcs_esp=Zielunterstützung (ESP)
ifcs_gravity_compensation=Schwerkraftkompensation
ifcs_g_safe=G-Safe
ifcs_cruise_mode=Tempomat
ifcs_spacebreak_enables_boost=Boost beim Bremsen
ifcs_speed_limiter=Geschwindigkeitsbegrenzer
ifcs_proximity_assist=Annäherungshilfe
ifcs_proximity_assist_landing=Annäherungshilfe bei Landung
ifcs_stability=Stabilitätsassistenz
ifcs_core=Flugsteuerung (IFCS)
advanced_hud_enabled_scm=Erweiterte SCM-Anzeigen
advanced_hud_enabled_nav=Erweiterte NAV-Anzeigen
advanced_hud_labels=Ziel- und Wegpunktbeschriftungen
course_prediction=Flugbahnvorhersage
ifcs_wind_compensation=Windkompensation
ifcs_g_safe_disabled_by_boost=G-Safe bei Boost deaktiviert
ifcs_command_behaviour=Aerodynamische Lagestabilisierung
flight_light_amplification=Cockpit-Lichtverstärkung
enabled=Verfügbar
active=Aktiv
speed=Geschwindigkeit
hydrogen_fuel=Wasserstofffüllstand
quantum_fuel=Quantum-Tankfüllstand
g_meter=G-Belastung
current=Aktuell
max=Maximum
engaged=Boost aktiv
output=Boost-Ausgabe
reserves=Boost-Reserve
critical=Boost-Reserve kritisch
altitude=Höhe über Meeresspiegel
radar_altitude=Höhe über Grund
vertical_speed_indicator=Steig-/Sinkgeschwindigkeit
atmospheric_density=Atmosphärische Dichte
heading=Kompasskurs
powerplants=Reaktoren
engines=Triebwerke
weapons=Waffen
coolers=Kühler
life_support=Lebenserhaltung
gravity_generators=Schwerkraftgeneratoren
sensors=Radar und Sensoren
shield_generators=Schildgeneratoren
shield_emitters=Schildemitter
level=Gesamtschild
faces=Schildflächen
health=Gesundheit
mode=Master Mode
spooled=Modus vollständig hochgefahren
state=Zustand
spool_ratio=Spool-Fortschritt
calibration_ratio=Kalibrierung
id=Interne Orts-ID
display_name=Ortsname
eta_seconds=Verbleibende Reisezeit
remaining_distance_m=Verbleibende Reisestrecke
fallback_convergence_distance=Ersatz-Konvergenzentfernung
magnified_ui=Vergrößerte Waffenanzeige
precision_lines=Präzisionslinien
staggered_fire=Gestaffeltes Feuern
use_lag_pips=Lag-Pips
use_single_pips=Gemeinsamer Zielvorhalt
use_fading_pips=Ausblendender Zielvorhalt
gimbals_locked=Gimbals verriegelt
preset_index=Waffengruppen-Index
preset_name=Aktive Waffengruppe
is_powered=Waffe mit Strom versorgt
ready_to_fire=Waffe feuerbereit
contained_in_preset=Waffe in aktiver Gruppe
amount=Gegenmaßnahmen verbleibend
oxygen=Blutsauerstoffsättigung
hunger=Nahrungsstand
thirst=Flüssigkeitsstand
body_temperature=Körpertemperatur
heart_rate=Herzfrequenz
gravity=Lokale Schwerkraft
pressure=Luftdruck
intoxication_level=Intoxikationsstufe
locomotion=Bewegungszustand
crew_role=Crewrolle
seat_name=Sitzplatz
uec_balance=Kontostand
operator_mode=Bedienmodus
armistice_zone=Armistice-Zone
revision=Auftragsrevision
contract_id=Auftragsdefinitions-ID
title=Auftragstitel
giver_name=Auftraggeber
text=Aktuelles Missionsziel
objectives_completed=Abgeschlossene Ziele
objectives_total=Sichtbare Ziele insgesamt
ends_at_unix_ms=Auftrag läuft ab
crime_stat=CrimeStat
player_name=Spielername
external_temperature=Außentemperatur
ambient_radiation_rate=Umgebungsstrahlung
breathable_atmosphere=Atmosphäre atembar
resistance=Achswiderstand
damping=Achsdämpfung
gunfire=Rückstoßintensität
stick_shaker=Stick-Shaker-Intensität
light_amplification=Turm-Lichtverstärkung
menu_open=Pausemenü geöffnet
game_mode=Spielmodus
fps=Client-FPS
frame_time_ms=Client-Framezeit
main_thread_ms=Hauptthread-Zeit
render_thread_ms=Renderthread-Zeit
gpu_ms=GPU-Zeit
used_mb=Videospeicher belegt
budget_mb=Videospeicherbudget
ping_ms=Ping
packet_loss_percent=Paketverlust
bits_per_second_in=Datenrate empfangen
bits_per_second_out=Datenrate gesendet
min_frame_time_ms=Kürzeste Server-Framezeit
max_frame_time_ms=Längste Server-Framezeit
hitch_count=Server-Hitches
universe_time_unix_ms=Universumszeit
shard_id=Shard-ID
shard_name=Shard-Name
""".strip().splitlines())


def theme_for(key):
    if key.startswith(("game.", "header.")): return "technical"
    if key.startswith("force_feedback."): return "haptics"
    if key.startswith("events."): return "events"
    if key.startswith(("weapons.", "turret.")): return "weapons"
    if "tracked_contract" in key: return "missions"
    if ".location." in key or key.endswith("crime_stat"): return "location"
    if key.startswith("actor.environment.") or key.endswith((".gravity", ".pressure")): return "environment"
    if key.startswith(("actor.", "room.", "local.")): return "vitals"
    if ".annunciators." in key or ".shields." in key: return "shields"
    if ".quantum_travel." in key: return "quantum"
    if ".flight.settings." in key: return "assists"
    if ".flight." in key: return "flight"
    return "ship"


def field_label(key):
    if key in ROOM_FIELDS: return ROOM_FIELDS[key]
    if key == "local.oxygen_percent": return "Blutsauerstoff (%)"
    parts = key.split(".")
    leaf = parts[-1]
    if leaf in ("current", "max", "enabled", "active"):
        return f"{WORDS.get(parts[-2], parts[-2])} · {WORDS[leaf]}"
    if key == "vehicle.state.health": return "Fahrzeugzustand"
    if key == "vehicle.state.name": return "Schiff / Fahrzeug"
    if ".power." in key: return WORDS[leaf] + " · Stromversorgung"
    if ".hierarchy." in key: return "Ortshierarchie · " + WORDS[leaf]
    if ".jurisdiction." in key: return "Rechtsgebiet · " + WORDS[leaf]
    if ".destination." in key: return "Quantum-Ziel · " + WORDS[leaf]
    if key == "events.events.type": return "Spielereignisse"
    if key == "weapons.countermeasures.type": return "Gegenmaßnahmentyp"
    if key == "weapons.weapons.name": return "Waffenname"
    if key == "game.debug.server.fps": return "Server-FPS"
    if key.startswith("force_feedback.") and len(parts) == 4:
        return ("Drehachse" if parts[1] == "angular" else "Verschiebeachse") + f" {parts[2].upper()} · {WORDS[leaf]}"
    return WORDS.get(leaf, leaf.replace("_", " ").capitalize())


HUD_FIELDS = frozenset({"room.health", "room.status", "local.oxygen_percent",
    "vehicle.state.health", "vehicle.state.shields.level", "vehicle.state.master_mode.mode",
    "vehicle.state.flight.instruments.speed", "vehicle.state.flight.instruments.hydrogen_fuel",
    "vehicle.state.flight.instruments.quantum_fuel", "vehicle.state.flight.instruments.altitude",
    "vehicle.state.flight.instruments.radar_altitude", "vehicle.state.flight.instruments.heading",
    "vehicle.state.flight.instruments.boost.reserves"} |
    {f"actor.vitals.{name}.{part}" for name in ("health", "oxygen", "hunger", "thirst") for part in ("current", "max")})


def present(value):
    """Zero and False are real measurements; empty collections and text are not."""
    if value is None: return False
    if isinstance(value, str): return bool(value.strip())
    if isinstance(value, (list, tuple, dict)): return any(present(v) for v in (value.values() if isinstance(value, dict) else value))
    return not isinstance(value, float) or math.isfinite(value)


def formatted(key, value):
    if isinstance(value, list): return " · ".join(formatted(key, v) for v in value if present(v))
    if isinstance(value, bool): return "Ja" if value else "Nein"
    if not present(value): return "–"
    if type(value) in (float, int):
        if key.endswith("unix_ms"):
            try: return datetime.fromtimestamp(value / 1000, timezone.utc).strftime("%d.%m.%Y %H:%M UTC")
            except (ValueError, OverflowError, OSError): return "Zeitpunkt ungültig"
        if key.endswith(("_fuel", "spool_ratio", "calibration_ratio", ".reserves", ".output")) or key in ("vehicle.state.health", "vehicle.state.shields.level", "vehicle.state.shields.faces"):
            return f"{value * 100:.0f} %"
        unit = ""
        if key.endswith(("_ms", "ping_ms")): unit = " ms"
        elif key.endswith(("used_mb", "budget_mb")): unit = " MiB"
        elif key.endswith("eta_seconds"): unit = " s"
        elif key.endswith((".speed", "vertical_speed_indicator")): unit = " m/s"
        elif key.endswith((".altitude", "radar_altitude", "remaining_distance_m")): unit = " m"
        elif key.endswith(("body_temperature.current", "body_temperature.max", "external_temperature")): unit = " °C"
        elif key.endswith("heart_rate"): unit = " /min"
        elif key.endswith(".gravity"): unit = " G"
        elif key.endswith(".pressure"): unit = " atm"
        elif key.endswith("atmospheric_density"): unit = " kg/m³"
        elif key.endswith(".heading"): unit = "°"
        elif key.endswith("packet_loss_percent"): unit = " %"
        elif "bits_per_second" in key: unit = " bit/s"
        elif key.endswith("uec_balance"): unit = " UEC"
        return f"{value:,.1f}".rstrip("0").rstrip(".") + unit
    if isinstance(value, str) and value.isupper() and "_" in value:
        translations = {"ALIVE": "Lebt", "DEAD": "Tot", "DOWNED": "Kampfunfähig", "ON_FOOT": "Zu Fuß", "SEATED": "Sitzend", "EVA": "EVA", "PILOT": "Pilot", "GUNNER": "Turmschütze", "CREW": "Besatzung", "OFF": "Aus", "ON": "An", "IDLE": "Bereit", "ALIGNING": "Ausrichten", "TRAVELING": "Reise läuft", "COOLDOWN": "Abkühlphase", "OPENED": "Offen", "CLOSED": "Geschlossen", "LOCKED": "Verriegelt", "UNLOCKED": "Entriegelt", "NOMINAL": "Normal", "UNSPECIFIED": "Unbekannt"}
        for prefix in ("GAME_EVENT_TYPE_ACTOR_", "ACTOR_LOCOMOTION_STATE_", "ACTOR_CREW_ROLE_", "ACTOR_OPERATOR_MODE_", "VEHICLE_MASTER_MODE_", "VEHICLE_COMPONENT_DEPLOYMENT_STATE_", "QUANTUM_TRAVEL_STATE_", "DOOR_OPEN_STATE_", "DOOR_LOCK_STATE_", "ANNUNCIATOR_STATE_", "COUNTERMEASURE_TYPE_", "VEHICLE_TYPE_", "GAME_STATE_"):
            value = value.removeprefix(prefix)
        if value in ("SCM", "NAV", "EVA", "VTOL"): return value
        return translations.get(value, value.replace("_", " ").capitalize())
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
