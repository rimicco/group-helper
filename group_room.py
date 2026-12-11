"""Group room controls and two independent desktop telemetry views."""

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk

from overlay_window import WINDOWS, move_window, set_click_through
from room import RoomError, RoomSession

SURFACE = "#101a29"
CARD = "#192738"
TRACK = "#26384d"
TRANSPARENCY_KEY = "#ff00ff"
OVERLAY_OPACITY = 0.86
TEXT = "#f0f5fc"
MUTED = "#a7b9ce"
HEALTH_COLOR = "#246857"
OXYGEN_COLOR = "#285d87"


def percent_text(value):
    return "–" if value is None else f"{value:.0f} %"


@dataclass(frozen=True)
class DisplayRow:
    id: str
    name: str
    status: str
    health: float | None
    oxygen: float | None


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
    def __init__(self, parent, compact):
        super().__init__(parent)
        self.compact = compact
        self.moving = False
        self.drag_origin = None
        self.surface = TRANSPARENCY_KEY if compact and WINDOWS else SURFACE
        self.title("Telemetrie Helfer · Kompakt" if compact else "Telemetrie Helfer · Zweitmonitor")
        self.geometry("430x240+36+80" if compact else "800x530")
        min_width, min_height = (410, 160) if compact else (540, 260)
        self.minsize(min_width, min_height)
        if compact:
            self.overrideredirect(True)
            if WINDOWS:
                self.attributes("-transparentcolor", TRANSPARENCY_KEY)
            self.attributes("-alpha", OVERLAY_OPACITY)
            self.attributes("-topmost", True)
            self.bind("<Map>", self.on_map)
            self.bind("<ButtonPress-1>", self.start_drag)
            self.bind("<B1-Motion>", self.drag)
            self.bind("<ButtonRelease-1>", self.end_drag)
        self.configure(bg=self.surface)
        self.rows = {}
        self.caption = tk.StringVar(master=self)
        title_background = CARD if compact else SURFACE
        title = tk.Frame(self, bg=title_background, padx=6 if compact else 0)
        if compact:
            title.pack(anchor="w", padx=4, pady=(4, 5))
        else:
            title.pack(fill="x", padx=12, pady=(10, 8))
        self.heading = tk.StringVar(master=self, value="Gruppe")
        tk.Label(title, textvariable=self.heading, bg=title_background, fg=TEXT,
                 font=("Segoe UI", 10 if compact else 23, "bold")).pack(
            side="left" if compact else "top", anchor="w", padx=(0, 6) if compact else 0,
        )
        tk.Label(title, textvariable=self.caption, bg=title_background, fg=MUTED,
                 font=("Segoe UI", 9 if compact else 11)).pack(side="left" if compact else "top", anchor="w")

        panel = tk.Frame(self, bg=self.surface)
        panel.pack(fill="both", expand=True, padx=4 if compact else 12, pady=(0, 12))
        self.canvas = tk.Canvas(panel, bg=self.surface, highlightthickness=0, borderwidth=0)
        if not compact:
            scroll = ttk.Scrollbar(panel, orient="vertical", command=self.canvas.yview)
            scroll.pack(side="right", fill="y")
            self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=self.surface)
        inner = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(inner, width=event.width))
        self.body.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.bind("<MouseWheel>", self.scroll)
        self.bind("<Button-4>", lambda _event: self.canvas.yview_scroll(-1, "units"))
        self.bind("<Button-5>", lambda _event: self.canvas.yview_scroll(1, "units"))

    def on_map(self, event):
        if event.widget is self:
            set_click_through(self, not self.moving)

    def set_moving(self, moving):
        self.moving = moving
        self.drag_origin = None
        self.heading.set("Zum Verschieben ziehen" if moving else "Gruppe")
        self.configure(cursor="fleur" if moving else "")
        if self.winfo_ismapped():
            set_click_through(self, not moving)

    def start_drag(self, event):
        if self.moving:
            self.drag_origin = (event.x_root, event.y_root, self.winfo_rootx(), self.winfo_rooty())

    def drag(self, event):
        if self.drag_origin is not None:
            mouse_x, mouse_y, left, top = self.drag_origin
            move_window(self, left + event.x_root - mouse_x, top + event.y_root - mouse_y)

    def end_drag(self, _event):
        self.drag_origin = None

    def scroll(self, event):
        if event.delta:
            units = max(1, abs(event.delta) // 120)
            self.canvas.yview_scroll(-units if event.delta > 0 else units, "units")

    def render(self, caption, rows):
        if self.caption.get() != caption:
            self.caption.set(caption)
        active = {row.id for row in rows}
        for key in self.rows.keys() - active:
            card, *_ = self.rows.pop(key)
            card.destroy()
        for row in rows:
            if row.id not in self.rows:
                self.rows[row.id] = self.make_row(row.name)
            _, status, health, oxygen = self.rows[row.id]
            if status.cget("text") != row.status:
                status.configure(text=row.status)
            health.update_value(row.health)
            oxygen.update_value(row.oxygen)

    def make_row(self, name):
        compact = self.compact
        card = tk.Frame(self.body, bg=self.surface if compact else CARD, padx=0 if compact else 15,
                        pady=0 if compact else 12)
        card.pack(fill="x", pady=(0, 5 if compact else 10))
        details = tk.Frame(card, bg=CARD, padx=6 if compact else 0)
        details.grid(row=0, column=0, columnspan=1 if compact else 2, sticky="ew")
        tk.Label(details, text=name, bg=CARD, fg=TEXT,
                 font=("Segoe UI", 10 if compact else 16, "bold")).pack(anchor="w")
        status = tk.Label(details, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8 if compact else 10))
        status.pack(anchor="w")
        health = VitalBar(card, "HP" if compact else "Gesundheit", HEALTH_COLOR, compact)
        oxygen = VitalBar(card, "O₂" if compact else "Sauerstoff", OXYGEN_COLOR, compact)
        if compact:
            card.grid_columnconfigure(0, weight=3, minsize=128)
            card.grid_columnconfigure((1, 2), weight=1, minsize=108)
            health.grid(row=0, column=1, padx=(6, 3), sticky="ew")
            oxygen.grid(row=0, column=2, padx=(3, 0), sticky="ew")
        else:
            card.grid_columnconfigure((0, 1), weight=1, uniform="vitals")
            health.grid(row=1, column=0, padx=(0, 5), pady=(8, 0), sticky="ew")
            oxygen.grid(row=1, column=1, padx=(5, 0), pady=(8, 0), sticky="ew")
        return card, status, health, oxygen


