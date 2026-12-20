"""Editable desktop overlays for app-local telemetry and shared room data."""

import json
import tkinter as tk
from tkinter import ttk

from group_room import CARD, HEALTH_COLOR, MUTED, SURFACE, TEXT, TRACK, VitalBar
from overlay_settings import (
    COMPACT, DETAIL, HIDDEN, MODES, OXYGEN, OXYGEN_PATH, PRESETS, ROOM_FIELDS, ROOM_OVERLAY,
    OverlayProfile, OverlayStore, field_label, game_fields, preset_fields,
)
from overlay_window import WINDOWS, move_window, point_on_screen, set_click_through
from room import gauge_percent
from telemetry_fields import THEMES, HUD_FIELDS, field_label, formatted, present, theme_for
from field_picker import FieldPicker

TRANSPARENCY_KEY = "#ff00ff"


def display_value(value):
    if value is None:
        return "–"
    if isinstance(value, float):
        return f"{value:.6g}"
    if isinstance(value, str):
        return value or "–"
    return json.dumps(value, ensure_ascii=False, default=str)


class OverlayPanel(tk.Frame):
    def __init__(self, parent, width, surface, details):
        super().__init__(parent, bg=surface)
        self.details = details
        self.limit = 276 if details else 200
        self.tiles = {}
        self.order = ()
        self.canvas = tk.Canvas(self, bg=surface, width=width, height=1, highlightthickness=0, borderwidth=0)
        if details:
            scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
            scroll.pack(side="right", fill="y")
            self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=surface)
        inner = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(inner, width=event.width))
        self.body.bind("<Configure>", self.fit_content)

    def fit_content(self, _event=None):
        bounds = self.canvas.bbox("all")
        if bounds:
            self.canvas.configure(scrollregion=bounds, height=min(self.limit, max(1, bounds[3])))

    def render(self, entries):
        order = tuple(key for key, *_ in entries)
        if order != self.order:
            for key in self.tiles.keys() - set(order):
                self.tiles.pop(key)[0].destroy()
            for key, _, _, has_bar, _ in entries:
                if key not in self.tiles:
                    self.tiles[key] = self.make_tile(has_bar)
                self.tiles[key][0].pack_forget()
            for key in order:
                self.tiles[key][0].pack(fill="x", pady=(0, 3))
            self.order = order
        for key, heading, text, _, percentage in entries:
            _, label, body, bar = self.tiles[key]
            if label.cget("text") != heading:
                label.configure(text=heading)
            if body.cget("text") != text:
                body.configure(text=text)
            if bar is not None:
                bar.update_value(percentage)

    def make_tile(self, has_bar):
        card = tk.Frame(self.body, bg=CARD, padx=7, pady=3)
        bar = None
        if has_bar:
            bar = VitalBar(card, "HP", HEALTH_COLOR, True)
            bar.configure(width=104)
            bar.pack(side="right", padx=(7, 0))
        rest = tk.Frame(card, bg=CARD)
        rest.pack(fill="x", expand=True)
        label = tk.Label(rest, bg=CARD, fg=TEXT, font=("Segoe UI", 10, "bold"), anchor="w")
        label.pack(fill="x")
        body = tk.Label(rest, bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left")
        body.pack(fill="x")
        rest.bind("<Configure>", lambda event: body.configure(wraplength=max(40, event.width - 6)))
        return card, label, body, bar


class TelemetryOverlay(tk.Toplevel):
    def __init__(self, parent, profile):
        super().__init__(parent)
        self.withdraw()
        self.profile = profile
        self.title("Telemetrie Helfer · Overlay")
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.surface = TRANSPARENCY_KEY if WINDOWS else SURFACE
        self.configure(bg=self.surface)
        if WINDOWS:
            self.attributes("-transparentcolor", TRANSPARENCY_KEY)
        self.expanded = False
        self.moving = False
        self.drag_origin = None
        self.position = profile.position
        self.width = 330
        self.user_visible = True
        self.frame = tk.Frame(self, bg=self.surface, highlightbackground=MUTED, highlightcolor=MUTED)
        self.frame.pack(fill="both", expand=True)
        header = tk.Frame(self.frame, bg=self.surface, width=self.width, height=30)
        header.pack(fill="x", padx=4)
        header.pack_propagate(False)
        self.heading = tk.Label(header, bg=CARD, fg=TEXT, padx=7, font=("Segoe UI", 10, "bold"))
        self.summary = OverlayPanel(self.frame, self.width, self.surface, details=False)
        self.detail = OverlayPanel(self.frame, self.width - 18, self.surface, details=True)

        self.handle = tk.Toplevel(self)
        self.handle.withdraw()
        self.handle.overrideredirect(True)
        self.handle.attributes("-topmost", True)
        self.handle.geometry("27x25")
        self.arrow = tk.Button(self.handle, text="▸", command=self.toggle_details, takefocus=False,
                               bg=TRACK, fg=TEXT, activebackground=CARD, activeforeground=TEXT,
                               relief="flat", borderwidth=0, highlightthickness=0, cursor="hand2",
                               font=("Segoe UI", 11, "bold"))
        self.arrow.pack(fill="both", expand=True)
        self.bind("<Map>", self.on_geometry)
        self.bind("<Configure>", self.on_geometry)
        self.bind("<ButtonPress-1>", self.start_drag)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<ButtonRelease-1>", self.end_drag)
        self.bind("<MouseWheel>", self.on_scroll)
        self.bind("<Button-4>", lambda _event: self.scroll(-1))
        self.bind("<Button-5>", lambda _event: self.scroll(1))
        self.bind("<Escape>", self.collapse)
        self.apply_profile()
        self.update_idletasks()
        self.show()

    def show(self):
        self.user_visible = True
        self.deiconify()
        self.lift()
        self.update_idletasks()
        if self.position is None or not point_on_screen(self, *self.position):
            x, y = 36, 80
            if self.profile.preset == "Schiffswerte":
                x = max(24, self.winfo_screenwidth() - self.winfo_width() - 48)
            elif self.profile.preset == "Umgebung":
                x = max(24, (self.winfo_screenwidth() - self.winfo_width()) // 2)
                y = max(80, self.winfo_screenheight() - 450)
            self.position = (x, y)
        move_window(self, *self.position)
        self.place_handle()
        self.apply_pointer_mode()

    def hide(self):
        self.user_visible = False
        self.position = (self.winfo_rootx(), self.winfo_rooty())
        self.set_moving(False)
        self.handle.withdraw()
        self.withdraw()

    def on_geometry(self, event):
        if event.widget is self and self.winfo_ismapped():
            self.place_handle()
            if event.type == tk.EventType.Map:
                self.apply_pointer_mode()

    def place_handle(self):
        if self.moving or not self.winfo_ismapped():
            self.handle.withdraw()
            return
        x = self.winfo_rootx() + self.winfo_width() - 32
        y = self.winfo_rooty() + 3
        if self.handle.state() == "withdrawn":
            self.handle.deiconify()
            self.handle.lift()
            self.handle.update_idletasks()
        if (self.handle.winfo_rootx(), self.handle.winfo_rooty()) != (x, y):
            move_window(self.handle, x, y)

    def apply_profile(self):
        opacity = self.profile.opacity / 100
        self.attributes("-alpha", opacity)
        self.handle.attributes("-alpha", opacity)
        self.frame.configure(highlightthickness=2 if self.moving else int(self.profile.border))
        title = "Zum Verschieben ziehen" if self.moving else self.profile.title
        self.heading.configure(text=title, wraplength=self.width - 44)
        if title:
            self.heading.pack(side="left", anchor="w", pady=3)
        else:
            self.heading.pack_forget()

    def apply_pointer_mode(self):
        if self.winfo_ismapped():
            set_click_through(self, not (self.moving or self.expanded))

    def toggle_details(self):
        self.set_expanded(not self.expanded)

    def collapse(self, _event=None):
        self.set_expanded(False)

    def set_expanded(self, value):
        self.expanded = value
        self.arrow.configure(text="▾" if value else "▸")
        if value:
            self.detail.pack(fill="x", padx=4, pady=(3, 4))
        else:
            self.detail.pack_forget()
        self.apply_pointer_mode()

    def set_moving(self, value):
        self.moving = value
        self.drag_origin = None
        if value and self.expanded:
            self.collapse()
        self.configure(cursor="fleur" if value else "")
        self.apply_profile()
        self.apply_pointer_mode()
        self.place_handle()

    def start_drag(self, event):
        if self.moving:
            self.drag_origin = (event.x_root, event.y_root, self.winfo_rootx(), self.winfo_rooty())

    def drag(self, event):
        if self.drag_origin is not None:
            x, y, left, top = self.drag_origin
            move_window(self, left + event.x_root - x, top + event.y_root - y)

    def end_drag(self, _event):
        self.drag_origin = None

    def on_scroll(self, event):
        if event.delta:
            self.scroll(-1 if event.delta > 0 else 1)

    def scroll(self, units):
        if self.expanded:
            self.detail.canvas.yview_scroll(units, "units")

    def render(self, values, members):
        fields = self.profile.fields
        compact = [key for key, mode in fields.items() if mode == COMPACT]
        detail_keys = [*compact, *(key for key, mode in fields.items() if mode == DETAIL)]
        summary = self.entries(compact, values, members, False, self.profile.hide_own_hud, self.profile.hud_fields)
        details = self.entries(detail_keys, values, members, True, self.profile.hide_own_hud, self.profile.hud_fields)
        if not summary and not details:
            self.handle.withdraw()
            self.withdraw()
            return
        if self.user_visible and not self.winfo_ismapped():
            self.deiconify()
            self.apply_pointer_mode()
        if summary:
            if not self.summary.winfo_manager():
                before = self.detail if self.detail.winfo_manager() else None
                self.summary.pack(fill="x", padx=4, pady=(0, 3), before=before)
            self.summary.render(summary)
        else:
            self.summary.render([])
            self.summary.pack_forget()
        if self.expanded:
            self.detail.render(details)
        self.place_handle()

    @staticmethod
    def entries(keys, values, members, details, hide_own_hud=True, hud_fields=HUD_FIELDS):
        from group_room import DisplayRow
        if not members:
            members = [DisplayRow("local", "Du", "", None, True, values)]
        entries = []
        group = set(keys) & ROOM_FIELDS.keys()
        for member in members:
            local = member.own
            available = dict(values if local else member.values)
            if OXYGEN in keys and OXYGEN not in available:
                oxygen = gauge_percent(available.get(OXYGEN_PATH + ".current"), available.get(OXYGEN_PATH + ".max"))
                if oxygen is not None: available[OXYGEN] = f"{oxygen:.0f} %"
            selected = [key for key in keys if not (local and hide_own_hud and key in hud_fields)]
            room_selected = set(selected) & group
            bar = "room.health" in room_selected and member.health is not None
            status = member.status if "room.status" in room_selected else ""
            if room_selected and (bar or status):
                title = member.name if "room.name" in room_selected else ""
                entries.append(((member.id, bar), title, status, bar, member.health))
            for theme, title in THEMES.items():
                theme_keys = [key for key in selected if key not in ROOM_FIELDS and theme_for(key) == theme and present(available.get(key))]
                if theme in ("technical", "haptics") or not theme_keys: continue
                shown = theme_keys if details else theme_keys[:3]
                text = "\n".join(f"{field_label(key)}: {formatted(key, available[key])}" for key in shown)
                if len(shown) < len(theme_keys): text += f"\n+ {len(theme_keys) - len(shown)} weitere · aufklappen"
                heading = f"{member.name} · {title}"
                entries.append(((member.id, theme), heading, text, False, None))
        return entries


class OverlayManager(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=12)
        self.store = OverlayStore()
        self.profiles = self.store.load()
        self.windows = {}
        self.pending = {}
        self.schema_keys = set()
        self.loading = False
        self.hide_hud = tk.BooleanVar(master=self, value=True)
        self.selected = ROOM_OVERLAY if ROOM_OVERLAY in self.profiles else next(iter(self.profiles), None)

        self.preset = tk.StringVar(master=self, value=next(iter(PRESETS)))
        self.caption = tk.StringVar(master=self)
        self.border = tk.BooleanVar(master=self)
        self.opacity = tk.IntVar(master=self)
        self.opacity_label = tk.StringVar(master=self)
        self.search = tk.StringVar(master=self)
        self.notice = tk.StringVar(master=self)

        tools = ttk.Frame(self)
        tools.pack(fill="x", pady=(0, 8))
        ttk.Combobox(tools, textvariable=self.preset, values=tuple(PRESETS), state="readonly", width=24).pack(side="left")
        ttk.Button(tools, text="+ Overlay", command=self.add).pack(side="left", padx=6)

        pane = ttk.Panedwindow(self, orient="horizontal")
        pane.pack(fill="both", expand=True)
        left = ttk.Frame(pane)
        right = ttk.Frame(pane, padding=(8, 0, 0, 0))
        pane.add(left, weight=0)
        pane.add(right, weight=1)
        self.list = ttk.Treeview(left, show="headings", columns=("name",), selectmode="browse")
        self.list.heading("name", text="Overlays")
        self.list.column("name", width=157, minwidth=100)
        self.list.pack(fill="both", expand=True)
        self.list.bind("<<TreeviewSelect>>", self.select)
        self.list.bind("<Delete>", self.remove)
        self.delete_button = ttk.Button(left, text="Overlay entfernen", command=self.remove)
        self.delete_button.pack(fill="x", pady=(6, 0))

        appearance = ttk.Frame(right)
        appearance.pack(fill="x", pady=(0, 5))
        ttk.Label(appearance, text="Beschriftung (optional)").grid(row=0, column=0, sticky="w")
        ttk.Entry(appearance, textvariable=self.caption).grid(row=1, column=0, sticky="ew")
        appearance.columnconfigure(0, weight=1)
        ttk.Checkbutton(appearance, text="Rahmen", variable=self.border,
                        command=self.update_style).grid(row=1, column=1, padx=6)
        ttk.Label(appearance, textvariable=self.opacity_label).grid(row=0, column=2, sticky="w")
        self.scale = ttk.Scale(appearance, from_=20, to=100, orient="horizontal", length=85, command=self.set_opacity)
        self.scale.grid(row=1, column=2)
        self.caption.trace_add("write", lambda *_: self.update_style())
        ttk.Checkbutton(right, text="Eigene, bereits im Spiel-HUD sichtbare Werte ausblenden", variable=self.hide_hud, command=self.update_style).pack(anchor="w")
        ttk.Button(right, text="Sichtbare eigene HUD-Werte festlegen", command=self.configure_hud).pack(anchor="w", pady=(2, 6))

        controls = ttk.Frame(right)
        controls.pack(fill="x", pady=(1, 7))
        self.show_button = ttk.Button(controls, command=self.toggle)
        self.move_button = ttk.Button(controls, command=self.toggle_move)
        for button in (self.show_button, self.move_button):
            button.pack(side="left", padx=(0, 5))
        ttk.Label(right, textvariable=self.notice, wraplength=410).pack(anchor="w")

        searchbar = ttk.Frame(right)
        searchbar.pack(fill="x")
        ttk.Label(searchbar, text="Feld suchen").pack(side="left", padx=(0, 6))
        ttk.Entry(searchbar, textvariable=self.search).pack(side="left", fill="x", expand=True)
        self.search.trace_add("write", lambda *_: self.list_fields())
        field_box = ttk.Frame(right)
        field_box.pack(fill="both", expand=True, pady=4)
        self.fields = ttk.Treeview(field_box, show="tree headings", columns=("field", "mode"), selectmode="browse", height=6)
        self.fields.heading("#0", text="Thema")
        self.fields.column("#0", width=140, minwidth=80)
        self.fields.heading("field", text="Telemetriefeld")
        self.fields.column("field", width=292, minwidth=125)
        self.fields.heading("mode", text="Sichtbar")
        self.fields.column("mode", width=90, minwidth=80, stretch=False)
        self.fields.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(field_box, orient="vertical", command=self.fields.yview)
        scroll.pack(side="right", fill="y")
        self.fields.configure(yscrollcommand=scroll.set)
        self.fields.bind("<Double-1>", self.cycle_mode)
        buttons = ttk.Frame(right)
        buttons.pack(anchor="w")
        for mode in MODES:
            ttk.Button(buttons, text=mode, command=lambda value=mode: self.set_mode(value)).pack(side="left", padx=(0, 5))

        self.refresh_list()
        self.load_profile()

    def configure_hud(self):
        if self.selected not in self.profiles:
            return
        window = tk.Toplevel(self)
        window.title("Eigene HUD-Anzeigen abgleichen")
        window.geometry("640x620")
        ttk.Label(window, text="Markiere die Werte, die dein Spiel-HUD bereits zeigt. Der Helfer erkennt den HUD-Inhalt nicht automatisch.", wraplength=590).pack(padx=12, pady=10)
        profile = self.profiles[self.selected]
        def changed(keys):
            profile.hud_fields = sorted(keys)
            self.queue_save(profile)
        FieldPicker(window, self.schema_keys | set(ROOM_FIELDS) | {OXYGEN}, profile.hud_fields, changed).pack(fill="both", expand=True, padx=12, pady=10)

    def set_catalog(self, fields):
        self.schema_keys = set(fields)
        for profile in self.profiles.values():
            before = (profile.fields.copy(), profile.content_version)
            profile.apply_catalog(self.schema_keys)
            if before != (profile.fields, profile.content_version):
                self.queue_save(profile)
        self.list_fields()

    def refresh_list(self):
        for key, profile in self.profiles.items():
            name = profile.title or profile.preset
            if self.list.exists(key):
                self.list.item(key, values=(name,))
            else:
                self.list.insert("", "end", iid=key, values=(name,))
        if self.selected in self.profiles:
            self.list.selection_set(self.selected)

    def select(self, _event=None):
        selection = self.list.selection()
        if selection and selection[0] != self.selected:
            self.selected = selection[0]
            self.load_profile()

    def load_profile(self):
        self.loading = True
        if self.selected not in self.profiles:
            self.caption.set("")
            self.loading = False
            self.list_fields()
            self.controls()
            return
        profile = self.profiles[self.selected]
        self.caption.set(profile.title)
        self.border.set(profile.border)
        self.hide_hud.set(profile.hide_own_hud)
        self.opacity.set(profile.opacity)
        self.scale.set(profile.opacity)
        self.opacity_label.set(f"Deckkraft {profile.opacity} %")
        self.loading = False
        self.list_fields()
        self.controls()

    def add(self):
        canonical = ROOM_OVERLAY if self.preset.get() == next(iter(PRESETS)) and ROOM_OVERLAY not in self.profiles else None
        profile = OverlayProfile.from_preset(self.preset.get(), canonical)
        profile.apply_catalog(self.schema_keys)
        self.profiles[profile.id] = profile
        self.selected = profile.id
        self.refresh_list()
        self.load_profile()
        self.queue_save(profile)

    def remove(self, _event=None):
        selection = self.list.selection()
        key = selection[0] if selection else self.selected
        if key not in self.profiles:
            return
        try:
            self.store.delete(key)
        except OSError:
            self.notice.set("Overlay konnte nicht aus den Einstellungen entfernt werden.")
            return
        if key in self.pending:
            self.after_cancel(self.pending.pop(key))
        if key in self.windows:
            self.windows.pop(key).destroy()
        del self.profiles[key]
        self.list.delete(key)
        self.selected = next(iter(self.profiles), None)
        self.refresh_list()
        self.load_profile()

    def set_opacity(self, value):
        self.opacity.set(round(float(value)))
        self.update_style()

    def update_style(self):
        if self.loading or self.selected not in self.profiles:
            return
        profile = self.profiles[self.selected]
        profile.title = self.caption.get()[:80]
        profile.border = self.border.get()
        profile.hide_own_hud = self.hide_hud.get()
        profile.opacity = self.opacity.get()
        self.opacity_label.set(f"Deckkraft {profile.opacity} %")
        self.refresh_list()
        window = self.windows.get(profile.id)
        if window is not None:
            window.apply_profile()
        self.queue_save(profile)

    def list_fields(self):
        previous = self.fields.selection()
        self.fields.delete(*self.fields.get_children())
        if self.selected not in self.profiles:
            return
        profile = self.profiles[self.selected]
        keys = sorted(preset_fields(profile.preset, self.schema_keys))
        token = self.search.get().casefold().strip()
        for theme, title in THEMES.items():
            matching = [key for key in keys if theme_for(key) == theme and theme not in ("technical", "haptics")
                        and token in f"{field_label(key)} {title} {key}".casefold()]
            if not matching: continue
            parent = "theme:" + theme
            self.fields.insert("", "end", iid=parent, text=title, open=True)
            for key in matching:
                self.fields.insert(parent, "end", iid=key, values=(field_label(key), profile.fields.get(key, HIDDEN)))
        if previous and self.fields.exists(previous[0]):
            self.fields.selection_set(previous[0])
            self.fields.see(previous[0])

    def cycle_mode(self, event):
        key = self.fields.identify_row(event.y)
        if key and self.selected in self.profiles:
            self.fields.selection_set(key)
            mode = self.profiles[self.selected].fields.get(key, HIDDEN)
            self.set_mode(MODES[(MODES.index(mode) + 1) % len(MODES)])

    def set_mode(self, mode):
        selected = self.fields.selection()
        if not selected or self.selected not in self.profiles:
            return
        profile = self.profiles[self.selected]
        field = selected[0]
        keys = self.fields.get_children(field) if field.startswith("theme:") else [field]
        for key in keys:
            if mode == HIDDEN:
                profile.fields.pop(key, None)
                if key not in profile.disabled_fields: profile.disabled_fields.append(key)
            else:
                profile.fields[key] = mode
                if key in profile.disabled_fields: profile.disabled_fields.remove(key)
            self.fields.set(key, "mode", mode)
        self.queue_save(profile)

    def visible(self, profile_id):
        window = self.windows.get(profile_id)
        if window is not None and window.user_visible:
            return window
        return None

    def toggle(self, profile_id=None):
        key = profile_id or self.selected
        if key == ROOM_OVERLAY and key not in self.profiles:
            self.profiles[key] = OverlayProfile.from_preset(next(iter(PRESETS)), ROOM_OVERLAY)
            self.profiles[key].apply_catalog(self.schema_keys)
            self.selected = key
            self.refresh_list()
            self.load_profile()
            self.queue_save(self.profiles[key])
        if key not in self.profiles:
            return
        window = self.windows.get(key)
        if window is None:
            self.windows[key] = TelemetryOverlay(self, self.profiles[key])
        elif self.visible(key) is not None:
            window.hide()
        else:
            window.show()
        self.controls()

    def toggle_move(self, profile_id=None):
        window = self.visible(profile_id or self.selected)
        if window is not None:
            if window.moving:
                position = (window.winfo_rootx(), window.winfo_rooty())
                window.profile.position = window.position = position
                self.queue_save(window.profile)
            window.set_moving(not window.moving)
        self.controls()

    def controls(self):
        current = self.visible(self.selected)
        selected = self.selected in self.profiles
        self.show_button.state(["!disabled" if selected else "disabled"])
        self.show_button.configure(text="Ausblenden" if current else "Einblenden")
        self.move_button.state(["!disabled" if current else "disabled"])
        self.move_button.configure(text="Position bestätigen" if current and current.moving else "Overlay verschieben")
        self.delete_button.state(["!disabled" if selected else "disabled"])
        if not selected:
            self.notice.set("Kein Overlay ausgewählt. Mit + Overlay eine Vorlage hinzufügen.")
        elif self.notice.get().startswith("Kein Overlay ausgewählt"):
            self.notice.set("")

    def active_game_fields(self):
        return game_fields(key for uid, profile in self.profiles.items()
                           if self.visible(uid) is not None for key in profile.fields)

    def render(self, values, members):
        if OXYGEN not in values:
            oxygen = gauge_percent(values.get(f"{OXYGEN_PATH}.current"), values.get(f"{OXYGEN_PATH}.max"))
            if oxygen is not None:
                values[OXYGEN] = f"{oxygen:.0f} %"
        for profile_id in self.windows:
            window = self.visible(profile_id)
            if window is not None:
                window.render(values, members)

    def queue_save(self, profile):
        key = profile.id
        if key in self.pending:
            self.after_cancel(self.pending[key])
        self.pending[key] = self.after(250, lambda: self.save(key))

    def save(self, key):
        self.pending.pop(key, None)
        try:
            self.store.save(self.profiles[key])
        except OSError:
            self.notice.set("Overlay-Einstellungen konnten nicht gespeichert werden.")

    def close(self):
        for key, task in list(self.pending.items()):
            self.after_cancel(task)
            self.save(key)

