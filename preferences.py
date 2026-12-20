"""Non-secret display/sharing preferences, stored independently of credentials."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import overlay_settings


class Preferences:
    def __init__(self, path=None):
        self.path = Path(path) if path else overlay_settings.config_directory().parent / "preferences.json"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.data = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self.data = {}

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        try:
            latest = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(latest, dict): latest = {}
        except (OSError, ValueError):
            latest = self.data.copy()
        latest[key] = value
        self.data = latest
        self.path.parent.mkdir(parents=True, exist_ok=True)
        path = None
        try:
            with NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent, delete=False) as file:
                path = Path(file.name)
                json.dump(self.data, file, ensure_ascii=False, indent=2)
            os.replace(path, self.path)
        finally:
            if path is not None: path.unlink(missing_ok=True)
