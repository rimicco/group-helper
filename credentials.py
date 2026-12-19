"""Local-only screenshot recognition and operating-system credential storage."""

import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

SERVICE = "Telemetrie Helfer"
ACCOUNT = "Star Citizen Telemetry"


class CredentialError(Exception):
    pass


def validate_passphrase(value):
    value = value.strip()
    if not value or len(value) > 128 or any(not 32 <= ord(c) <= 126 for c in value):
        raise CredentialError("Bitte die Telemetrie-Passphrase aus dem Spielmenü einfügen (1–128 ASCII-Zeichen).")
    return value


class CredentialStore:
    def __init__(self, backend=None):
        self.backend = backend

    def _backend(self):
        if self.backend is None:
            try:
                import keyring
                backend = keyring.get_keyring()
                module = type(backend).__module__
                if not any(name in module for name in (".Windows", ".macOS", ".SecretService", ".kwallet")):
                    raise CredentialError("Kein geschützter Betriebssystem-Speicher verfügbar. Bitte nur für diese Sitzung verwenden.")
                self.backend = backend
            except CredentialError: raise
            except Exception:
                raise CredentialError("Der geschützte Passwortspeicher ist nicht verfügbar.") from None
        return self.backend

    def load(self):
        try: return self._backend().get_password(SERVICE, ACCOUNT)
        except CredentialError: raise
        except Exception: raise CredentialError("Gespeicherte Passphrase konnte nicht gelesen werden.") from None

    def save(self, value):
        value = validate_passphrase(value)
        try: self._backend().set_password(SERVICE, ACCOUNT, value)
        except CredentialError: raise
        except Exception: raise CredentialError("Passphrase konnte nicht geschützt gespeichert werden.") from None

    def delete(self):
        try:
            backend = self._backend()
            if backend.get_password(SERVICE, ACCOUNT) is not None:
                backend.delete_password(SERVICE, ACCOUNT)
        except CredentialError: raise
        except Exception: raise CredentialError("Gespeicherte Passphrase konnte nicht entfernt werden.") from None


def extract_passphrase(text):
    # Never guess O/0 or I/l. The user must review the candidate before applying it.
    lines = text.splitlines()
    candidates = []
    for index, line in enumerate(lines):
        if "passphrase" in line.casefold(): candidates.extend([line, *lines[index + 1:index + 3]])
    candidates.extend(lines)
    for line in candidates:
        match = re.search(r"\b[A-Za-z0-9]+(?:\s*[-–—]\s*[A-Za-z0-9]+){2,}\b", line)
        if match:
            return validate_passphrase(re.sub(r"\s*[-–—]\s*", "-", match.group()))
    raise CredentialError("Keine eindeutige Passphrase erkannt. Bitte den Bildausschnitt verkleinern oder den Text manuell eingeben.")


def recognize_image(image):
    """No uploads. The private temporary PNG is removed even if recognition fails."""
    if image.width * image.height > 32_000_000:
        raise CredentialError("Das Bild ist zu groß. Bitte nur den Bereich mit der Passphrase verwenden.")
    with TemporaryDirectory(prefix="telemetrie-ocr-") as temporary:
        path = Path(temporary) / "input.png"
        prepared = image.convert("RGB")
        prepared.thumbnail((2500, 2500))
        prepared.save(path)
        prepared.close()
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        if sys.platform == "win32":
            script = Path(__file__).with_name("windows_ocr.ps1")
            command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script), "-ImagePath", str(path)]
        elif shutil.which("tesseract"):
            command = ["tesseract", str(path), "stdout", "--psm", "6"]
        else:
            raise CredentialError("Lokale Texterkennung fehlt. Unter Linux bitte Tesseract installieren oder die Passphrase eingeben.")
        try:
            result = subprocess.run(command, capture_output=True, timeout=30, creationflags=flags)
            if result.returncode:
                raise CredentialError("Lokale Texterkennung fehlgeschlagen. Unter Windows muss ein OCR-Sprachpaket installiert sein.")
            return extract_passphrase(result.stdout.decode("utf-8-sig", errors="replace"))
        except (OSError, subprocess.TimeoutExpired):
            raise CredentialError("Lokale Texterkennung konnte nicht abgeschlossen werden.") from None


def open_image(path):
    from PIL import Image
    with Image.open(path) as image:
        if image.width * image.height > 32_000_000: raise CredentialError("Bitte einen kleineren Bildausschnitt auswählen.")
        image.load()
        return image.copy()
