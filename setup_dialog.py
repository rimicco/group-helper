"""Guided setup without coupling spectator access to local game credentials."""

from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from credentials import CredentialError, open_image, recognize_image, validate_passphrase


class SetupDialog(tk.Toplevel):
    def __init__(self, parent, phrase, remembered, apply):
        super().__init__(parent)
        self.title("Star Citizen · Telemetrie einrichten")
        self.geometry("740x560")
        self.minsize(630, 520)
        self.transient(parent)
        self.apply = apply
        self.jobs = Queue()
        self.busy = False
        self.phrase = tk.StringVar(master=self, value=phrase)
        self.remember = tk.BooleanVar(master=self, value=remembered)
        self.reveal = tk.BooleanVar(master=self, value=False)
        self.notice = tk.StringVar(master=self)
        body = ttk.Frame(self, padding=20)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Eigene Spieldaten verbinden", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        instructions = (
            "1  Star Citizen öffnen → Options → Comms, FOIP, VR & Head Tracking\n\n"
            "2  Game Telemetry auf Yes setzen. Für Leistungs-, Netzwerk- und\n"
            "    Serverdaten zusätzlich Game Telemetry Debug Info auf Yes setzen.\n"
            "    Game Telemetry Actions wird für den Datenabruf nicht benötigt.\n\n"
            "3  Game Telemetry Passphrase im selben Menü kopieren und unten\n"
            "    einfügen. Nach Regenerate die neue Passphrase hier hinterlegen."
        )
        ttk.Label(body, text=instructions, justify="left", wraplength=670).pack(anchor="w", pady=12)
        ttk.Label(body, text="Telemetrie-Passphrase").pack(anchor="w")
        self.entry = ttk.Entry(body, textvariable=self.phrase, show="•", font=("Segoe UI", 13))
        self.entry.pack(fill="x", pady=(3, 5))
        self.entry.bind("<Control-v>", self.paste)
        ttk.Checkbutton(body, text="Zur Kontrolle anzeigen", variable=self.reveal,
                        command=lambda: self.entry.configure(show="" if self.reveal.get() else "•")).pack(anchor="w")
        images = ttk.Frame(body)
        images.pack(fill="x", pady=8)
        ttk.Button(images, text="Screenshot einfügen (Strg+V)", command=self.clipboard_image).pack(side="left", padx=(0, 6))
        ttk.Button(images, text="Bilddatei auswählen", command=self.file_image).pack(side="left")
        ttk.Radiobutton(body, text="Nur für diese Sitzung · bei jedem Start erneut eingeben", variable=self.remember, value=False).pack(anchor="w")
        ttk.Radiobutton(body, text="Auf diesem PC geschützt merken", variable=self.remember, value=True).pack(anchor="w")
        ttk.Label(body, text="Bilder werden nur lokal ausgewertet und anschließend verworfen.", wraplength=650).pack(anchor="w", pady=(6, 0))
        ttk.Label(body, textvariable=self.notice, wraplength=650).pack(anchor="w", pady=6)
        buttons = ttk.Frame(body)
        buttons.pack(side="bottom", fill="x", pady=8)
        ttk.Button(buttons, text="Übernehmen", command=self.submit).pack(side="right")
        ttk.Button(buttons, text="Abbrechen", command=self.destroy).pack(side="right", padx=6)
        ttk.Button(buttons, text="Gespeicherte Passphrase löschen", command=self.forget).pack(side="left")
        self.poll_task = self.after(100, self.poll)
        self.entry.focus_set()

    def destroy(self):
        if hasattr(self, "poll_task"): self.after_cancel(self.poll_task)
        self.phrase.set("")
        super().destroy()

    def submit(self):
        if self.busy: return
        try:
            phrase = validate_passphrase(self.phrase.get())
            self.apply(phrase, self.remember.get())
        except CredentialError as error:
            self.notice.set(str(error))
            return
        self.destroy()

    def forget(self):
        try: self.apply("", False)
        except CredentialError as error:
            self.notice.set(str(error)); return
        self.phrase.set("")
        self.remember.set(False)
        self.notice.set("Gespeicherte Passphrase gelöscht.")

    def paste(self, _event=None):
        try:
            text = self.clipboard_get()
            if text: return None  # The entry performs a normal text paste.
        except tk.TclError: pass
        self.clipboard_image()
        return "break"

    def clipboard_image(self):
        if self.busy: return
        try:
            from PIL import Image, ImageGrab
            data = ImageGrab.grabclipboard()
            if isinstance(data, list) and data: data = open_image(data[0])
            if not isinstance(data, Image.Image): raise CredentialError("Bitte zuerst einen Screenshot in die Zwischenablage kopieren.")
            self.recognize(data)
        except (OSError, ImportError, CredentialError) as error:
            self.notice.set(str(error) if isinstance(error, CredentialError) else "Screenshot konnte nicht aus der Zwischenablage gelesen werden.")

    def file_image(self):
        if self.busy: return
        path = filedialog.askopenfilename(parent=self, filetypes=[("Bilder", "*.png *.jpg *.jpeg *.bmp *.webp")])
        if not path: return
        try: self.recognize(open_image(path))
        except (OSError, ValueError, CredentialError): self.notice.set("Bild konnte nicht geöffnet werden. Bitte einen Screenshot auswählen.")

    def recognize(self, image):
        self.busy = True
        self.notice.set("Passphrase wird lokal erkannt …")
        def run():
            try: self.jobs.put((recognize_image(image), None))
            except CredentialError as error: self.jobs.put((None, str(error)))
            finally: image.close()
        Thread(target=run, daemon=True).start()

    def poll(self):
        try:
            value, error = self.jobs.get_nowait()
            self.busy = False
            if error: self.notice.set(error)
            else:
                self.phrase.set(value)
                self.reveal.set(True)
                self.entry.configure(show="")
                self.notice.set("Erkannt. Bitte Zeichen prüfen und mit Übernehmen bestätigen.")
        except Empty: pass
        self.poll_task = self.after(100, self.poll)