class GroupRoom(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=12)
        self.session = None
        self.host = False
        self.windows = {}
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
        self.open_button = ttk.Button(actions, text="Raum öffnen", command=lambda: self.connect(True))
        self.join_button = ttk.Button(actions, text="Beitreten", command=lambda: self.connect(False))
        self.copy_button = ttk.Button(actions, text="Code kopieren", command=self.copy_code)
        self.leave_button = ttk.Button(actions, text="Raum verlassen", command=self.leave)
        for button in (self.open_button, self.join_button, self.copy_button, self.leave_button):
            button.pack(side="left", padx=(0, 6))
        ttk.Label(actions, textvariable=self.clipboard_notice).pack(side="left")

        ttk.Checkbutton(self, text="Eigene Telemetrie senden (Gesundheit und Sauerstoff)",
                        variable=self.send).pack(anchor="w")
        ttk.Checkbutton(self, text="Telemetrie der Gruppe empfangen", variable=self.receive).pack(anchor="w")
        ttk.Label(self, textvariable=self.status, wraplength=525).pack(anchor="w", pady=(8, 8))

        views = ttk.Frame(self)
        views.pack(fill="x", pady=(0, 8))
        self.compact_button = ttk.Button(views, text="Kompakt einblenden", command=self.toggle_compact)
        self.move_button = ttk.Button(views, text="Overlay verschieben", command=self.toggle_move)
        self.monitor_button = ttk.Button(views, text="Ansicht für zweiten Monitor",
                                         command=lambda: self.open_display(False))
        self.compact_button.pack(side="left", padx=(0, 6))
        self.move_button.pack(side="left", padx=(0, 6))
        self.monitor_button.pack(side="left")

        roster = ttk.Frame(self)
        roster.pack(fill="both", expand=True)
        columns = ("name", "health", "oxygen", "status")
        self.tree = ttk.Treeview(roster, show="headings", columns=columns, height=5)
        for column, label, width in zip(columns, ("Teilnehmer", "HP", "O₂", "Status"), (135, 60, 60, 200)):
            self.tree.heading(column, text=label)
            self.tree.column(column, width=width, minwidth=48, stretch=column in ("name", "status"))
        self.tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(roster, orient="vertical", command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.apply_button_state()

    def connect(self, host):
        if self.session is not None:
            return
        try:
            self.session = RoomSession(self.name.get(), None if host else self.code.get())
        except RoomError as error:
            self.status.set(str(error))
            return
        self.host = host
        self.status.set("Raum wird geöffnet …" if host else "Raum wird gesucht …")
        self.clipboard_notice.set("")
        self.apply_button_state()

    def leave(self, reason="Raum verlassen."):
        if self.session is not None:
            self.session.close()
            self.session = None
        self.connected = False
        self.status.set(reason)
        self.clipboard_notice.set("")
        compact = self.visible_compact()
        if compact is not None:
            compact.set_moving(False)
            compact.withdraw()
        self.apply_button_state()
        self.render_rows([])

    def apply_button_state(self):
        in_session = self.session is not None
        for widget in (self.open_button, self.join_button):
            widget.state(["disabled" if in_session else "!disabled"])
        for widget in (self.name_entry, self.code_entry):
            widget.state(["readonly" if in_session else "!readonly"])
        self.leave_button.state(["!disabled" if in_session else "disabled"])
        for widget in (self.copy_button, self.compact_button, self.monitor_button):
            widget.state(["!disabled" if self.connected else "disabled"])
        compact = self.visible_compact()
        self.compact_button.configure(text="Kompakt ausblenden" if compact is not None else "Kompakt einblenden")
        self.move_button.state(["!disabled" if compact is not None else "disabled"])
        self.move_button.configure(text="Position bestätigen" if compact is not None and compact.moving
                                   else "Overlay verschieben")

    def copy_code(self):
        self.clipboard_clear()
        self.clipboard_append(self.code.get())
        self.clipboard_notice.set("Kopiert")

    def open_display(self, compact):
        display = self.windows.get(compact)
        if display is None or not display.winfo_exists():
            display = GroupDisplay(self, compact)
            self.windows[compact] = display
            display.render(self.display_caption(), self.rows)
        else:
            display.deiconify()
        display.lift()
        self.apply_button_state()

    def visible_compact(self):
        display = self.windows.get(True)
        if display is not None and display.winfo_exists() and display.state() != "withdrawn":
            return display
        return None

    def toggle_compact(self):
        display = self.visible_compact()
        if display is None:
            self.open_display(True)
        else:
            display.set_moving(False)
            display.withdraw()
            self.apply_button_state()

    def toggle_move(self):
        display = self.visible_compact()
        if display is not None:
            display.set_moving(not display.moving)
            self.apply_button_state()

    def display_caption(self):
        if not self.connected:
            return self.status.get()
        return f"{len(self.rows)} im Raum"

    def refresh(self, health, oxygen, local_query):
        if self.session is None:
            return
        send, receive = self.send.get(), self.receive.get()
        self.session.update(send, receive, health, oxygen)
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
        room_status = "Raum geöffnet" if self.host else "Raum verbunden"
        self.status.set(f"{room_status} · {len(state.members)} im Raum · Test auf diesem PC")
        self.render_rows([self.member_row(member, receive, health, oxygen, local_query) for member in state.members])

    @staticmethod
    def member_row(member, receive, health, oxygen, local_query):
        if member.own:
            status = "Lokale Abfrage aus"
            if local_query:
                status = "Eigene Werte" if health is not None or oxygen is not None else "Wartet auf Spieldaten"
            return DisplayRow(member.id, f"{member.name} (du)", status, health, oxygen)
        if not receive:
            status = "Empfang aus"
        elif not member.online:
            status = "Offline"
        elif not member.sharing:
            status = "Teilt keine Telemetrie"
        elif member.health is None and member.oxygen is None:
            status = "Wartet auf Spieldaten"
        else:
            return DisplayRow(member.id, member.name, "Live", member.health, member.oxygen)
        return DisplayRow(member.id, member.name, status, None, None)

    def render_rows(self, rows):
        if rows != self.rows:
            self.rows = rows
            active = {row.id for row in rows}
            removed = set(self.tree.get_children()) - active
            if removed:
                self.tree.delete(*removed)
            for row in rows:
                values = (row.name, percent_text(row.health), percent_text(row.oxygen), row.status)
                if self.tree.exists(row.id):
                    self.tree.item(row.id, values=values)
                else:
                    self.tree.insert("", "end", iid=row.id, values=values)
        for compact, display in list(self.windows.items()):
            if display.winfo_exists():
                display.render(self.display_caption(), rows)
            else:
                del self.windows[compact]
