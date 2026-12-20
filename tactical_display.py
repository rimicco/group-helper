"""Independent room strategy board and local technical diagnosis window."""

from datetime import datetime
import tkinter as tk
from tkinter import ttk

from field_picker import FieldPicker
from group_room import MUTED, SURFACE
from preferences import Preferences
from strategy_board import CYAN, FreeTileBoard
from telemetry_fields import theme_for
from telemetry_control import TelemetryControlView

DEFAULT_FIELDS = {
    "room.health", "room.status", "actor.vitals.oxygen.current", "actor.vitals.oxygen.max",
    "actor.vitals.heart_rate", "actor.state.operator_mode", "actor.state.crew_role", "actor.state.seat_name",
    "actor.state.location.hierarchy.display_name", "vehicle.state.name", "vehicle.state.health",
    "vehicle.state.shields.level", "vehicle.state.shields.faces", "vehicle.state.flight.instruments.speed",
    "vehicle.state.flight.instruments.altitude", "vehicle.state.flight.instruments.radar_altitude",
    "vehicle.state.flight.instruments.hydrogen_fuel", "vehicle.state.flight.instruments.quantum_fuel",
    "vehicle.state.master_mode.mode", "vehicle.state.quantum_travel.destination.display_name",
    "vehicle.state.quantum_travel.eta_seconds", "actor.state.tracked_contract.details.title",
    "actor.state.tracked_contract.details.current_objective.text",
    "vehicle.state.annunciators.misl", "vehicle.state.annunciators.hit",
}


class TacticalDisplay(tk.Toplevel):
    def __init__(self, parent, technical=False):
        super().__init__(parent, bg=SURFACE)
        self.technical = technical
        self.title("Telemetrie Helfer · " + ("Technikmonitor" if technical else "Strategieübersicht"))
        self.geometry("1180x800")
        self.minsize(630, 400)
        self.rows = {}
        self.last_rows = []
        self.last_room_rows = []
        self.preferences = Preferences()
        from room import allowed_fields
        self.available = {key for key in allowed_fields() if (theme_for(key) == "technical") == technical and theme_for(key) != "haptics"}
        if not technical: self.available |= {"room.health", "room.status"}
        self.control_fields = self.available.copy() if technical else set(allowed_fields()) | {"room.health", "room.status"}
        defaults = self.available if technical else DEFAULT_FIELDS
        self.selected = set(self.preferences.get("technical_fields" if technical else "monitor_fields", sorted(defaults))) & self.available
        top = tk.Frame(self, bg="#09131f", padx=18, pady=12)
        top.pack(fill="x")
        tk.Label(top, text="SYSTEM // DIAGNOSTICS" if technical else "TACTICAL // ROOM LINK", bg="#09131f", fg=CYAN,
                 font=("Consolas", 23, "bold")).pack(anchor="w")
        self.caption = tk.StringVar(master=self)
        tk.Label(top, textvariable=self.caption, bg="#09131f", fg=MUTED, font=("Consolas", 10)).pack(anchor="w", pady=(5, 0))
        tk.Frame(self, bg=CYAN, height=2).pack(fill="x")
        self.view_tabs = ttk.Notebook(self)
        self.view_tabs.pack(fill="both", expand=True)
        self.cards_page = ttk.Frame(self.view_tabs)
        self.control_page = ttk.Frame(self.view_tabs)
        self.view_tabs.add(self.cards_page, text="Technikkacheln" if technical else "Strategiekacheln")
        self.view_tabs.add(self.control_page, text="Kontrollansicht · alle Felder")
        self.control_view = TelemetryControlView(self.control_page, self.control_fields)
        self.control_view.pack(fill="both", expand=True)
        self.view_tabs.bind("<<NotebookTabChanged>>", self.view_changed)
        toolbar = ttk.Frame(self.cards_page, padding=(10, 6))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Themen und Felder wählen", command=self.configure_fields).pack(side="left")
        ttk.Label(toolbar, text="Lokale Diagnose und Raumdaten" if technical else "Raumdaten · eigene lokale Diagnose im Kontrollreiter").pack(side="right", padx=6)
        self.board = FreeTileBoard(self.cards_page, self.preferences, technical)
        self.board.pack(fill="both", expand=True)
        self.canvas = self.board.canvas
        self.protocol("WM_DELETE_WINDOW", self.close)

    def close(self):
        self.board.close()
        self.destroy()

    def control_active(self):
        return self.view_tabs.select() == str(self.control_page)

    def requested_fields(self):
        return self.control_fields if self.control_active() else self.selected

    def view_changed(self, _event=None):
        if self.control_active(): self.control_view.render(self.last_rows, force=True)

    def render(self, caption, rows, *, room_rows=None):
        self.last_rows = list(rows)
        self.last_room_rows = list(room_rows or [])
        visible = self.last_rows if self.technical else self.last_room_rows
        text = f"{caption}  //  {datetime.now().strftime('%H:%M:%S')}  //  {len(visible):02d} TEILNEHMER"
        if self.caption.get() != text: self.caption.set(text)
        if self.control_active(): self.control_view.render(self.last_rows)
        self.board.render(visible, self.selected)
        self.rows = {key: (tile, tile.status_label, tile.health) for key, tile in self.board.tiles.items()}

    def configure_fields(self):
        window = tk.Toplevel(self)
        window.title("Technikfelder" if self.technical else "Strategie · Themen und Felder")
        window.geometry("620x610")
        def changed(keys):
            self.selected = keys
            try: self.preferences.set("technical_fields" if self.technical else "monitor_fields", sorted(keys))
            except OSError: pass
            self.render("Ansicht aktualisiert", self.last_rows, room_rows=self.last_room_rows)
        FieldPicker(window, self.available, self.selected, changed).pack(fill="both", expand=True, padx=12, pady=12)
