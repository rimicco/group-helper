# Telemetriefelder und Anzeigenamen

Stand 19.12.2026 · 179 Pfade aus dem eingebundenen Schema. Definition ist kein Live-Liefernachweis.

Die Freigabe und jede Anzeigeauswahl sind unabhängig voneinander. `room.health` ist ein abgeleiteter HP-Prozentwert, `room.status` der gemeldete Lebensstatus. Der Raum-Anzeigename bleibt Teil der Teilnehmerliste.

## Spieler und Vitalwerte

| Anzeigename | Schema-Pfad |
| --- | --- |
| Gesundheit · Aktuell | `actor.vitals.health.current` |
| Gesundheit · Maximum | `actor.vitals.health.max` |
| Blutsauerstoffsättigung · Aktuell | `actor.vitals.oxygen.current` |
| Blutsauerstoffsättigung · Maximum | `actor.vitals.oxygen.max` |
| Nahrungsstand · Aktuell | `actor.vitals.hunger.current` |
| Nahrungsstand · Maximum | `actor.vitals.hunger.max` |
| Flüssigkeitsstand · Aktuell | `actor.vitals.thirst.current` |
| Flüssigkeitsstand · Maximum | `actor.vitals.thirst.max` |
| Körpertemperatur · Aktuell | `actor.vitals.body_temperature.current` |
| Körpertemperatur · Maximum | `actor.vitals.body_temperature.max` |
| Herzfrequenz | `actor.vitals.heart_rate` |
| Intoxikationsstufe | `actor.vitals.intoxication_level` |
| Bewegungszustand | `actor.state.locomotion` |
| Crewrolle | `actor.state.crew_role` |
| Sitzplatz | `actor.state.seat_name` |
| Kontostand | `actor.state.uec_balance` |
| Bedienmodus | `actor.state.operator_mode` |
| Spielername | `actor.state.player_name` |

## Umgebung

| Anzeigename | Schema-Pfad |
| --- | --- |
| Lokale Schwerkraft | `actor.vitals.gravity` |
| Luftdruck | `actor.vitals.pressure` |
| Außentemperatur | `actor.environment.external_temperature` |
| Umgebungsstrahlung | `actor.environment.ambient_radiation_rate` |
| Atmosphäre atembar | `actor.environment.breathable_atmosphere` |

## Aufenthaltsort und Rechtslage

| Anzeigename | Schema-Pfad |
| --- | --- |
| Ortshierarchie · Interne Orts-ID | `actor.state.location.hierarchy.id` |
| Ortshierarchie · Ortsname | `actor.state.location.hierarchy.display_name` |
| Rechtsgebiet · Interne Orts-ID | `actor.state.location.jurisdiction.id` |
| Rechtsgebiet · Ortsname | `actor.state.location.jurisdiction.display_name` |
| Armistice-Zone | `actor.state.location.armistice_zone` |
| CrimeStat | `actor.state.crime_stat` |

## Missionen und Aufträge

| Anzeigename | Schema-Pfad |
| --- | --- |
| Auftragsrevision | `actor.state.tracked_contract.revision` |
| Auftragsdefinitions-ID | `actor.state.tracked_contract.details.contract_id` |
| Auftragstitel | `actor.state.tracked_contract.details.title` |
| Auftraggeber | `actor.state.tracked_contract.details.giver_name` |
| Aktuelles Missionsziel | `actor.state.tracked_contract.details.current_objective.text` |
| Abgeschlossene Ziele | `actor.state.tracked_contract.details.objectives_completed` |
| Sichtbare Ziele insgesamt | `actor.state.tracked_contract.details.objectives_total` |
| Auftrag läuft ab | `actor.state.tracked_contract.details.ends_at_unix_ms` |

## Schiff und Systeme

