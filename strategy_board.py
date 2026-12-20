"""Movable telemetry tiles. Each vehicle report belongs to its room source only."""

import tkinter as tk
from tkinter import messagebox, ttk

from group_room import CARD, MUTED, SURFACE, TEXT, HEALTH_COLOR, VitalBar
from telemetry_fields import THEMES, field_label, formatted, present, theme_for

CYAN = "#49dce8"
MODES = ("Flotte & Spieler", "Schiffsmeldungen", "Spieler")
PRIORITY = ("actor.state.crew_role", "actor.state.seat_name", "actor.state.operator_mode",
            "actor.state.location.hierarchy.display_name", "vehicle.state.flight.instruments.speed",
            "vehicle.state.flight.instruments.radar_altitude", "vehicle.state.flight.instruments.altitude")


def wheel_on(widget, canvas):
    widget.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))
    widget.bind("<Button-4>", lambda _e: canvas.yview_scroll(-1, "units"))
    widget.bind("<Button-5>", lambda _e: canvas.yview_scroll(1, "units"))


def ship_name(row):
    value = row.values.get("vehicle.state.name")
    return formatted("vehicle.state.name", value) if present(value) else ""


def layout_keys(rows):
    """Names identify saved layout only, never a vessel or crew relationship."""
    counts = {}
    result = {}
    for row in sorted(rows, key=lambda row: (row.name.casefold(), row.id)):
        name = row.name.casefold()
        counts[name] = counts.get(name, 0) + 1
        result[row.id] = f"{name}#{counts[name]}"
    return result


def clean_geometry(value):
    if not isinstance(value, dict): return None
    keys = ("x", "y", "w", "h")
    if not all(type(value.get(key)) is int for key in keys): return None
    return {"x": max(0, min(20000, value["x"])), "y": max(0, min(20000, value["y"])),
            "w": max(300, min(900, value["w"])), "h": max(240, min(1000, value["h"])),
            "expanded": value.get("expanded") is True}


class LiveFields(tk.Frame):
    """Keep widgets and fixed line geometry while values change."""
    def __init__(self, parent):
        super().__init__(parent, bg=CARD)
        self.lines = {}
        self.groups = {}
        self.order = ()
        self.full_values = {}

    def render(self, pairs):
        active = {key for key, _ in pairs}
        for key in self.full_values.keys() - active:
            self.lines[key][0].pack_forget()
            self.lines[key][1].configure(text="")
        self.full_values = dict(pairs)
        for key, value in pairs:
            theme = theme_for(key)
            if theme not in self.groups:
                group = tk.Frame(self, bg=CARD)
                heading = tk.Label(group, text=THEMES[theme].upper(), bg=CARD, fg=CYAN,
                                   anchor="w", font=("Consolas", 9, "bold"))
                heading.pack(fill="x", pady=(6, 2))
                wheel_on(heading, self.master)
                self.groups[theme] = group
            if key not in self.lines:
                line = tk.Frame(self.groups[theme], bg=CARD, height=28)
                line.pack_propagate(False)
                label = tk.Label(line, text=field_label(key), bg=CARD, fg=MUTED, anchor="w",
                                 justify="left", width=20, wraplength=145, font=("Segoe UI", 9))
                label.pack(side="left", fill="y")
                body = tk.Label(line, bg=CARD, fg=TEXT, anchor="e", justify="right",
                                width=16, wraplength=180, font=("Consolas", 10))
                body.pack(side="right", fill="both", expand=True)
                for widget in (line, label, body): wheel_on(widget, self.master)
                body.bind("<Double-1>", lambda _e, k=key: messagebox.showinfo(field_label(k), self.full_values.get(k, "Keine aktuellen Daten"), parent=self))
                self.lines[key] = (line, body)
            body = self.lines[key][1]
            display = value.replace("\n", " · ")
            if len(display) > 160: display = display[:157] + "…"
            if body.cget("text") != display:
                body.configure(text=display)
            color = "#ffbd67" if ".annunciators." in key and value == "Ja" else TEXT
            if body.cget("fg") != color: body.configure(fg=color)
        order = tuple(key for key, _ in pairs)
        if order != self.order:
            themes = []
            for key in order:
                theme = theme_for(key)
                if theme not in themes: themes.append(theme)
            for group in self.groups.values(): group.pack_forget()
            for theme in themes: self.groups[theme].pack(fill="x")
            for key in order: self.lines[key][0].pack_forget()
            for key in order: self.lines[key][0].pack(fill="x")
            self.order = order


