"""Desktop window for individually selected Star Citizen telemetry fields."""

import sys
from queue import Queue, Empty
import webbrowser
from threading import Lock, Thread
from time import monotonic
import tkinter as tk
from tkinter import messagebox, ttk

from game_session import TEST_CHANNELS
from group_room import GroupRoom
from overlays import OverlayManager, display_value
from room import gauge_percent
from credentials import CredentialStore, CredentialError
from setup_dialog import SetupDialog
from preferences import Preferences
from field_picker import FieldPicker
from telemetry_fields import THEMES, field_label, formatted, theme_for
from version_check import APP_VERSION, check_releases
from telemetry import (
    ADDRESS, CHECK_SECONDS, MISSING, STALE_AFTER, VITAL_FIELDS, TelemetryCheck, TelemetryReader,
    FrameCache, catalog, field_value, probe_telemetry,
)

GROUP_NAMES = {
    "header": "Frame-Kopf", "actor": "Charakter", "vehicle": "Fahrzeug",
    "weapons": "Waffen", "events": "Ereignisse", "force_feedback": "Force Feedback",
    "turret": "Geschützturm", "game": "Spiel",
}
HEALTH_FIELDS = (
    "actor.vitals.health.current",
    "actor.vitals.health.max",
)
ACTOR_EVENT_PATH = "events.events.type"
LIFE_EVENTS = {
    "GAME_EVENT_TYPE_ACTOR_SPAWN": "alive",
    "GAME_EVENT_TYPE_ACTOR_RESPAWN": "alive",
    "GAME_EVENT_TYPE_ACTOR_DOWNED": "downed",
    "GAME_EVENT_TYPE_ACTOR_DEAD": "dead",
}



def reported_life(events):
    return next((LIFE_EVENTS[event] for event in reversed(events) if event in LIFE_EVENTS), None)


def checkbox_image(master, checked, scale):
    image = tk.PhotoImage(master=master, width=round(27 * scale), height=round(22 * scale))

    def rectangle(color, *bounds):
        image.put(color, to=tuple(round(point * scale) for point in bounds))

    rectangle("#285c52" if checked else "#53677b", 1, 1, 21, 21)
    rectangle("#166a54" if checked else "#ffffff", 3, 3, 19, 19)
    if checked:
        for x, y in ((6, 10), (7, 11), (8, 12), (9, 13), (10, 12),
                     (11, 11), (12, 10), (13, 9), (14, 8), (15, 7)):
            rectangle("#ffffff", x, y, x + 2, y + 2)
    return image


