"""Group room controls and two independent desktop telemetry views."""

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk

from overlay_settings import ROOM_OVERLAY
from room import LIFE_LABELS, RoomError, RoomSession

SURFACE = "#101a29"
CARD = "#192738"
TRACK = "#26384d"
TEXT = "#f0f5fc"
MUTED = "#a7b9ce"
HEALTH_COLOR = "#246857"


def percent_text(value):
    return "–" if value is None else f"{value:.0f} %"


@dataclass(frozen=True)
class DisplayRow:
    id: str
    name: str
    status: str
    health: float | None


class VitalBar(tk.Canvas):
    def __init__(self, parent, name, color, compact):
        scale = max(1, parent.winfo_fpixels("1i") / 96)
        super().__init__(parent, bg=TRACK, height=round((23 if compact else 32) * scale), highlightthickness=0)
        self.name = name
        self.color = color
        self.value = None
        self.font = ("Segoe UI", 9 if compact else 12, "bold")
        self.bind("<Configure>", lambda _event: self.draw())

    def update_value(self, value):
        if value != self.value:
            self.value = value
            self.draw()

    def draw(self):
        self.delete("all")
        width, height = self.winfo_width(), self.winfo_height()
        if self.value is not None:
            self.create_rectangle(0, 0, width * self.value / 100, height, fill=self.color, width=0)
        self.create_text(7, height / 2, text=self.name, font=self.font, fill=TEXT, anchor="w")
        self.create_text(width - 7, height / 2, text=percent_text(self.value),
                         font=self.font, fill=TEXT, anchor="e")


class GroupDisplay(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent, bg=SURFACE)
        self.title("Telemetrie Helfer · Zweitmonitor")
        self.geometry("800x530")
        self.minsize(540, 260)
        self.rows = {}
        self.caption = tk.StringVar(master=self)
        tk.Label(self, text="Gruppe", bg=SURFACE, fg=TEXT,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w", padx=12, pady=(10, 0))
        tk.Label(self, textvariable=self.caption, bg=SURFACE, fg=MUTED,
                 font=("Segoe UI", 11)).pack(anchor="w", padx=12, pady=(0, 8))

        panel = tk.Frame(self, bg=SURFACE)
        panel.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.canvas = tk.Canvas(panel, bg=SURFACE, highlightthickness=0)
        scroll = ttk.Scrollbar(panel, orient="vertical", command=self.canvas.yview)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.body = tk.Frame(self.canvas, bg=SURFACE)
        inner = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(inner, width=event.width))
        self.body.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.bind("<MouseWheel>", self.scroll)
        self.bind("<Button-4>", lambda _event: self.canvas.yview_scroll(-1, "units"))
        self.bind("<Button-5>", lambda _event: self.canvas.yview_scroll(1, "units"))

    def scroll(self, event):
        if event.delta:
            self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def render(self, caption, rows):
        self.caption.set(caption)
        active = {row.id for row in rows}
        for key in self.rows.keys() - active:
            self.rows.pop(key)[0].destroy()
        for row in rows:
            if row.id not in self.rows:
                self.rows[row.id] = self.make_row(row.name)
            _, status, health = self.rows[row.id]
            if status.cget("text") != row.status:
                status.configure(text=row.status)
            health.update_value(row.health)

    def make_row(self, name):
        card = tk.Frame(self.body, bg=CARD, padx=15, pady=12)
        card.pack(fill="x", pady=(0, 10))
        tk.Label(card, text=name, bg=CARD, fg=TEXT, font=("Segoe UI", 16, "bold")).pack(anchor="w")
        status = tk.Label(card, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 10))
        status.pack(anchor="w")
        health = VitalBar(card, "Gesundheit", HEALTH_COLOR, False)
        health.pack(fill="x", pady=(8, 0))
        return card, status, health


def character_status(health, status):
    if status == "alive" and health == 0:
        return "Zustand unklar"
    if status in LIFE_LABELS:
        return LIFE_LABELS[status]
    if health is None:
        return "Wartet auf Spieldaten"
    return "Zustand unklar" if health == 0 else "HP empfangen"


