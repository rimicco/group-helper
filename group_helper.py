"""Desktop window for individually selected Star Citizen telemetry fields."""

import sys
from threading import Lock, Thread
from time import monotonic
import tkinter as tk
from tkinter import messagebox, ttk

from game_session import TEST_CHANNELS
from group_room import GroupRoom
from overlays import OverlayManager, display_value
from room import gauge_percent
from telemetry import (
    ADDRESS, CHECK_SECONDS, MISSING, STALE_AFTER, VITAL_FIELDS, TelemetryCheck, TelemetryReader,
    catalog, enable_live_telemetry, field_value, port_error, probe_telemetry, telemetry_target,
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
LIVE_START_NOTICE = (
    "LIVE-Telemetrie ist für dein Windows-Konto eingerichtet. Falls Spiel oder RSI Launcher bereits laufen, "
    "beende beide vollständig, auch den Launcher im Infobereich. Starte anschließend den Launcher und das Spiel."
)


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
        self.live_setup_thread = None
        self.live_setup_notice = ""
        self.fields = {}
        self.enabled = set()

        window.title("Telemetrie Helfer · Star Citizen")
        window.geometry("870x650")
        window.minsize(630, 475)
        window.protocol("WM_DELETE_WINDOW", self.close)

        ttk.Label(self, text="Verbindung", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        self.query = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self, text="Eigene Spieldaten lokal lesen",
            variable=self.query, command=self.toggle_reader,
        ).pack(anchor="w", pady=(8, 0))
        self.status = tk.StringVar()
        ttk.Label(self, textvariable=self.status, wraplength=530).pack(anchor="w", pady=(8, 4))

        actions = ttk.Frame(self)
        actions.pack(anchor="w", pady=(0, 6))
        self.check_button = ttk.Button(actions, text="Telemetrie testen", command=self.start_check)
        self.check_button.pack(side="left")
        self.notice = tk.StringVar()
        ttk.Label(self, textvariable=self.notice, wraplength=530).pack(anchor="w", pady=(0, 6))

        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True)
        self.overlays = OverlayManager(tabs)
        self.group = GroupRoom(tabs, self.overlays)
        tabs.add(self.group, text="Gruppenraum")
        tabs.add(self.overlays, text="Overlays")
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
        self.timer = self.after(150, self.refresh)

    def build_tree(self):
        open_groups = {"actor", "actor.vitals", "actor.vitals.health", "actor.vitals.oxygen"}
        for path in catalog(self.response_type.DESCRIPTOR):
            parent = ""
            for field in path[:-1]:
                key = f"{parent}.{field.name}" if parent else field.name
                if not self.tree.exists(key):
                    title = GROUP_NAMES.get(key, field.name)
                    if field.is_repeated:
                        title += " []"
                    self.tree.insert(parent, "end", iid=key, text=title, open=key in open_groups)
                parent = key
            leaf = path[-1]
            key = f"{parent}.{leaf.name}" if parent else leaf.name
            self.fields[key] = path
            checked = key in VITAL_FIELDS
            if checked:
                self.enabled.add(key)
            self.tree.insert(parent, "end", iid=key, text=leaf.name, image=self.checkbox_images[checked],
                             values=("Abfrage aus" if checked else "Aus",))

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
            self.life = self.last_health = None
            self.last_frame_at = 0.0
        self.sync_reader()
        if self.query_enabled and sys.platform == "win32":
            self.setup_live_telemetry()
        self.render()

    def sync_reader(self):
        reading_required = self.query_enabled or self.check is not None
        if reading_required == (self.reader is not None):
            return
        with self.lock:
            self.generation += 1
            generation = self.generation
            self.snapshot.clear()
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
                    for key in keys:
                        if key not in self.fields:
                            continue
                        value = field_value(frame, self.fields[key])
                        if value is not MISSING:
                            self.snapshot[key] = (now, value)

        self.reader = TelemetryReader(self.response_type, publish)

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

    def setup_live_telemetry(self):
        if self.live_setup_thread is not None and self.live_setup_thread.is_alive():
            return
        with self.lock:
            self.live_setup_notice = "LIVE-Einstellung wird geprüft …"

        def setup():
            message = ""
            target = telemetry_target()
            port_missing = port_error(target.port) is not None
            with self.lock:
                needs_setup = port_missing and self.query_enabled and self.connection != "Stream verbunden"
            if needs_setup and target.game.channel not in TEST_CHANNELS:
                try:
                    enable_live_telemetry()
                except OSError:
                    message = ("Windows konnte die LIVE-Einstellung nicht speichern. "
                               "Schalte die lokale Abfrage aus und wieder ein, um es erneut zu versuchen.")
                else:
                    message = LIVE_START_NOTICE
            with self.lock:
                self.live_setup_notice = message if self.connection != "Stream verbunden" else ""

        self.live_setup_thread = Thread(target=setup, daemon=True)
        self.live_setup_thread.start()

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
                        output = display_value(value)
            if self.tree.set(key, "value") != output:
                self.tree.set(key, "value", output)

    def overlay_values(self):
        now = monotonic()
        overlay_fields = self.overlays.active_game_fields()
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
        self.group.refresh(health, life, local_query)
        self.overlays.render(values, self.group.rows)
        with self.lock:
            if self.connection == "Stream verbunden":
                self.live_setup_notice = ""
            notice = self.live_setup_notice if self.query_enabled else ""
            if self.query_enabled and self.reader is not None and self.connection != "Stream verbunden":
                channel = self.reader.target.game.channel
                if channel in TEST_CHANNELS:
                    notice = f"{channel} erkannt. Ob dieser Build Telemetrie liefert, siehst du im Telemetrietest."
            if self.check is not None:
                notice = f"Telemetrietest läuft ({CHECK_SECONDS} Sekunden) …"
        if self.notice.get() != notice:
            self.notice.set(notice)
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