class GroupHelper(ttk.Frame):
    def __init__(self, window, response_type):
        super().__init__(window, padding=20)
        self.pack(fill="both", expand=True)
        self.window = window
        self.response_type = response_type
        self.reader = None
        self.preferences = Preferences()
        self.credentials = CredentialStore()
        self.passphrase = ""
        self.remembered = False
        self.setup_window = None
        try:
            self.passphrase = self.credentials.load() or ""
            self.remembered = bool(self.passphrase)
        except CredentialError:
            pass
        self.shared_fields = set(self.preferences.get("shared_fields", ["room.health", "room.status"]))
        self.frame_cache = FrameCache()
        self.release_results = Queue()
        self.release_url = ""
        self.update_started = False
        self.generation = 0
        self.lock = Lock()
        self.snapshot = {}
        self.connection = "Telemetrieabfrage deaktiviert"
        self.query_enabled = False
        self.room_needs_vitals = False
        self.overlay_fields = set()
        self.life = None
        self.last_frame_at = 0.0
        self.last_health = None
        self.check = None
        self.check_timer = None
        self.fields = {}
        self.enabled = set()

        window.title(f"Telemetrie Helfer {APP_VERSION} · Star Citizen")
        window.geometry("1060x800")
        window.minsize(630, 475)
        window.protocol("WM_DELETE_WINDOW", self.close)

        ttk.Label(self, text="Verbindung", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        self.query = tk.BooleanVar(value=False)
        startbar = ttk.Frame(self)
        startbar.pack(fill="x", pady=(8, 4))
        ttk.Style(self).configure("Start.TButton", font=("Segoe UI", 12, "bold"), padding=(14, 8))
        self.start_button = ttk.Button(startbar, text="▶ Telemetrie starten", command=self.start_telemetry, style="Start.TButton")
        self.start_button.pack(side="left", padx=(0, 7))
        self.stop_button = ttk.Button(startbar, text="■ Telemetrie stoppen", command=self.stop_telemetry)
        self.stop_button.pack(side="left", padx=(0, 7))
        ttk.Button(startbar, text="Telemetrie einrichten …", command=self.open_setup).pack(side="left")
        ttk.Label(self, text="Für eigene Spieldaten zuerst die Passphrase hinterlegen. Als Zuschauer kannst du direkt einem Gruppenraum beitreten.", wraplength=950).pack(anchor="w", pady=4)
        self.status = tk.StringVar()
        ttk.Label(self, textvariable=self.status, wraplength=530).pack(anchor="w", pady=(8, 4))

        actions = ttk.Frame(self)
        actions.pack(anchor="w", pady=(0, 6))
        self.check_button = ttk.Button(actions, text="Telemetrie testen", command=self.request_check)
        self.check_button.pack(side="left")
        self.notice = tk.StringVar()
        ttk.Label(self, textvariable=self.notice, wraplength=530).pack(anchor="w", pady=(0, 6))

        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True)
        self.overlays = OverlayManager(tabs)
        self.group = GroupRoom(tabs, self.overlays)
        sharing_tab = ttk.Frame(tabs, padding=12)
        ttk.Label(sharing_tab, text="Du bestimmst, welche deiner Daten andere erhalten. Abgewählte Felder werden nicht übertragen. Dein Raum-Anzeigename bleibt in der Teilnehmerliste sichtbar.", wraplength=900).pack(anchor="w", pady=(0, 8))
        self.sharing_picker = FieldPicker(sharing_tab, [key for path in catalog(response_type.DESCRIPTOR) if theme_for(key := ".".join(f.name for f in path)) != "haptics"] + ["room.health", "room.status"], self.shared_fields, self.change_sharing)
        self.sharing_picker.pack(fill="both", expand=True)
        tabs.add(self.group, text="Gruppenraum")
        tabs.add(self.overlays, text="Overlays")
        tabs.add(sharing_tab, text="Datenfreigabe")
        telemetry_tab = ttk.Frame(tabs, padding=12)
        tabs.add(telemetry_tab, text="Telemetriefelder")

        ttk.Label(telemetry_tab, text="Gruppe aufklappen. Kästchen anklicken oder Feld auswählen und Leertaste drücken.").pack(
            anchor="w", pady=(2, 6)
        )
        panel = ttk.Frame(telemetry_tab)
        panel.pack(fill="both", expand=True)
        panel.rowconfigure(0, weight=1)
        panel.columnconfigure(0, weight=1)
        scale = max(1, self.winfo_fpixels("1i") / 96)
        self.checkbox_images = {checked: checkbox_image(self, checked, scale) for checked in (False, True)}
        ttk.Style(self).configure("Telemetry.Treeview", rowheight=round(30 * scale))
        self.tree = ttk.Treeview(panel, columns=("value",), selectmode="browse", style="Telemetry.Treeview")
        self.tree.heading("#0", text="Feld")
        self.tree.heading("value", text="Letzter aktueller Wert")
        self.tree.column("#0", width=340, minwidth=200)
        self.tree.column("value", width=360, minwidth=170)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(panel, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<ButtonRelease-1>", self.toggle_click)
        self.tree.bind("<space>", self.toggle_key)
        self.tree.bind("<Double-1>", self.inspect)
        self.build_tree()
        self.overlays.set_catalog(self.fields)
        self.version_notice = tk.StringVar(master=self, value=f"Version {APP_VERSION} · Versionsprüfung …")
        versionbar = ttk.Frame(self)
        versionbar.pack(fill="x", pady=(8, 0))
        ttk.Label(versionbar, textvariable=self.version_notice).pack(side="left")
        self.release_button = ttk.Button(versionbar, text="Neue Version / Neuerungen öffnen", command=lambda: webbrowser.open(self.release_url))
        self.include_previews = tk.BooleanVar(master=self, value=self.preferences.get("include_previews", "-" in APP_VERSION) is True)
        ttk.Checkbutton(versionbar, text="Testversionen berücksichtigen (ab nächstem Start)", variable=self.include_previews, command=self.save_update_preference).pack(side="right")
        self.after(500, self.check_version_once)
        self.timer = self.after(150, self.refresh)

    def build_tree(self):
        paths = list(catalog(self.response_type.DESCRIPTOR))
        for theme, title in THEMES.items():
            parent = "theme:" + theme
            self.tree.insert("", "end", iid=parent, text=title, open=theme == "vitals", image=self.checkbox_images[False])
            for path in paths:
                key = ".".join(field.name for field in path)
                if theme_for(key) != theme: continue
                self.fields[key] = path
                checked = key in VITAL_FIELDS
                if checked: self.enabled.add(key)
                self.tree.insert(parent, "end", iid=key, text=field_label(key), image=self.checkbox_images[checked],
                                 values=("Abfrage aus" if checked else "Aus",))

    def change_sharing(self, keys):
        self.shared_fields = keys
        try: self.preferences.set("shared_fields", sorted(keys))
        except OSError: self.notice.set("Freigabe ist aktiv, konnte aber nicht dauerhaft gespeichert werden.")

    def save_update_preference(self):
        try: self.preferences.set("include_previews", self.include_previews.get())
        except OSError: self.notice.set("Versionskanal konnte nicht gespeichert werden.")

    def check_version_once(self):
        if self.update_started: return
        self.update_started = True
        include = self.include_previews.get()
        Thread(target=lambda: self.release_results.put(check_releases(include)), daemon=True).start()

    def open_setup(self, after_setup=None):
        if self.setup_window is not None and self.setup_window.winfo_exists():
            self.setup_window.lift()
            return
        def apply(phrase, remember):
            if remember: self.credentials.save(phrase)
            elif self.remembered: self.credentials.delete()
            was_reading = self.query.get()
            if was_reading: self.stop_telemetry()
            self.passphrase, self.remembered = phrase, remember
            self.notice.set("Passphrase geschützt gespeichert." if remember else "Passphrase nur für diese Sitzung hinterlegt." if phrase else "Passphrase entfernt.")
            if phrase and (was_reading or after_setup is not None):
                self.after_idle(after_setup or self.start_telemetry)
        self.setup_window = SetupDialog(self.window, self.passphrase, self.remembered, apply)

    def start_telemetry(self):
        if not self.passphrase:
            self.open_setup(self.start_telemetry)
            return
        self.query.set(True)
        self.toggle_reader()

    def stop_telemetry(self):
        self.query.set(False)
        self.toggle_reader()

    def request_check(self):
        if not self.passphrase:
            self.open_setup(self.start_check)
        else: self.start_check()

    def toggle_click(self, event):
        if self.tree.identify_element(event.x, event.y).rsplit(".", 1)[-1] == "image":
            self.toggle_field(self.tree.identify_row(event.y))

    def toggle_key(self, _event):
        self.toggle_field(self.tree.focus())
        return "break"

    def inspect(self, event):
        if self.tree.identify_column(event.x) != "#1":
            return
        field = self.tree.identify_row(event.y)
        if field in self.fields:
            messagebox.showinfo(field, self.tree.set(field, "value"), parent=self.window)

    def toggle_field(self, field):
        if field.startswith("theme:"):
            keys = self.tree.get_children(field)
            remove = set(keys) <= self.enabled
            for key in keys:
                if (key in self.enabled) == remove: self.toggle_field(key)
            self.tree.item(field, image=self.checkbox_images[not remove])
            return
        if field not in self.fields:
            return
        with self.lock:
            checked = field not in self.enabled
            if checked:
                self.enabled.add(field)
            else:
                self.enabled.remove(field)
                self.snapshot.pop(field, None)
        self.tree.item(field, image=self.checkbox_images[checked])
        self.render()

    def toggle_reader(self):
        with self.lock:
            self.query_enabled = self.query.get()
            self.snapshot.clear()
            self.frame_cache.clear()
            self.life = self.last_health = None
            self.last_frame_at = 0.0
        self.sync_reader()
        self.render()

    def sync_reader(self):
        reading_required = self.query_enabled or self.check is not None
        if reading_required == (self.reader is not None):
            return
        with self.lock:
            self.generation += 1
            generation = self.generation
            self.snapshot.clear()
            self.frame_cache.clear()
            self.connection = "Verbinde mit Star Citizen …" if reading_required else "Telemetrieabfrage deaktiviert"
        if not reading_required:
            self.reader.close()
            self.reader = None
            return

        def publish(status, frame):
            with self.lock:
                if generation != self.generation:
                    return
                self.connection = status
                if frame is None:
                    self.snapshot.clear()
                    self.life = self.last_health = None
                    self.last_frame_at = 0.0
                    return
                if self.check is not None:
                    self.check.observe(frame)
                if self.query_enabled:
                    now = monotonic()
                    self.last_frame_at = now
                    event_path = self.fields.get(ACTOR_EVENT_PATH)
                    if event_path is not None:
                        events = field_value(frame, event_path)
                        if isinstance(events, list):
                            life = reported_life(events)
                            if life is not None:
                                self.life = life
                                self.last_health = None
                    keys = self.enabled | self.overlay_fields
                    if self.room_needs_vitals:
                        keys.update(HEALTH_FIELDS)
                    self.frame_cache.update(frame, self.fields, keys, now)
                    self.snapshot = self.frame_cache.values

        self.reader = TelemetryReader(self.response_type, publish, self.passphrase)

    def start_check(self):
        check = TelemetryCheck(self.fields)
        with self.lock:
            self.check = check
        self.check_button.state(["disabled"])
        self.notice.set(f"Telemetrietest läuft ({CHECK_SECONDS} Sekunden) …")
        self.sync_reader()

        def probe():
            results = probe_telemetry()
            with self.lock:
                check.probe = results

        Thread(target=probe, daemon=True).start()
        self.check_timer = self.after(CHECK_SECONDS * 1000, self.finish_check)

    def finish_check(self):
        self.check_timer = None
        target = self.reader.target
        with self.lock:
            check = self.check
            connection = self.connection
            self.check = None
        self.sync_reader()
        self.render()
        self.check_button.state(["!disabled"])
        messagebox.showinfo("Telemetrietest", check.report(connection, target), parent=self.window)

    def render(self):
        now = monotonic()
        with self.lock:
            readings = self.snapshot.copy()
            enabled = self.enabled.copy()
            status = self.connection
            query_enabled = self.query_enabled
        address = self.reader.target.address if self.reader is not None else ADDRESS
        self.status.set(f"{status} · {address} · {len(enabled)}/{len(self.fields)} Felder")
        for key in self.fields:
            if key not in enabled:
                output = "Aus"
            else:
                output = "Keine aktuellen Daten" if query_enabled else "Abfrage aus"
                if key in readings:
                    timestamp, value = readings[key]
                    if now - timestamp <= STALE_AFTER:
                        output = formatted(key, value)
            if self.tree.set(key, "value") != output:
                self.tree.set(key, "value", output)

    def overlay_values(self):
        now = monotonic()
        overlay_fields = self.overlays.active_game_fields()
        if self.group.send.get(): overlay_fields |= self.shared_fields
        for monitor in (self.group.monitor, self.group.technical_monitor):
            if monitor is not None and monitor.winfo_exists(): overlay_fields |= monitor.selected
        with self.lock:
            self.room_needs_vitals = self.group.session is not None
            self.overlay_fields = overlay_fields
            local_query = self.query_enabled
            fresh = {key: value for key, (seen, value) in self.snapshot.items()
                     if local_query and now - seen <= STALE_AFTER}
            health = gauge_percent(*(fresh.get(key) for key in HEALTH_FIELDS))
            if self.last_health == 0 and health is not None and health > 0 and self.life in ("downed", "dead"):
                self.life = None
            if health is not None:
                self.last_health = health
            life = self.life if local_query and now - self.last_frame_at <= STALE_AFTER else None
        return fresh, health, life, local_query

    def refresh(self):
        self.render()
        values, health, life, local_query = self.overlay_values()
        self.group.refresh(health, life, local_query, values, self.shared_fields)
        self.overlays.render(values, self.group.rows)
        self.start_button.state(["disabled" if self.query.get() else "!disabled"])
        self.stop_button.state(["!disabled" if self.query.get() else "disabled"])
        try:
            release = self.release_results.get_nowait()
            self.version_notice.set(release.message)
            self.release_url = release.url
            if release.url: self.release_button.pack(side="left", padx=8)
        except Empty: pass
        if self.check is not None:
            self.notice.set(f"Telemetrietest läuft ({CHECK_SECONDS} Sekunden) …")
        elif self.connection.startswith("Passphrase prüfen"):
            self.notice.set("Bitte Telemetrie einrichten öffnen und die aktuelle Passphrase aus dem Spielmenü übernehmen.")
        self.timer = self.after(150, self.refresh)

    def close(self):
        with self.lock:
            self.query_enabled = False
        self.after_cancel(self.timer)
        if self.check_timer is not None:
            self.after_cancel(self.check_timer)
        if self.reader is not None:
            self.reader.close()
        if self.group.session is not None:
            self.group.session.close(wait=True)
        self.overlays.close()
        self.passphrase = ""
        self.window.destroy()


if __name__ == "__main__":
    from telemetry import load_response_type

    root = tk.Tk()
    try:
        response_type = load_response_type()
    except (OSError, ValueError, TypeError, KeyError) as error:
        root.withdraw()
        messagebox.showerror("Telemetrieschema konnte nicht geladen werden", str(error), parent=root)
        root.destroy()
    else:
        GroupHelper(root, response_type)
        root.mainloop()

