"""Read-only inspection of current values; missing peer values never imply consent."""

from time import monotonic
import tkinter as tk
from tkinter import messagebox, ttk

from room import LIFE_LABELS
from telemetry_fields import THEMES, field_label, formatted, present, theme_for


def control_records(players, fields, search="", only_present=False):
    order = {theme: index for index, theme in enumerate(THEMES)}
    keys = sorted(fields, key=lambda key: (order[theme_for(key)], field_label(key), key))
    tokens = search.casefold().split()
    records = []
    for player in players:
        values = dict(player.values)
        if player.health is not None:
            values["room.health"] = player.health
        if player.life is not None:
            values["room.status"] = LIFE_LABELS.get(player.life, player.life)
        for key in keys:
            theme = THEMES[theme_for(key)]
            label = field_label(key)
            if not all(token in f"{player.name} {theme} {label} {key}".casefold() for token in tokens):
                continue
            value = values.get(key)
            available = key in values and present(value)
            if only_present and not available:
                continue
            if available:
                text = f"{value:.1f} %" if key == "room.health" else formatted(key, value)
                status = "Vorhanden"
            elif key in values:
                text, status = "–", "Leer gemeldet"
            else:
                text = "–"
                status = "Kein aktueller Wert" if player.own else "Nicht empfangen"
            records.append((f"{player.id}:{key}", player.name, theme, label, text, status, key))
    return records


class TelemetryControlView(ttk.Frame):
    def __init__(self, parent, fields):
        super().__init__(parent, padding=10)
        self.fields = set(fields)
        self.last_rows = []
        self.last_rendered = 0
        self.items = {}
        self.order = ()
        self.search = tk.StringVar(master=self)
        self.only_present = tk.BooleanVar(master=self, value=False)
        self.summary = tk.StringVar(master=self)
        searchbar = ttk.Frame(self)
        searchbar.pack(fill="x", pady=(0, 6))
        ttk.Label(searchbar, text="Spieler, Thema oder Feld suchen").pack(side="left", padx=(0, 8))
        ttk.Entry(searchbar, textvariable=self.search).pack(side="left", fill="x", expand=True)
        ttk.Checkbutton(searchbar, text="Nur vorhandene Werte", variable=self.only_present, command=self.redraw).pack(side="left", padx=(12, 0))
        ttk.Label(self, textvariable=self.summary).pack(anchor="w", pady=(0, 5))
        table = ttk.Frame(self)
        table.pack(fill="both", expand=True)
        table.rowconfigure(0, weight=1)
        table.columnconfigure(0, weight=1)
        columns = ("player", "theme", "field", "value", "status")
        self.tree = ttk.Treeview(table, show="headings", columns=columns, selectmode="browse", height=16)
        for column, title, width in zip(columns, ("Spieler", "Thema", "Telemetriefeld", "Aktueller Wert", "Datenstatus"), (125, 195, 260, 310, 160)):
            self.tree.heading(column, text=title)
            self.tree.column(column, width=width, minwidth=80, stretch=column in ("field", "value"))
        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.tree.tag_configure("present", foreground="#167248")
        self.tree.tag_configure("missing", foreground="#596775")
        self.tree.bind("<Double-1>", self.inspect)
        ttk.Label(self, text="Eigene Daten: alle Felder des gestarteten Telemetriestreams. Fremde Daten: ausschließlich empfangene Freigaben. Nicht empfangen kann fehlend oder nicht freigegeben bedeuten. Doppelklick zeigt den vollständigen Wert.", wraplength=1050).pack(anchor="w", pady=(8, 0))
        self.search.trace_add("write", lambda *_: self.redraw())

    def redraw(self):
        self.render(self.last_rows, force=True)

    def render(self, rows, *, force=False):
        self.last_rows = list(rows)
        now = monotonic()
        if not force and now - self.last_rendered < 0.25:
            return
        self.last_rendered = now
        records = control_records(rows, self.fields, self.search.get(), self.only_present.get())
        active = {record[0] for record in records}
        removed = self.items.keys() - active
        if removed:
            self.tree.delete(*removed)
            for key in removed:
                self.items.pop(key)
        count = 0
        for record in records:
            key, player, theme, label, text, status, schema = record
            count += int(status == "Vorhanden")
            if self.items.get(key) == record:
                continue
            values = (player, theme, label, text.replace("\n", " · "), status)
            tags = ("present" if status == "Vorhanden" else "missing",)
            if key in self.items:
                self.tree.item(key, values=values, tags=tags)
            else:
                self.tree.insert("", "end", iid=key, values=values, tags=tags)
            self.items[key] = record
        order = tuple(record[0] for record in records)
        if order != self.order:
            for index, key in enumerate(order):
                self.tree.move(key, "", index)
            self.order = order
        self.summary.set(f"{count} vorhandene Werte · {len(records)} angezeigte Felder · {len(rows)} Spieler")

    def inspect(self, event):
        record = self.items.get(self.tree.identify_row(event.y))
        if record:
            _, player, theme, label, text, status, schema = record
            messagebox.showinfo(f"{player} · {label}", f"{theme}\n{schema}\n\n{text}\n\n{status}", parent=self)
