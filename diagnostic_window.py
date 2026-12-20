"""Scrollable, selectable telemetry diagnostics without a nested modal event loop."""

import tkinter as tk
from tkinter import ttk


def show_report(parent, report):
    window = tk.Toplevel(parent)
    window.title("Telemetrietest · Verbindung und Messwerte")
    window.geometry("850x690")
    window.minsize(500, 350)
    frame = ttk.Frame(window, padding=14)
    frame.pack(fill="both", expand=True)
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    text = tk.Text(frame, wrap="word", font=("Segoe UI", 11), padx=12, pady=10, relief="flat")
    text.grid(row=0, column=0, sticky="nsew")
    scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    scroll.grid(row=0, column=1, sticky="ns")
    text.configure(yscrollcommand=scroll.set)
    text.insert("1.0", report)
    text.tag_configure("result", foreground="#167248" if report.startswith("Stream empfangen") else "#9b650b", font=("Segoe UI", 13, "bold"))
    text.tag_add("result", "1.0", "1.end")
    text.configure(state="disabled")
    actions = ttk.Frame(frame)
    actions.grid(row=1, column=0, sticky="ew", pady=(12, 0))
    def copy():
        window.clipboard_clear()
        window.clipboard_append(report)
    ttk.Button(actions, text="Bericht kopieren", command=copy).pack(side="left")
    ttk.Button(actions, text="Schließen", command=window.destroy).pack(side="right")
    return window
