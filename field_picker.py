"""The same themed field controls for sharing and receiving views."""

import tkinter as tk
from tkinter import ttk
from telemetry_fields import THEMES, field_label, theme_for


class FieldPicker(ttk.Frame):
    def __init__(self, parent, keys, selected=(), changed=lambda _keys: None, *, show_technical=True):
        super().__init__(parent)
        self.keys = set(keys)
        self.selected = set(selected) & self.keys
        self.changed = changed
        searchbar = ttk.Frame(self)
        searchbar.pack(fill="x", pady=(0, 5))
        ttk.Label(searchbar, text="Felder suchen").pack(side="left", padx=(0, 8))
        self.search = tk.StringVar(master=self)
        ttk.Entry(searchbar, textvariable=self.search).pack(side="left", fill="x", expand=True)
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(body, show="tree", selectmode="browse", height=12)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<ButtonRelease-1>", self.click)
        self.tree.bind("<space>", lambda _event: self.toggle(self.tree.focus()))
        self.search.trace_add("write", lambda *_: self.populate())
        self.populate()

    def populate(self):
        opened = {key for key in self.tree.get_children() if self.tree.item(key, "open")}
        self.tree.delete(*self.tree.get_children())
        token = self.search.get().strip().casefold()
        for theme, title in THEMES.items():
            keys = sorted((key for key in self.keys if theme_for(key) == theme), key=field_label)
            visible = [key for key in keys if token in (field_label(key) + " " + title).casefold()]
            if not visible: continue
            checked = sum(key in self.selected for key in keys)
            mark = "☑" if checked == len(keys) else "◩" if checked else "☐"
            self.tree.insert("", "end", iid="theme:" + theme, text=f"{mark}  {title}", open=bool(token) or theme in ("vitals",) or "theme:" + theme in opened)
            for key in visible:
                self.tree.insert("theme:" + theme, "end", iid=key, text=("☑  " if key in self.selected else "☐  ") + field_label(key))

    def click(self, event):
        if self.tree.identify_element(event.x, event.y).endswith("indicator"): return
        self.toggle(self.tree.identify_row(event.y))

    def toggle(self, key):
        if key.startswith("theme:"):
            theme = key.removeprefix("theme:")
            keys = {k for k in self.keys if theme_for(k) == theme}
        elif key in self.keys: keys = {key}
        else: return
        if keys <= self.selected: self.selected -= keys
        else: self.selected |= keys
        self.populate()
        self.changed(self.selected.copy())