| Anzeigename | Schema-Pfad |
| --- | --- |
| Schiff / Fahrzeug | `vehicle.state.name` |
| Interne Fahrzeugklasse | `vehicle.state.class_name` |
| Hersteller | `vehicle.state.manufacturer` |
| Typ | `vehicle.state.type` |
| Außenbeleuchtung | `vehicle.state.lights_enabled` |
| Türöffnung | `vehicle.state.doors.open_state` |
| Türverriegelung | `vehicle.state.doors.lock_state` |
| Reaktoren · Stromversorgung | `vehicle.state.power.powerplants` |
| Triebwerke · Stromversorgung | `vehicle.state.power.engines` |
| Waffen · Stromversorgung | `vehicle.state.power.weapons` |
| Kühler · Stromversorgung | `vehicle.state.power.coolers` |
| Lebenserhaltung · Stromversorgung | `vehicle.state.power.life_support` |
| Schwerkraftgeneratoren · Stromversorgung | `vehicle.state.power.gravity_generators` |
| Radar und Sensoren · Stromversorgung | `vehicle.state.power.sensors` |
| Schildgeneratoren · Stromversorgung | `vehicle.state.power.shield_generators` |
| Schildemitter · Stromversorgung | `vehicle.state.power.shield_emitters` |
| Fahrzeugzustand | `vehicle.state.health` |
| Master Mode | `vehicle.state.master_mode.mode` |
| Modus vollständig hochgefahren | `vehicle.state.master_mode.spooled` |

## Fluginstrumente und Treibstoff

| Anzeigename | Schema-Pfad |
| --- | --- |
| Gelandet | `vehicle.state.flight.state.is_landed` |
| Fahrwerk | `vehicle.state.flight.state.gear` |
| VTOL-Stellung | `vehicle.state.flight.state.vtol` |
| Fahrzeugtransformation | `vehicle.state.flight.state.transformation` |
| Geschwindigkeit | `vehicle.state.flight.instruments.speed` |
| Wasserstofffüllstand | `vehicle.state.flight.instruments.hydrogen_fuel` |
| Quantum-Tankfüllstand | `vehicle.state.flight.instruments.quantum_fuel` |
| G-Belastung · Aktuell | `vehicle.state.flight.instruments.g_meter.current` |
| G-Belastung · Maximum | `vehicle.state.flight.instruments.g_meter.max` |
| Boost aktiv | `vehicle.state.flight.instruments.boost.engaged` |
| Boost-Ausgabe | `vehicle.state.flight.instruments.boost.output` |
| Boost-Reserve | `vehicle.state.flight.instruments.boost.reserves` |
| Boost-Reserve kritisch | `vehicle.state.flight.instruments.boost.critical` |
| Höhe über Meeresspiegel | `vehicle.state.flight.instruments.altitude` |
| Höhe über Grund | `vehicle.state.flight.instruments.radar_altitude` |
| Steig-/Sinkgeschwindigkeit | `vehicle.state.flight.instruments.vertical_speed_indicator` |
| Atmosphärische Dichte | `vehicle.state.flight.instruments.atmospheric_density` |
| Kompasskurs | `vehicle.state.flight.instruments.heading` |

## Flugassistenz und Cockpitanzeigen

