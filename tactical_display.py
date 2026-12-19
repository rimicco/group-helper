"""Responsive tactical and technical displays, using real room data only."""

from datetime import datetime
import tkinter as tk
from tkinter import ttk

from field_picker import FieldPicker
from group_room import CARD, MUTED, SURFACE, TEXT, HEALTH_COLOR, VitalBar
from preferences import Preferences
from telemetry_fields import THEMES, field_label, formatted, present, theme_for
from telemetry_control import TelemetryControlView

CYAN = "#49dce8"
DEFAULT_FIELDS = {
    "room.health", "room.status", "actor.vitals.oxygen.current", "actor.vitals.oxygen.max",
    "actor.vitals.heart_rate", "actor.state.operator_mode", "actor.state.location.hierarchy.display_name",
    "vehicle.state.name", "vehicle.state.health", "vehicle.state.shields.level",
    "vehicle.state.flight.instruments.speed", "vehicle.state.flight.instruments.hydrogen_fuel",
    "vehicle.state.flight.instruments.quantum_fuel", "vehicle.state.master_mode.mode",
    "vehicle.state.quantum_travel.destination.display_name", "vehicle.state.quantum_travel.eta_seconds",
    "actor.state.tracked_contract.details.title", "actor.state.tracked_contract.details.current_objective.text",
    "vehicle.state.annunciators.misl", "vehicle.state.annunciators.hit",
}