class TelemetryTile(tk.Frame):
    def __init__(self, board, row, geometry):
        super().__init__(board.canvas, bg=CARD, highlightbackground="#286073", highlightthickness=1)
        self.board = board
        self.row_id = row.id
        self.geometry = geometry
        self.last_row = row
        self.last_selected = set()
        self.header = tk.Frame(self, bg="#203447", padx=10, pady=8)
        self.header.pack(fill="x")
        self.title_label = tk.Label(self.header, bg="#203447", fg=CYAN, anchor="w", font=("Consolas", 13, "bold"))
        self.title_label.pack(fill="x")
        self.source_label = tk.Label(self.header, bg="#203447", fg=TEXT, anchor="w", font=("Segoe UI", 10))
        self.source_label.pack(fill="x", pady=(3, 0))
        self.crew_label = tk.Label(self.header, bg="#203447", fg=MUTED, anchor="w", justify="left", height=2, font=("Segoe UI", 9))
        for widget in (self.header, self.title_label, self.source_label, self.crew_label):
            widget.bind("<ButtonPress-1>", lambda e: board.begin_drag(self, e))
            widget.bind("<B1-Motion>", board.drag)
            widget.bind("<ButtonRelease-1>", board.end_drag)
        self.status_label = tk.Label(self, bg=CARD, fg=MUTED, anchor="w", font=("Segoe UI", 9), padx=10, height=2, justify="left")
        self.status_label.pack(fill="x")
        self.health = VitalBar(self, "GESUNDHEIT", HEALTH_COLOR, True)
        self.shields = VitalBar(self, "SCHILDE", "#256795", True)
        bottom = tk.Frame(self, bg=CARD, padx=8, pady=4)
        bottom.pack(side="bottom", fill="x")
        self.detail_button = tk.Button(bottom, command=self.toggle_details, bg="#263e54", fg=TEXT,
                                      relief="flat", font=("Segoe UI", 9), padx=8)
        self.detail_button.pack(side="left")
        self.grip = tk.Label(bottom, text="Größe ziehen", bg=CARD, fg=MUTED, cursor="sizing", font=("Segoe UI", 9))
        self.grip.bind("<ButtonPress-1>", lambda e: board.begin_drag(self, e, resize=True))
        self.grip.bind("<B1-Motion>", board.drag)
        self.grip.bind("<ButtonRelease-1>", board.end_drag)
        panel = tk.Frame(self, bg=CARD)
        panel.pack(fill="both", expand=True, padx=9, pady=4)
        self.canvas = tk.Canvas(panel, bg=CARD, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(panel, orient="vertical", command=self.canvas.yview)
        scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scroll.set)
        wheel_on(self.canvas, self.canvas)
        self.fields = LiveFields(self.canvas)
        inner = self.canvas.create_window(0, 0, window=self.fields, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(inner, width=e.width))
        self.fields.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        for widget in (self.header, self.title_label, self.source_label, self.crew_label, self.status_label, self.health, self.shields):
            wheel_on(widget, board.canvas)
        self.set_editing(board.editing.get())

    def set_editing(self, enabled):
        for widget in (self.header, self.title_label, self.source_label, self.crew_label): widget.configure(cursor="fleur" if enabled else "")
        if enabled: self.grip.pack(side="right")
        else: self.grip.pack_forget()

    def toggle_details(self):
        self.geometry["expanded"] = not self.geometry["expanded"]
        self.geometry["h"] = max(self.geometry["h"], 600) if self.geometry["expanded"] else min(self.geometry["h"], 440)
        self.board.position(self)
        self.render(self.last_row, self.last_selected)
        self.board.queue_save()

    def render(self, row, selected):
        self.last_row, self.last_selected = row, set(selected)
        vessel = ship_name(row) if "vehicle.state.name" in selected and not self.board.technical and self.board.mode.get() != "Spieler" else ""
        title = vessel or row.name
        source = f"Fahrzeugmeldung von {row.name}" if vessel else ("Lokale Diagnose" if self.board.technical and row.own else "Raumteilnehmer")
        for widget, value in ((self.title_label, title), (self.source_label, source)):
            if widget.cget("text") != value: widget.configure(text=value)
        width = self.geometry["w"] - 26
        if int(self.title_label.cget("wraplength")) != width: self.title_label.configure(wraplength=width)
        if int(self.source_label.cget("wraplength")) != width: self.source_label.configure(wraplength=width)
        crew = " · ".join(formatted(key, row.values[key]) for key in ("actor.state.crew_role", "actor.state.seat_name") if key in selected and present(row.values.get(key)))
        if self.crew_label.cget("text") != crew: self.crew_label.configure(text=crew, wraplength=width)
        if crew and not self.crew_label.winfo_manager(): self.crew_label.pack(fill="x", pady=(2, 0))
        elif not crew and self.crew_label.winfo_manager(): self.crew_label.pack_forget()
        status = row.data_status or row.status
        if "room.status" in selected and row.life is not None: status += " · " + row.status
        if self.status_label.cget("text") != status: self.status_label.configure(text=status, wraplength=width)
        hp = row.health if "room.health" in selected and not self.board.technical else None
        shield = row.values.get("vehicle.state.shields.level") if "vehicle.state.shields.level" in selected else None
        shield = 100 * shield if type(shield) in (float, int) else None
        for bar, value in ((self.health, hp), (self.shields, shield)):
            if value is not None:
                if not bar.winfo_manager(): bar.pack(fill="x", after=self.status_label, padx=10, pady=2)
            elif bar.winfo_manager(): bar.pack_forget()
            bar.update_value(value)
        header_fields = {"room.health", "room.status", "vehicle.state.shields.level", "actor.state.crew_role", "actor.state.seat_name"}
        if vessel: header_fields.add("vehicle.state.name")
        keys = [key for key in selected if key not in header_fields and present(row.values.get(key))]
        priority = {key: i for i, key in enumerate(PRIORITY)}
        keys.sort(key=lambda key: (not (".annunciators." in key and row.values[key] is True),
                                   priority.get(key, 99), list(THEMES).index(theme_for(key)), field_label(key)))
        expanded = self.geometry["expanded"]
        shown = keys if expanded else keys[:9]
        self.fields.render([(key, formatted(key, row.values[key])) for key in shown])
        label = "Kompakt" if expanded else f"Details · {len(keys)} Felder"
        if self.detail_button.cget("text") != label: self.detail_button.configure(text=label)


