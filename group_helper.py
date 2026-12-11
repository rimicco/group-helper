"""Desktop window for the group helper and local Star Citizen telemetry."""

import tkinter as tk
from threading import Lock
from time import monotonic
from tkinter import ttk

from telemetry import ADDRESS, TelemetryReader


class GroupHelper(ttk.Frame):
    def __init__(self, window):
        super().__init__(window, padding=24)
        self.pack(fill="both", expand=True)
        self.window = window
        self.reader = None
        self.generation = 0
        self.lock = Lock()
        self.snapshot = None

        window.title("group-helper · Star Citizen")
        window.minsize(500, 390)
        window.protocol("WM_DELETE_WINDOW", self.close)

        ttk.Label(self, text="Verbindung", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(self, text=f"Lokale Schnittstelle · {ADDRESS}").pack(anchor="w", pady=(2, 18))
        self.query = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self, text="Telemetrieabfrage von Star Citizen aktivieren",
            variable=self.query, command=self.toggle_reader,
        ).pack(anchor="w")

        ttk.Checkbutton(self, text="Eigene Telemetrie senden", state="disabled").pack(anchor="w")
        ttk.Checkbutton(self, text="Telemetrie der Gruppe empfangen", state="disabled").pack(anchor="w")
        ttk.Label(self, text="Senden und Empfangen benötigen den Gruppendienst.").pack(anchor="w", pady=(4, 14))

        panel = ttk.LabelFrame(self, text="Eigene Telemetrie", padding=14)
        panel.pack(fill="x")
        panel.columnconfigure(1, weight=1)
        self.readings = []
        for row, name in enumerate(("Gesundheit", "Sauerstoff")):
            value = tk.StringVar(value="–")
            bar = ttk.Progressbar(panel, maximum=100)
            ttk.Label(panel, text=name).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=4)
            bar.grid(row=row, column=1, sticky="ew")
            ttk.Label(panel, textvariable=value, width=13, anchor="e").grid(row=row, column=2)
            self.readings.append((value, bar))

        self.status = tk.StringVar(value="Telemetrieabfrage deaktiviert")
        ttk.Label(self, textvariable=self.status, wraplength=450).pack(anchor="w", pady=(12, 0))
        self.timer = self.after(150, self.refresh)

    def toggle_reader(self):
        with self.lock:
            self.generation += 1
            generation = self.generation
            self.snapshot = None
        if self.reader is not None:
            self.reader.close()
            self.reader = None
        if self.query.get():
            def publish(status, readings):
                with self.lock:
                    if generation == self.generation:
                        self.snapshot = (monotonic(), status, readings)

            self.reader = TelemetryReader(publish)
            self.show("Verbinde mit Star Citizen …", None)
        else:
            self.show("Telemetrieabfrage deaktiviert", None)

    def show(self, status, readings):
        self.status.set(status)
        for (label, bar), number in zip(self.readings, readings or (None, None)):
            label.set("–" if number is None else f"{number:.0f} %")
            bar["value"] = 0 if number is None else number

    def refresh(self):
        with self.lock:
            snapshot = self.snapshot
        if self.reader is not None and snapshot is not None:
            received, status, readings = snapshot
            if monotonic() - received > 3 and readings is not None:
                self.show("Warte auf aktuelle Spieldaten …", None)
            else:
                self.show(status, readings)
        self.timer = self.after(150, self.refresh)

    def close(self):
        self.after_cancel(self.timer)
        if self.reader is not None:
            self.reader.close()
        self.window.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    GroupHelper(root)
    root.mainloop()