| Anzeigename | Schema-Pfad |
| --- | --- |
| Gekoppelter Flug · Verfügbar | `vehicle.state.flight.settings.ifcs_coupled.enabled` |
| Gekoppelter Flug · Aktiv | `vehicle.state.flight.settings.ifcs_coupled.active` |
| Zielunterstützung (ESP) · Verfügbar | `vehicle.state.flight.settings.ifcs_esp.enabled` |
| Zielunterstützung (ESP) · Aktiv | `vehicle.state.flight.settings.ifcs_esp.active` |
| Schwerkraftkompensation · Verfügbar | `vehicle.state.flight.settings.ifcs_gravity_compensation.enabled` |
| Schwerkraftkompensation · Aktiv | `vehicle.state.flight.settings.ifcs_gravity_compensation.active` |
| G-Safe · Verfügbar | `vehicle.state.flight.settings.ifcs_g_safe.enabled` |
| G-Safe · Aktiv | `vehicle.state.flight.settings.ifcs_g_safe.active` |
| Tempomat · Verfügbar | `vehicle.state.flight.settings.ifcs_cruise_mode.enabled` |
| Tempomat · Aktiv | `vehicle.state.flight.settings.ifcs_cruise_mode.active` |
| Boost beim Bremsen | `vehicle.state.flight.settings.ifcs_spacebreak_enables_boost` |
| Geschwindigkeitsbegrenzer · Verfügbar | `vehicle.state.flight.settings.ifcs_speed_limiter.enabled` |
| Geschwindigkeitsbegrenzer · Aktiv | `vehicle.state.flight.settings.ifcs_speed_limiter.active` |
| Annäherungshilfe · Verfügbar | `vehicle.state.flight.settings.ifcs_proximity_assist.enabled` |
| Annäherungshilfe · Aktiv | `vehicle.state.flight.settings.ifcs_proximity_assist.active` |
| Annäherungshilfe bei Landung · Verfügbar | `vehicle.state.flight.settings.ifcs_proximity_assist_landing.enabled` |
| Annäherungshilfe bei Landung · Aktiv | `vehicle.state.flight.settings.ifcs_proximity_assist_landing.active` |
| Stabilitätsassistenz · Verfügbar | `vehicle.state.flight.settings.ifcs_stability.enabled` |
| Stabilitätsassistenz · Aktiv | `vehicle.state.flight.settings.ifcs_stability.active` |
| Flugsteuerung (IFCS) · Verfügbar | `vehicle.state.flight.settings.ifcs_core.enabled` |
| Flugsteuerung (IFCS) · Aktiv | `vehicle.state.flight.settings.ifcs_core.active` |
| Erweiterte SCM-Anzeigen | `vehicle.state.flight.settings.advanced_hud_enabled_scm` |
| Erweiterte NAV-Anzeigen | `vehicle.state.flight.settings.advanced_hud_enabled_nav` |
| Ziel- und Wegpunktbeschriftungen | `vehicle.state.flight.settings.advanced_hud_labels` |
| Flugbahnvorhersage | `vehicle.state.flight.settings.course_prediction` |
| Windkompensation · Verfügbar | `vehicle.state.flight.settings.ifcs_wind_compensation.enabled` |
| Windkompensation · Aktiv | `vehicle.state.flight.settings.ifcs_wind_compensation.active` |
| G-Safe bei Boost deaktiviert | `vehicle.state.flight.settings.ifcs_g_safe_disabled_by_boost` |
| Aerodynamische Lagestabilisierung · Verfügbar | `vehicle.state.flight.settings.ifcs_command_behaviour.enabled` |
| Aerodynamische Lagestabilisierung · Aktiv | `vehicle.state.flight.settings.ifcs_command_behaviour.active` |
| Cockpit-Lichtverstärkung | `vehicle.state.flight.settings.flight_light_amplification` |

## Quantum-Reise

| Anzeigename | Schema-Pfad |
| --- | --- |
| Zustand | `vehicle.state.quantum_travel.state` |
| Spool-Fortschritt | `vehicle.state.quantum_travel.spool_ratio` |
| Kalibrierung | `vehicle.state.quantum_travel.calibration_ratio` |
| Quantum-Ziel · Interne Orts-ID | `vehicle.state.quantum_travel.destination.id` |
| Quantum-Ziel · Ortsname | `vehicle.state.quantum_travel.destination.display_name` |
| Verbleibende Reisezeit | `vehicle.state.quantum_travel.eta_seconds` |
| Verbleibende Reisestrecke | `vehicle.state.quantum_travel.remaining_distance_m` |

## Schilde und Warnungen

| Anzeigename | Schema-Pfad |
| --- | --- |
| Energiewarnung | `vehicle.state.annunciators.pwr` |
| Waffenwarnung | `vehicle.state.annunciators.wpn` |
| Triebwerkswarnung | `vehicle.state.annunciators.thr` |
| Schildwarnung | `vehicle.state.annunciators.shld` |
| Kühlungswarnung | `vehicle.state.annunciators.cool` |
| Quantum-Antriebswarnung | `vehicle.state.annunciators.qdrv` |
| Radarwarnung | `vehicle.state.annunciators.radr` |
| Annäherungswarnung | `vehicle.state.annunciators.prox` |
| Trefferwarnung | `vehicle.state.annunciators.hit` |
| Raketenwarnung | `vehicle.state.annunciators.misl` |
| Gesamtschild | `vehicle.state.shields.level` |
| Schildflächen | `vehicle.state.shields.faces` |

## Waffen und Gegenmaßnahmen