class GroupRoom(ttk.Frame):
    def __init__(self, parent, overlays):
        super().__init__(parent, padding=12)
        self.overlays = overlays
        self.session = None
        self.host = False
        self.monitor = None
        self.rows = []
        self.connected = False

        self.name = tk.StringVar(master=self, value="Spieler")
        self.code = tk.StringVar(master=self)
        self.send = tk.BooleanVar(master=self, value=False)
        self.receive = tk.BooleanVar(master=self, value=True)
        self.status = tk.StringVar(master=self, value="Raum öffnen oder mit einem Raumcode beitreten.")
        self.clipboard_notice = tk.StringVar(master=self)

        form = ttk.Frame(self)
        form.pack(fill="x")
        form.columnconfigure((0, 1), weight=1)
        ttk.Label(form, text="Anzeigename").grid(row=0, column=0, sticky="w")
        ttk.Label(form, text="Raumcode").grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.name_entry = ttk.Entry(form, textvariable=self.name)
        self.name_entry.grid(row=1, column=0, sticky="ew", pady=(3, 0))
        self.code_entry = ttk.Entry(form, textvariable=self.code)
        self.code_entry.grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=(3, 0))
        self.code_entry.bind("<Return>", lambda _event: self.connect(False) if self.session is None else None)

        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=(8, 12))
        self.open_button = ttk.Button(actions, text="Internet-Raum öffnen",
                                      command=lambda: self.connect(True, internet=True))
        self.local_button = ttk.Button(actions, text="Lokal öffnen", command=lambda: self.connect(True))
        self.join_button = ttk.Button(actions, text="Beitreten", command=lambda: self.connect(False))
        self.copy_button = ttk.Button(actions, text="Code kopieren", command=self.copy_code)
        self.leave_button = ttk.Button(actions, text="Raum verlassen", command=self.leave)
        for button in (self.open_button, self.local_button, self.join_button, self.copy_button, self.leave_button):
            button.pack(side="left", padx=(0, 6))
        ttk.Label(actions, textvariable=self.clipboard_notice).pack(side="left")

        ttk.Checkbutton(self, text="Eigene Telemetrie senden (HP und Status)",
                        variable=self.send).pack(anchor="w")
        ttk.Checkbutton(self, text="Telemetrie der Gruppe empfangen", variable=self.receive).pack(anchor="w")
        ttk.Label(self, textvariable=self.status, wraplength=525).pack(anchor="w", pady=(8, 8))

        views = ttk.Frame(self)
        views.pack(fill="x", pady=(0, 8))
        self.compact_button = ttk.Button(views, text="Gruppenoverlay einblenden", command=self.toggle_compact)
        self.move_button = ttk.Button(views, text="Overlay verschieben", command=self.toggle_move)
        self.monitor_button = ttk.Button(views, text="Ansicht für zweiten Monitor",
                                         command=lambda: self.open_display(False))
        self.compact_button.pack(side="left", padx=(0, 6))
        self.move_button.pack(side="left", padx=(0, 6))
        self.monitor_button.pack(side="left")

        roster = ttk.Frame(self)
        roster.pack(fill="both", expand=True)
        columns = ("name", "health", "status")
        self.tree = ttk.Treeview(roster, show="headings", columns=columns, height=5)
        for column, label, width in zip(columns, ("Teilnehmer", "HP", "Status"), (135, 60, 200)):
            self.tree.heading(column, text=label)
            self.tree.column(column, width=width, minwidth=48, stretch=column in ("name", "status"))
        self.tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(roster, orient="vertical", command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.apply_button_state()

    def connect(self, host, *, internet=False):
        if self.session is not None:
            return
        try:
            self.session = RoomSession(self.name.get(), None if host else self.code.get(), internet=internet)
        except RoomError as error:
            self.status.set(str(error))
            return
        self.host = host
        if host:
            self.code.set("")
            self.status.set("Internet-Raum wird über Cloudflare geöffnet …" if internet else "Lokaler Raum wird geöffnet …")
        else:
            self.status.set("Internet-Raum wird gesucht …" if self.session.internet else "Lokaler Raum wird gesucht …")
        self.clipboard_notice.set("")
        self.apply_button_state()

    def leave(self, reason="Raum verlassen."):
        if self.session is not None:
            self.session.close()
            self.session = None
        self.connected = False
        self.status.set(reason)
        self.clipboard_notice.set("")
        if self.overlays.visible(ROOM_OVERLAY) is not None:
            self.overlays.toggle(ROOM_OVERLAY)
        self.apply_button_state()
        self.render_rows([])

    def apply_button_state(self):
        in_session = self.session is not None
        for widget in (self.open_button, self.local_button, self.join_button):
            widget.state(["disabled" if in_session else "!disabled"])
        for widget in (self.name_entry, self.code_entry):
            widget.state(["readonly" if in_session else "!readonly"])
        self.leave_button.state(["!disabled" if in_session else "disabled"])
        for widget in (self.copy_button, self.monitor_button):
            widget.state(["!disabled" if self.connected else "disabled"])
        self.overlay_controls()

    def overlay_controls(self):
        compact = self.overlays.visible(ROOM_OVERLAY)
        self.compact_button.state(["!disabled" if self.connected or compact is not None else "disabled"])
        self.compact_button.configure(text="Gruppenoverlay ausblenden" if compact is not None
                                      else "Gruppenoverlay einblenden")
        self.move_button.state(["!disabled" if compact is not None else "disabled"])
        self.move_button.configure(text="Position bestätigen" if compact is not None and compact.moving
                                   else "Overlay verschieben")

    def copy_code(self):
        self.clipboard_clear()
        self.clipboard_append(self.code.get())
        self.clipboard_notice.set("Kopiert")

    def open_display(self, compact=False):
        if compact:
            if self.overlays.visible(ROOM_OVERLAY) is None:
                self.toggle_compact()
            return
        if self.monitor is None or not self.monitor.winfo_exists():
            self.monitor = GroupDisplay(self)
            self.monitor.render(self.display_caption(), self.rows)
        else:
            self.monitor.deiconify()
        self.monitor.lift()

    def toggle_compact(self):
        self.overlays.toggle(ROOM_OVERLAY)
        self.overlay_controls()

    def toggle_move(self):
        self.overlays.toggle_move(ROOM_OVERLAY)
        self.overlay_controls()

    def display_caption(self):
        if not self.connected:
            return self.status.get()
        return f"{len(self.rows)} im Raum"

    def refresh(self, health, life, local_query):
        self.overlay_controls()
        if self.session is None:
            return
        send, receive = self.send.get(), self.receive.get()
        self.session.update(send, receive, health, life)
        state = self.session.snapshot()
        if state.error:
            self.leave(state.error)
            return
        if not state.code:
            return
        if not self.connected:
            self.connected = True
            self.code.set(state.code)
            self.apply_button_state()
        if state.message:
            self.status.set(state.message)
            self.render_rows([])
            return
        room_status = "Raum geöffnet" if self.host else "Raum verbunden"
        mode = "Internet über Cloudflare" if self.session.internet else "Lokal auf diesem PC"
        self.status.set(f"{room_status} · {len(state.members)} im Raum · {mode}")
        self.render_rows([self.member_row(member, receive, health, life, local_query) for member in state.members])

    @staticmethod
    def member_row(member, receive, health, life, local_query):
        if member.own:
            status = character_status(health, life) if local_query else "Lokale Abfrage aus"
            return DisplayRow(member.id, f"{member.name} (du)", status, health)
        if not receive:
            status = "Empfang aus"
        elif not member.online:
            status = "Offline"
        elif not member.sharing:
            status = "Teilt keine Telemetrie"
        else:
            return DisplayRow(member.id, member.name, character_status(member.health, member.status), member.health)
        return DisplayRow(member.id, member.name, status, None)

    def render_rows(self, rows):
        if rows != self.rows:
            self.rows = rows
            active = {row.id for row in rows}
            removed = set(self.tree.get_children()) - active
            if removed:
                self.tree.delete(*removed)
            for row in rows:
                values = (row.name, percent_text(row.health), row.status)
                if self.tree.exists(row.id):
                    self.tree.item(row.id, values=values)
                else:
                    self.tree.insert("", "end", iid=row.id, values=values)
        if self.monitor is not None and self.monitor.winfo_exists():
            self.monitor.render(self.display_caption(), rows)