class FreeTileBoard(ttk.Frame):
    def __init__(self, parent, preferences, technical=False):
        super().__init__(parent)
        self.preferences, self.technical = preferences, technical
        self.key = "technical_tile_layout" if technical else "strategy_tile_layout"
        saved = preferences.get(self.key, {})
        self.saved = {key: item for key, value in saved.items() if isinstance(key, str) and (item := clean_geometry(value))} if isinstance(saved, dict) else {}
        self.tiles, self.items, self.keys = {}, {}, {}
        self.rows, self.selected = [], set()
        self.pending = None
        self.last_bounds = None
        self.drag_origin = None
        self.editing = tk.BooleanVar(master=self, value=False)
        self.snap = tk.BooleanVar(master=self, value=preferences.get(self.key + "_snap", True) is True)
        self.mode = tk.StringVar(master=self, value="Flotte & Spieler")
        toolbar = ttk.Frame(self, padding=(10, 7))
        toolbar.pack(fill="x")
        ttk.Checkbutton(toolbar, text="Anordnung bearbeiten", variable=self.editing, command=self.edit_changed).pack(side="left")
        ttk.Checkbutton(toolbar, text="Raster", variable=self.snap, command=self.queue_save).pack(side="left", padx=10)
        ttk.Button(toolbar, text="Anordnung zurücksetzen", command=self.reset).pack(side="left")
        if not technical:
            mode = ttk.Combobox(toolbar, textvariable=self.mode, values=MODES, state="readonly", width=20)
            mode.pack(side="right")
            mode.bind("<<ComboboxSelected>>", lambda _e: self.render(self.rows, self.selected))
        self.notice = tk.StringVar(master=self)
        ttk.Label(self, textvariable=self.notice, padding=(10, 4), wraplength=1050).pack(anchor="w")
        panel = ttk.Frame(self)
        panel.pack(fill="both", expand=True)
        panel.rowconfigure(0, weight=1)
        panel.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(panel, bg=SURFACE, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(panel, orient="vertical", command=self.canvas.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(panel, orient="horizontal", command=self.canvas.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        self.canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        wheel_on(self.canvas, self.canvas)
        self.canvas.bind("<Configure>", lambda _e: self.fit())
        self.bind("<Destroy>", lambda e: self.close() if e.widget is self else None)

    def edit_changed(self):
        for tile in self.tiles.values(): tile.set_editing(self.editing.get())
        self.update_notice()

    def update_notice(self):
        if self.editing.get(): text = "Kopfzeile ziehen zum Verschieben · unten rechts die Größe ziehen · Details je Kachel aufklappen."
        elif not self.rows: text = "Noch keine Raumteilnehmer. Eine Raumverbindung ist für die Strategieansicht erforderlich." if not self.technical else "Keine aktuellen Diagnosedaten."
        else: text = "Nur empfangene Raumdaten. Fahrzeugmeldungen bleiben je Spieler getrennt; der Schiffstyp belegt keine gemeinsame Besatzung." if not self.technical else "Lokale und freigegebene technische Daten · Doppelklick auf einen Wert für Details."
        if self.notice.get() != text: self.notice.set(text)

    def vacant(self):
        width = self.canvas.winfo_width()
        columns = max(1, (width if width > 100 else 1120) // 366)
        occupied = [tile.geometry for tile in self.tiles.values()]
        for index in range(512):
            x, y = 12 + index % columns * 366, 12 + index // columns * 452
            if all(x + 350 <= g["x"] or x >= g["x"] + g["w"] or y + 440 <= g["y"] or y >= g["y"] + g["h"] for g in occupied):
                return {"x": x, "y": y, "w": 350, "h": 440, "expanded": False}
        return {"x": 12, "y": 12 + len(occupied) * 452, "w": 350, "h": 440, "expanded": False}

    def render(self, rows, selected):
        self.rows, self.selected = list(rows), set(selected)
        previous_keys = self.keys
        self.keys = layout_keys(self.rows)
        active = {row.id for row in self.rows}
        for key in self.tiles.keys() - active:
            tile = self.tiles.pop(key)
            self.saved[previous_keys[key]] = tile.geometry.copy()
            self.canvas.delete(self.items.pop(key))
            tile.destroy()
        for row in self.rows:
            if row.id not in self.tiles:
                geometry = dict(self.saved.get(self.keys[row.id]) or self.vacant())
                tile = TelemetryTile(self, row, geometry)
                self.tiles[row.id] = tile
                self.items[row.id] = self.canvas.create_window(geometry["x"], geometry["y"], anchor="nw", window=tile, width=geometry["w"], height=geometry["h"])
            tile = self.tiles[row.id]
            tile.render(row, selected)
            show = self.technical or self.mode.get() != "Schiffsmeldungen" or bool(ship_name(row))
            state = "normal" if show else "hidden"
            if self.canvas.itemcget(self.items[row.id], "state") != state:
                self.canvas.itemconfigure(self.items[row.id], state=state)
        self.fit()
        self.update_notice()

    def position(self, tile):
        g = tile.geometry
        self.canvas.coords(self.items[tile.row_id], g["x"], g["y"])
        self.canvas.itemconfigure(self.items[tile.row_id], width=g["w"], height=g["h"])
        tile.title_label.configure(wraplength=g["w"] - 26)
        tile.source_label.configure(wraplength=g["w"] - 26)
        self.fit()

    def fit(self):
        bounds = self.canvas.bbox("all") or (0, 0, 0, 0)
        region = (0, 0, max(self.canvas.winfo_width(), bounds[2] + 12), max(self.canvas.winfo_height(), bounds[3] + 12))
        if self.last_bounds != region:
            self.canvas.configure(scrollregion=region)
            self.last_bounds = region

    def begin_drag(self, tile, event, resize=False):
        if self.editing.get():
            self.drag_origin = (tile, event.x_root, event.y_root, tile.geometry.copy(), resize)
            self.canvas.tag_raise(self.items[tile.row_id])

    def drag(self, event):
        if not self.drag_origin: return
        tile, x, y, start, resize = self.drag_origin
        dx, dy = event.x_root - x, event.y_root - y
        step = 12 if self.snap.get() else 1
        if resize:
            tile.geometry["w"] = max(300, min(900, round((start["w"] + dx) / step) * step))
            tile.geometry["h"] = max(240, min(1000, round((start["h"] + dy) / step) * step))
        else:
            tile.geometry["x"] = max(0, min(20000, round((start["x"] + dx) / step) * step))
            tile.geometry["y"] = max(0, min(20000, round((start["y"] + dy) / step) * step))
        self.position(tile)

    def end_drag(self, _event=None):
        if self.drag_origin:
            self.drag_origin = None
            self.queue_save()

    def reset(self):
        columns = max(1, self.canvas.winfo_width() // 366)
        for index, tile in enumerate(self.tiles.values()):
            tile.geometry.update(x=12 + index % columns * 366, y=12 + index // columns * 452, w=350, h=440)
            self.position(tile)
        self.queue_save()

    def queue_save(self):
        if self.pending is not None: self.after_cancel(self.pending)
        self.pending = self.after(250, self.save)

    def save(self):
        self.pending = None
        for key, tile in self.tiles.items(): self.saved[self.keys[key]] = tile.geometry.copy()
        self.saved = dict(list(self.saved.items())[-256:])
        try:
            self.preferences.set(self.key, self.saved)
            self.preferences.set(self.key + "_snap", self.snap.get())
        except OSError:
            self.notice.set("Anordnung konnte nicht gespeichert werden.")

    def close(self):
        if self.pending is not None:
            self.after_cancel(self.pending)
            self.save()
