"""Group room controls and two independent desktop telemetry views."""

from dataclasses import dataclass, field
import tkinter as tk
from tkinter import ttk

from overlay_settings import ROOM_OVERLAY
from room import LIFE_LABELS, RoomError, RoomSession, shared_values
from telemetry_fields import present, formatted

SURFACE = "#101a29"
CARD = "#192738"
TRACK = "#26384d"
TEXT = "#f0f5fc"
MUTED = "#a7b9ce"
HEALTH_COLOR = "#246857"
ACTIVE_COLOR = "#167248"
WAIT_COLOR = "#9b650b"
PAUSED_COLOR = "#4e5967"


def sending_status(enabled, connected, local_query, shared_fields, health, life, values, acknowledged=False):
    if not enabled:
        return "Teilen pausiert · es werden keine Daten geteilt", PAUSED_COLOR
    if not connected:
        return "Teilen bereit · wartet auf Raumverbindung", WAIT_COLOR
    permitted = {"room.health", "room.status"} if shared_fields is None else set(shared_fields)
    if not permitted:
        return "Nicht geteilt · keine Felder unter Datenfreigabe ausgewählt", WAIT_COLOR
    if not local_query:
        return "Nicht geteilt · Telemetrie zuerst starten", WAIT_COLOR
    count = sum(present(value) for value in shared_values(values, permitted).values())
    count += int("room.health" in permitted and health is not None)
    count += int("room.status" in permitted and life is not None)
    if not count:
        return "Nicht geteilt · wartet auf freigegebene Spieldaten", WAIT_COLOR
    if not acknowledged:
        return "Teilen wird gestartet · wartet auf Raumbestätigung", WAIT_COLOR
    return f"Daten werden geteilt · {count} {'Feld' if count == 1 else 'Felder'}", ACTIVE_COLOR


def receiving_status(enabled, connected, members):
    if not enabled:
        return "Empfang pausiert · Gruppendaten werden nicht angezeigt", PAUSED_COLOR
    if not connected:
        return "Empfang bereit · wartet auf Raumverbindung", WAIT_COLOR
    peers = [member for member in members if not member.own and member.online]
    if not peers:
        return "Empfang aktiv · keine weiteren Teilnehmer online", ACTIVE_COLOR
    sources = [member for member in peers if member.sharing]
    if not sources:
        return "Empfang aktiv · noch niemand teilt Daten", ACTIVE_COLOR
    received = sum(bool(member.health is not None or member.status is not None or
                        any(present(value) for value in member.telemetry.values())) for member in sources)
    if not received:
        return "Empfang aktiv · wartet auf freigegebene Gruppendaten", WAIT_COLOR
    return f"Empfängt Gruppendaten · {received} Spieler", ACTIVE_COLOR


def percent_text(value):
    return "–" if value is None else f"{value:.0f} %"


@dataclass(frozen=True)
class DisplayRow:
    id: str
    name: str
    status: str
    health: float | None
    own: bool = False
    values: dict = field(default_factory=dict)
    life: str | None = None
    data_status: str = ""


class VitalBar(tk.Canvas):
    def __init__(self, parent, name, color, compact):
        scale = max(1, parent.winfo_fpixels("1i") / 96)
        super().__init__(parent, bg=TRACK, height=round((23 if compact else 32) * scale), highlightthickness=0)
        self.name = name
        self.color = color
        self.value = None
        self.font = ("Segoe UI", 9 if compact else 12, "bold")
        self.fill_item = self.create_rectangle(0, 0, 0, 0, fill=self.color, width=0)
        self.name_item = self.create_text(7, 0, text=self.name, font=self.font, fill=TEXT, anchor="w")
        self.value_item = self.create_text(0, 0, font=self.font, fill=TEXT, anchor="e")
        self.bind("<Configure>", lambda _event: self.draw())

    def update_value(self, value):
        if value != self.value:
            self.value = value
            self.draw()

    def draw(self):
        width, height = self.winfo_width(), self.winfo_height()
        self.coords(self.fill_item, 0, 0, width * max(0, min(100, self.value or 0)) / 100, height)
        self.coords(self.name_item, 7, height / 2)
        self.coords(self.value_item, width - 7, height / 2)
        self.itemconfigure(self.value_item, text=percent_text(self.value))



def character_status(health, status):
    if status == "alive" and health == 0:
        return "Zustand unklar"
    if status in LIFE_LABELS:
        return LIFE_LABELS[status]
    if health is None:
        return "Wartet auf Spieldaten"
    return "Zustand unklar" if health == 0 else "Lebensstatus unbekannt"