class TacticalDisplay(tk.Toplevel):
    def __init__(self, parent, technical=False):
        super().__init__(parent, bg=SURFACE)
        self.technical = technical
        self.title("Telemetrie Helfer · " + ("Technikmonitor" if technical else "Gefechtslagebild"))
        self.geometry("1180x760")
        self.minsize(460, 320)
        self.rows = {}
        self.details = {}
        self.last_rows = []
        self.signature = None
        self.preferences = Preferences()
        from room import allowed_fields
        self.available = {key for key in allowed_fields() if (theme_for(key) == "technical") == technical and theme_for(key) != "haptics"}
        if not technical: self.available |= {"room.health", "room.status"}
        self.control_fields = self.available.copy() if technical else set(allowed_fields()) | {"room.health", "room.status"}
        defaults = self.available if technical else DEFAULT_FIELDS
        self.selected = set(self.preferences.get("technical_fields" if technical else "monitor_fields", sorted(defaults))) & self.available
        top = tk.Frame(self, bg="#09131f", padx=18, pady=14)
        top.pack(fill="x")
        tk.Label(top, text="SYSTEM // DIAGNOSTICS" if technical else "TACTICAL // SQUAD LINK", bg="#09131f", fg=CYAN,
                 font=("Consolas", 23, "bold")).pack(anchor="w")
        self.caption = tk.StringVar(master=self)
        tk.Label(top, textvariable=self.caption, bg="#09131f", fg=MUTED, font=("Consolas", 10)).pack(anchor="w", pady=(5, 0))
        tk.Frame(self, bg=CYAN, height=2).pack(fill="x")
        self.view_tabs = ttk.Notebook(self)
        self.view_tabs.pack(fill="both", expand=True)
        self.cards_page = tk.Frame(self.view_tabs, bg=SURFACE)
        self.control_page = tk.Frame(self.view_tabs, bg=SURFACE)
        self.view_tabs.add(self.cards_page, text="Technikübersicht" if technical else "Lagebild")
        self.view_tabs.add(self.control_page, text="Kontrollansicht · alle Felder")
        self.control_view = TelemetryControlView(self.control_page, self.control_fields)
        self.control_view.pack(fill="both", expand=True)
        self.view_tabs.bind("<<NotebookTabChanged>>", self.view_changed)
        toolbar = tk.Frame(self.cards_page, bg=SURFACE, padx=14, pady=10)
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Themen und Felder wählen", command=self.configure_fields).pack(side="left")
        tk.Label(toolbar, text="GETEILTE LIVE-DATEN  /  LEERE FELDER AUSGEBLENDET", bg=SURFACE,
                 fg=MUTED, font=("Consolas", 9)).pack(side="right")
        panel = tk.Frame(self.cards_page, bg=SURFACE)
        panel.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.canvas = tk.Canvas(panel, bg=SURFACE, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(panel, orient="vertical", command=self.canvas.yview)
        scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.body = tk.Frame(self.canvas, bg=SURFACE)
        self.inner = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.columns = 1
        self.canvas.bind("<Configure>", self.resize)
        self.body.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.bind("<MouseWheel>", lambda e: self.scroll_cards(-1 if e.delta > 0 else 1))
        self.bind("<Button-4>", lambda e: self.scroll_cards(-1))
        self.bind("<Button-5>", lambda e: self.scroll_cards(1))

    def scroll_cards(self, units):
        if not self.control_active():
            self.canvas.yview_scroll(units, "units")

    def control_active(self):
        return self.view_tabs.select() == str(self.control_page)

    def requested_fields(self):
        return self.control_fields if self.control_active() else self.selected

    def view_changed(self, _event=None):
        if self.control_active():
            self.control_view.render(self.last_rows, force=True)

    def resize(self, event):
        self.canvas.itemconfigure(self.inner, width=event.width)
        columns = max(1, min(3, event.width // 390))
        if columns != self.columns:
            self.columns = columns
            self.arrange()

    def arrange(self):
        for column in range(3): self.body.columnconfigure(column, weight=1 if column < self.columns else 0, uniform="players" if column < self.columns else "")
        for index, row in enumerate(self.last_rows):
            if row.id in self.rows: self.rows[row.id][0].grid(row=index // self.columns, column=index % self.columns, sticky="new", padx=5, pady=5)

    def make_row(self, row):
        card = tk.Frame(self.body, bg=CARD, highlightbackground="#286073", highlightthickness=1, padx=13, pady=12)
        tk.Label(card, text=row.name.upper(), bg=CARD, fg=TEXT, font=("Consolas", 16, "bold"), anchor="w").pack(fill="x")
        status = tk.Label(card, bg=CARD, fg=CYAN, font=("Segoe UI", 10), anchor="w")
        status.pack(fill="x", pady=(3, 8))
        health = VitalBar(card, "GESUNDHEIT", HEALTH_COLOR, False)
        detail = tk.Frame(card, bg=CARD)
        detail.pack(fill="x", pady=(6, 0))
        self.details[row.id] = (detail, None)
        return card, status, health

    def render(self, caption, rows):
        self.caption.set(f"{caption}  //  {datetime.now().strftime('%H:%M:%S')}  //  {len(rows):02d} TEILNEHMER")
        self.last_rows = list(rows)
        if self.control_active():
            self.control_view.render(rows)
        active = {row.id for row in rows}
        for key in self.rows.keys() - active:
            self.rows.pop(key)[0].destroy()
            self.details.pop(key, None)
        for row in rows:
            if row.id not in self.rows: self.rows[row.id] = self.make_row(row)
            card, status, health = self.rows[row.id]
            status.configure(text=row.status if not self.technical and "room.status" in self.selected
                             else ("LOKAL" if row.own else "RAUMTEILNEHMER"))
            if not self.technical and "room.health" in self.selected and row.health is not None:
                health.pack(fill="x", before=self.details[row.id][0], pady=(2, 4))
                health.update_value(row.health)
            else:
                health.pack_forget()
                health.update_value(None)
            values = {key: value for key, value in row.values.items() if key in self.selected and key not in ("room.health", "room.status") and present(value)}
            detail, previous = self.details[row.id]
            signature = tuple((key, formatted(key, values[key])) for key in sorted(values))
            if signature == previous: continue
            for child in detail.winfo_children(): child.destroy()
            for theme, title in THEMES.items():
                pairs = [(key, value) for key, value in signature if theme_for(key) == theme]
                if not pairs: continue
                tk.Label(detail, text=title.upper(), bg=CARD, fg=CYAN, font=("Consolas", 10, "bold"), anchor="w").pack(fill="x", pady=(9, 3))
                for key, value in pairs:
                    line = tk.Frame(detail, bg=CARD)
                    line.pack(fill="x", pady=2)
                    tk.Label(line, text=field_label(key), bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", wraplength=170).pack(side="left")
                    tk.Label(line, text=value, bg=CARD, fg=TEXT, font=("Consolas", 11), anchor="e", justify="right", wraplength=220).pack(side="right", fill="x", expand=True)
            if not signature and (self.technical or row.health is None):
                tk.Label(detail, text="Keine freigegebenen aktuellen Messwerte", bg=CARD, fg=MUTED,
                         font=("Segoe UI", 9), wraplength=330).pack(anchor="w")
            self.details[row.id] = (detail, signature)
        self.arrange()

    def configure_fields(self):
        window = tk.Toplevel(self)
        window.title("Technikfelder" if self.technical else "Lagebild · Themen und Felder")
        window.geometry("620x610")
        def changed(keys):
            self.selected = keys
            try: self.preferences.set("technical_fields" if self.technical else "monitor_fields", sorted(keys))
            except OSError: pass
            self.render("Ansicht aktualisiert", self.last_rows)
        FieldPicker(window, self.available, self.selected, changed).pack(fill="both", expand=True, padx=12, pady=12)
