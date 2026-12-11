"""Desktop window for individually selected Star Citizen telemetry fields."""

import json
from threading import Lock
from time import monotonic
import tkinter as tk
from tkinter import messagebox, ttk

from telemetry import ADDRESS, MISSING, STALE_AFTER, TelemetryReader, catalog, field_value

GROUP_NAMES = {
    "header": "Frame-Kopf", "actor": "Charakter", "vehicle": "Fahrzeug",
    "weapons": "Waffen", "events": "Ereignisse", "force_feedback": "Force Feedback",
    "turret": "Geschützturm", "game": "Spiel",
}
DEFAULT_FIELDS = {"actor.vitals.health.current", "actor.vitals.health.max",
                  "actor.vitals.oxygen.current", "actor.vitals.oxygen.max"}


def display(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.6g}"
    if isinstance(value, str) and value:
        return value
    return json.dumps(value, ensure_ascii=False, default=str)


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
        self.fields = {}
        self.enabled = set()

        window.title("group-helper · Star Citizen")
        window.geometry("870x620")
        window.minsize(610, 430)
        window.protocol("WM_DELETE_WINDOW", self.close)

        ttk.Label(self, text="Verbindung", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        self.query = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self, text="Telemetrieabfrage von Star Citizen aktivieren",
            variable=self.query, command=self.toggle_reader,
        ).pack(anchor="w", pady=(8, 0))
        ttk.Checkbutton(self, text="Eigene Telemetrie senden", state="disabled").pack(anchor="w")
        ttk.Checkbutton(self, text="Telemetrie der Gruppe empfangen", state="disabled").pack(anchor="w")
        self.status = tk.StringVar()
        ttk.Label(self, textvariable=self.status).pack(anchor="w", pady=(8, 12))

        ttk.Label(self, text="Telemetriefelder", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(self, text="Gruppe aufklappen. Haken anklicken oder Feld auswählen und Leertaste drücken.").pack(
            anchor="w", pady=(2, 6)
        )
        panel = ttk.Frame(self)
        panel.pack(fill="both", expand=True)
        panel.rowconfigure(0, weight=1)
        panel.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(panel, columns=("active", "value"), selectmode="browse")
        self.tree.heading("#0", text="Feld")
        self.tree.heading("active", text="Lesen")
        self.tree.heading("value", text="Letzter aktueller Wert")
        self.tree.column("#0", width=340, minwidth=200)
        self.tree.column("active", width=62, stretch=False, anchor="center")
        self.tree.column("value", width=360, minwidth=170)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(panel, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<ButtonRelease-1>", self.toggle_click)
        self.tree.bind("<space>", self.toggle_key)
        self.tree.bind("<Double-1>", self.inspect)
        self.build_tree()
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
            if key in DEFAULT_FIELDS:
                self.enabled.add(key)
            self.tree.insert(parent, "end", iid=key, text=leaf.name,
                             values=("☑", "Warte auf Daten") if key in self.enabled else ("☐", "Aus"))

    def toggle_click(self, event):
        if self.tree.identify_column(event.x) == "#1":
            self.toggle_field(self.tree.identify_row(event.y))

    def toggle_key(self, _event):
        self.toggle_field(self.tree.focus())
        return "break"

    def inspect(self, event):
        if self.tree.identify_column(event.x) != "#2":
            return
        field = self.tree.identify_row(event.y)
        if field in self.fields:
            messagebox.showinfo(field, self.tree.set(field, "value"), parent=self.window)

    def toggle_field(self, field):
        if field not in self.fields:
            return
        with self.lock:
            if field in self.enabled:
                self.enabled.remove(field)
                self.snapshot.pop(field, None)
            else:
                self.enabled.add(field)
        self.render()

    def toggle_reader(self):
        with self.lock:
            self.generation += 1
            generation = self.generation
            self.snapshot.clear()
            self.connection = "Verbinde mit Star Citizen …" if self.query.get() else "Telemetrieabfrage deaktiviert"
        if self.reader is not None:
            self.reader.close()
            self.reader = None
        if self.query.get():
            def publish(status, frame):
                with self.lock:
                    if generation != self.generation:
                        return
                    self.connection = status
                    if frame is None:
                        self.snapshot.clear()
                        return
                    now = monotonic()
                    for key in self.enabled:
                        value = field_value(frame, self.fields[key])
                        if value is not MISSING:
                            self.snapshot[key] = (now, value)

            self.reader = TelemetryReader(self.response_type, publish)
        self.render()

    def render(self):
        now = monotonic()
        with self.lock:
            readings = self.snapshot.copy()
            enabled = self.enabled.copy()
            status = self.connection
        self.status.set(f"{status} · {ADDRESS} · {len(enabled)}/{len(self.fields)} Felder")
        for key in self.fields:
            if key not in enabled:
                values = ("☐", "Aus")
            else:
                output = "Abfrage aus" if self.reader is None else "Keine aktuellen Daten"
                if key in readings:
                    timestamp, value = readings[key]
                    if now - timestamp <= STALE_AFTER:
                        output = display(value)
                values = ("☑", output)
            if tuple(self.tree.item(key, "values")) != values:
                self.tree.item(key, values=values)

    def refresh(self):
        self.render()
        self.timer = self.after(150, self.refresh)

    def close(self):
        self.after_cancel(self.timer)
        if self.reader is not None:
            self.reader.close()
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