| Anzeigename | Schema-Pfad |
| --- | --- |
| Ersatz-Konvergenzentfernung | `weapons.settings.fallback_convergence_distance` |
| Vergrößerte Waffenanzeige | `weapons.settings.magnified_ui` |
| Präzisionslinien | `weapons.settings.precision_lines` |
| Gestaffeltes Feuern | `weapons.settings.staggered_fire` |
| Lag-Pips | `weapons.settings.use_lag_pips` |
| Gemeinsamer Zielvorhalt | `weapons.settings.use_single_pips` |
| Ausblendender Zielvorhalt | `weapons.settings.use_fading_pips` |
| Gimbals verriegelt | `weapons.settings.gimbals_locked` |
| Waffengruppen-Index | `weapons.preset_index` |
| Aktive Waffengruppe | `weapons.preset_name` |
| Waffenname | `weapons.weapons.name` |
| Waffe mit Strom versorgt | `weapons.weapons.is_powered` |
| Waffe feuerbereit | `weapons.weapons.ready_to_fire` |
| Waffe in aktiver Gruppe | `weapons.weapons.contained_in_preset` |
| Gegenmaßnahmentyp | `weapons.countermeasures.type` |
| Gegenmaßnahmen verbleibend | `weapons.countermeasures.amount` |
| Turm-Lichtverstärkung | `turret.light_amplification` |

## Spielereignisse

| Anzeigename | Schema-Pfad |
| --- | --- |
| Spielereignisse | `events.events.type` |

## Sitzung, Leistung und Netzwerk

| Anzeigename | Schema-Pfad |
| --- | --- |
| Frame-Nummer | `header.sequence` |
| Frame-Zeitpunkt | `header.game_time_unix_ms` |
| Zustand | `game.state` |
| Pausemenü geöffnet | `game.menu_open` |
| Spielmodus | `game.game_mode` |
| Client-FPS | `game.debug.fps` |
| Client-Framezeit | `game.debug.frame_time_ms` |
| Hauptthread-Zeit | `game.debug.main_thread_ms` |
| Renderthread-Zeit | `game.debug.render_thread_ms` |
| GPU-Zeit | `game.debug.gpu_ms` |
| Videospeicher belegt | `game.debug.vram.used_mb` |
| Videospeicherbudget | `game.debug.vram.budget_mb` |
| Ping | `game.debug.network.ping_ms` |
| Paketverlust | `game.debug.network.packet_loss_percent` |
| Datenrate empfangen | `game.debug.network.bits_per_second_in` |
| Datenrate gesendet | `game.debug.network.bits_per_second_out` |
| Server-FPS | `game.debug.server.fps` |
| Kürzeste Server-Framezeit | `game.debug.server.min_frame_time_ms` |
| Längste Server-Framezeit | `game.debug.server.max_frame_time_ms` |
| Server-Hitches | `game.debug.server.hitch_count` |
| Universumszeit | `game.debug.universe_time_unix_ms` |
| Shard-ID | `game.debug.shard_id` |
| Shard-Name | `game.debug.shard_name` |

## Force Feedback · derzeit nicht geliefert

| Anzeigename | Schema-Pfad |
| --- | --- |
| Drehachse X · Achswiderstand | `force_feedback.angular.x.resistance` |
| Drehachse X · Achsdämpfung | `force_feedback.angular.x.damping` |
| Drehachse Y · Achswiderstand | `force_feedback.angular.y.resistance` |
| Drehachse Y · Achsdämpfung | `force_feedback.angular.y.damping` |
| Drehachse Z · Achswiderstand | `force_feedback.angular.z.resistance` |
| Drehachse Z · Achsdämpfung | `force_feedback.angular.z.damping` |
| Verschiebeachse X · Achswiderstand | `force_feedback.linear.x.resistance` |
| Verschiebeachse X · Achsdämpfung | `force_feedback.linear.x.damping` |
| Verschiebeachse Y · Achswiderstand | `force_feedback.linear.y.resistance` |
| Verschiebeachse Y · Achsdämpfung | `force_feedback.linear.y.damping` |
| Verschiebeachse Z · Achswiderstand | `force_feedback.linear.z.resistance` |
| Verschiebeachse Z · Achsdämpfung | `force_feedback.linear.z.damping` |
| Rückstoßintensität | `force_feedback.gunfire` |
| Stick-Shaker-Intensität | `force_feedback.stick_shaker` |