class GroupRoom(ttk.Frame):
    def __init__(self, parent, overlays):
        super().__init__(parent, padding=12)
        self.overlays = overlays
        self.session = None
        self.host = False
        self.monitor = None
        self.technical_monitor = None
        self.rows = []
        self.room_rows = []
        self.connected = False
        self.transfer_members = ()
        self.transfer_context = (None, None, False, {}, None)
        self.transfer_connected = False
        self.transfer_columns = None

        self.name = tk.StringVar(master=self, value="Spieler")
        self.code = tk.StringVar(master=self)
        self.send = tk.BooleanVar(master=self, value=False)
        self.receive = tk.BooleanVar(master=self, value=True)
        self.status = tk.StringVar(master=self, value="Raum erstellen oder einem Raum beitreten.")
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
        self.open_button = ttk.Button(actions, text="Raum erstellen",
                                      command=lambda: self.connect(True, internet=True))
        self.join_button = ttk.Button(actions, text="Beitreten", command=lambda: self.connect(False))
        self.copy_button = ttk.Button(actions, text="Code kopieren", command=self.copy_code)
        self.leave_button = ttk.Button(actions, text="Raum verlassen", command=self.leave)
        for button in (self.open_button, self.join_button, self.copy_button, self.leave_button):
            button.pack(side="left", padx=(0, 6))
        ttk.Label(actions, textvariable=self.clipboard_notice).pack(side="left")
        ttk.Label(self, text="Beim Erstellen wird ein verschlüsselter Cloudflare-Tunnel aufgebaut. Beim Beitreten wird die Verbindung über diesen Tunnel hergestellt.", wraplength=900).pack(anchor="w", pady=(0, 10))

        self.transfer_controls = ttk.Frame(self)
        self.transfer_controls.pack(fill="x", pady=(0, 8))
        self.transfer_controls.columnconfigure((0, 1), weight=1)
        self.send_box = ttk.LabelFrame(self.transfer_controls, text="Eigene Daten teilen", padding=10)
        self.receive_box = ttk.LabelFrame(self.transfer_controls, text="Gruppendaten empfangen", padding=10)
        self.send_box.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.receive_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        send_buttons = ttk.Frame(self.send_box)
        send_buttons.pack(anchor="w")
        self.start_sharing_button = ttk.Button(send_buttons, text="Daten teilen", command=lambda: self.set_sending(True))
        self.pause_sharing_button = ttk.Button(send_buttons, text="Teilen pausieren", command=lambda: self.set_sending(False))
        self.start_sharing_button.pack(side="left", padx=(0, 6))
        self.pause_sharing_button.pack(side="left")
        self.sharing_status = tk.StringVar(master=self)
        self.sharing_status_label = ttk.Label(self.send_box, textvariable=self.sharing_status, wraplength=430)
        self.sharing_status_label.pack(anchor="w", pady=(8, 3))
        self.sharing_hint = ttk.Label(self.send_box, text="Überträgt die unter Datenfreigabe ausgewählten Informationen.", wraplength=430)
        self.sharing_hint.pack(anchor="w")
        receive_buttons = ttk.Frame(self.receive_box)
        receive_buttons.pack(anchor="w")
        self.start_receiving_button = ttk.Button(receive_buttons, text="Gruppendaten empfangen", command=lambda: self.set_receiving(True))
        self.pause_receiving_button = ttk.Button(receive_buttons, text="Empfang pausieren", command=lambda: self.set_receiving(False))
        self.start_receiving_button.pack(side="left", padx=(0, 6))
        self.pause_receiving_button.pack(side="left")
        self.receiving_status = tk.StringVar(master=self)
        self.receiving_status_label = ttk.Label(self.receive_box, textvariable=self.receiving_status, wraplength=430)
        self.receiving_status_label.pack(anchor="w", pady=(8, 3))
        self.receiving_hint = ttk.Label(self.receive_box, text="Empfang unabhängig vom Teilen eigener Daten steuern.", wraplength=430)
        self.receiving_hint.pack(anchor="w")
        self.transfer_controls.bind("<Configure>", self.layout_transfer_controls)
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
        ttk.Button(views, text="Technikfenster", command=self.open_technical).pack(side="left", padx=6)

        roster = ttk.Frame(self)
        roster.pack(fill="both", expand=True)
        columns = ("name", "data", "location", "ship", "role", "health", "status", "fields")
        self.tree = ttk.Treeview(roster, show="headings", columns=columns, height=5)
        for column, label, width in zip(columns,
            ("Teilnehmer", "Datenstatus", "Aufenthaltsort", "Schiff / Fahrzeug", "Rolle / Sitz", "HP", "Zustand", "Felder"),
            (135, 155, 190, 160, 155, 60, 155, 55)):
            self.tree.heading(column, text=label)
            self.tree.column(column, width=width, minwidth=48, stretch=column in ("name", "location", "ship", "status"))
        roster.rowconfigure(0, weight=1)
        roster.columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(roster, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        horizontal = ttk.Scrollbar(roster, orient="horizontal", command=self.tree.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        self.tree.configure(xscrollcommand=horizontal.set)
        self.apply_button_state()

    def layout_transfer_controls(self, event):
        columns = 2 if event.width >= 800 else 1
        width = max(250, event.width // columns - 42)
        for label in (self.sharing_status_label, self.sharing_hint, self.receiving_status_label, self.receiving_hint):
            label.configure(wraplength=width)
        if columns == self.transfer_columns:
            return
        self.transfer_columns = columns
        self.send_box.grid_configure(row=0, column=0, padx=(0, 6) if columns == 2 else 0)
        self.receive_box.grid_configure(row=0 if columns == 2 else 1, column=1 if columns == 2 else 0,
                                       padx=(6, 0) if columns == 2 else 0, pady=0 if columns == 2 else (8, 0))
        self.transfer_controls.columnconfigure(1, weight=1 if columns == 2 else 0)

    def set_sending(self, enabled):
        self.send.set(enabled)
        self.update_transfer_controls()

    def set_receiving(self, enabled):
        self.receive.set(enabled)
        self.update_transfer_controls()

    def update_transfer_controls(self):
        sending, receiving = self.send.get(), self.receive.get()
        self.start_sharing_button.state(["disabled" if sending else "!disabled"])
        self.pause_sharing_button.state(["!disabled" if sending else "disabled"])
        self.start_receiving_button.state(["disabled" if receiving else "!disabled"])
        self.pause_receiving_button.state(["!disabled" if receiving else "disabled"])
        connected = self.session is not None and self.connected and self.transfer_connected
        acknowledged = any(member.own and member.online and member.sharing for member in self.transfer_members)
        text, color = sending_status(sending, connected, self.transfer_context[2], self.transfer_context[4],
                                     self.transfer_context[0], self.transfer_context[1], self.transfer_context[3], acknowledged)
        self.sharing_status.set(text)
        self.sharing_status_label.configure(foreground=color)
        text, color = receiving_status(receiving, connected, self.transfer_members)
        self.receiving_status.set(text)
        self.receiving_status_label.configure(foreground=color)

    def connect(self, host, *, internet=True):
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
            self.status.set("Verschlüsselter Cloudflare-Tunnel wird erstellt …" if internet else "Lokaler Testraum wird erstellt …")
        else:
            self.status.set("Verbindung über den verschlüsselten Cloudflare-Tunnel wird hergestellt …" if self.session.internet else "Lokaler Testraum wird gesucht …")
        self.clipboard_notice.set("")
        self.apply_button_state()

    def leave(self, reason=None):
        if reason is None:
            if self.session is not None and not self.connected:
                reason = "Raumaufbau abgebrochen." if self.host else "Verbindungsaufbau abgebrochen."
            else:
                reason = "Raum verlassen."
        if self.session is not None:
            self.session.close()
            self.session = None
        self.connected = False
        self.room_rows = []
        self.status.set(reason)
        self.clipboard_notice.set("")
        if self.overlays.visible(ROOM_OVERLAY) is not None:
            self.overlays.toggle(ROOM_OVERLAY)
        self.apply_button_state()
        self.render_rows([])

    def apply_button_state(self):
        in_session = self.session is not None
        for widget in (self.open_button, self.join_button):
            widget.state(["disabled" if in_session else "!disabled"])
        for widget in (self.name_entry, self.code_entry):
            widget.state(["readonly" if in_session else "!readonly"])
        self.leave_button.state(["!disabled" if in_session else "disabled"])
        self.leave_button.configure(text=("Raumaufbau abbrechen" if self.host else "Verbindung abbrechen")
                                    if in_session and not self.connected else "Raum verlassen")
        for widget in (self.copy_button, self.monitor_button):
            widget.state(["!disabled" if self.connected else "disabled"])
        self.overlay_controls()
        self.update_transfer_controls()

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
            from tactical_display import TacticalDisplay
            self.monitor = TacticalDisplay(self)
            self.monitor.render(self.display_caption(), self.rows, room_rows=self.room_rows)
        else:
            self.monitor.deiconify()
        self.monitor.lift()

    def open_technical(self):
        from tactical_display import TacticalDisplay
        if self.technical_monitor is None or not self.technical_monitor.winfo_exists():
            self.technical_monitor = TacticalDisplay(self, technical=True)
        self.technical_monitor.deiconify()
        self.technical_monitor.lift()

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

    def refresh(self, health, life, local_query, values=None, shared_fields=None):
        values = values or {}
        self.local_values = values
        self.transfer_context = (health, life, local_query, values, shared_fields)
        self.overlay_controls()
        if self.session is None:
            self.room_rows = []
            self.transfer_connected = False
            self.transfer_members = ()
            self.update_transfer_controls()
            self.render_rows([DisplayRow("local", "Du", character_status(health, life), health, True, values, life)])
            return
        send, receive = self.send.get(), self.receive.get()
        self.session.update(send, receive, health, life, values, shared_fields)
        state = self.session.snapshot()
        self.transfer_members = state.members
        self.transfer_connected = bool(state.code) and not state.message and not state.error
        if state.error:
            self.leave(state.error)
            return
        if not state.code:
            if state.message:
                self.status.set(state.message)
            self.update_transfer_controls()
            return
        if not self.connected:
            self.connected = True
            self.code.set(state.code)
            self.apply_button_state()
        self.update_transfer_controls()
        if state.message:
            self.room_rows = []
            self.status.set(state.message)
            self.render_rows([])
            return
        room_status = "Raum geöffnet" if self.host else "Raum verbunden"
        mode = "Cloudflare · verschlüsselter Tunnel" if self.session.internet else "Lokaler Testraum"
        self.status.set(f"{room_status} · {len(state.members)} im Raum · {mode}")
        self.room_rows = [self.shared_member_row(member, receive) for member in state.members]
        self.render_rows([self.member_row(member, receive, health, life, local_query, values) for member in state.members])

    @staticmethod
    def shared_member_row(member, receive):
        name = f"{member.name} (du)" if member.own else member.name
        if not receive:
            return DisplayRow(member.id, name, "Empfang pausiert", None, member.own, data_status="Empfang pausiert")
        if not member.online:
            return DisplayRow(member.id, name, "Verbindung veraltet", None, member.own, data_status="Offline / veraltet")
        if not member.sharing:
            return DisplayRow(member.id, name, "Teilt keine Telemetrie", None, member.own, data_status="Teilen pausiert")
        count = sum(present(value) for value in member.telemetry.values()) + int(member.health is not None) + int(member.status is not None)
        return DisplayRow(member.id, name, character_status(member.health, member.status), member.health,
                          member.own, member.telemetry, member.status,
                          "Aktuelle Raumdaten" if count else "Wartet auf Messwerte")

    @staticmethod
    def member_row(member, receive, health, life, local_query, values=None):
        if member.own:
            status = character_status(health, life) if local_query else "Lokale Abfrage aus"
            return DisplayRow(member.id, f"{member.name} (du)", status, health, True, values or {}, life,
                              "Lokal · teilt" if member.sharing else "Lokal · Teilen pausiert")
        if not receive:
            status = "Empfang aus"
        elif not member.online:
            status = "Offline"
        elif not member.sharing:
            status = "Teilt keine Telemetrie"
        else:
            return DisplayRow(member.id, member.name, character_status(member.health, member.status), member.health, False, member.telemetry, member.status, "Aktuelle Raumdaten" if member.telemetry or member.health is not None or member.status is not None else "Wartet auf Messwerte")
        return DisplayRow(member.id, member.name, status, None, data_status=status)

    def render_rows(self, rows):
        self.rows = list(rows)
        table_rows = self.room_rows if self.session is not None else self.rows
        active = {row.id for row in table_rows}
        removed = set(self.tree.get_children()) - active
        if removed: self.tree.delete(*removed)
        for row in table_rows:
            def value(key):
                return formatted(key, row.values[key]) if present(row.values.get(key)) else "–"
            role = " · ".join(value(key) for key in ("actor.state.crew_role", "actor.state.seat_name") if present(row.values.get(key))) or "–"
            count = sum(present(item) for item in row.values.values()) + int(row.health is not None) + int(row.life is not None)
            values = (row.name, row.data_status or ("Lokale Diagnose" if row.own else row.status),
                      value("actor.state.location.hierarchy.display_name"), value("vehicle.state.name"),
                      role, percent_text(row.health), row.status, str(count))
            if self.tree.exists(row.id):
                if self.tree.item(row.id, "values") != values: self.tree.item(row.id, values=values)
            else:
                self.tree.insert("", "end", iid=row.id, values=values)
        if self.monitor is not None and self.monitor.winfo_exists():
            self.monitor.render(self.display_caption(), rows, room_rows=self.room_rows)
        if self.technical_monitor is not None and self.technical_monitor.winfo_exists():
            self.technical_monitor.render(self.display_caption(), rows)

