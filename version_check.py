"""One bounded, anonymous release query per application start; never install code."""

from dataclasses import dataclass
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

APP_VERSION = "0.2.0-preview.2"
REPOSITORY = "rimicco/group-helper"
RELEASES_URL = f"https://github.com/{REPOSITORY}/releases"


def version_key(text):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|preview|rc)\.(\d+))?(?:\+[\w.-]+)?", text)
    if not match: return None
    major, minor, patch, stage, number = match.groups()
    return (int(major), int(minor), int(patch), 4 if stage is None else {"alpha": 0, "beta": 1, "preview": 2, "rc": 3}[stage], int(number or 0))


@dataclass(frozen=True)
class ReleaseResult:
    message: str
    version: str = ""
    url: str = ""


def newer_release(releases, current=APP_VERSION, include_previews=None):
    installed = version_key(current)
    if installed is None: return ReleaseResult("Installierte Versionsnummer unbekannt.")
    include_previews = "-" in current if include_previews is None else include_previews
    choices = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft"): continue
        version = release.get("tag_name", "")
        key = version_key(version) if isinstance(version, str) else None
        if key is None or (not include_previews and (release.get("prerelease") or "-" in version)): continue
        if key > installed:
            choices.append((key, version))
    if not choices: return ReleaseResult(f"Version {current} · aktuell im gewählten Kanal")
    _, version = max(choices)
    return ReleaseResult(f"Neue Version verfügbar: {version}", version, f"{RELEASES_URL}/tag/{version}")


def check_releases(include_previews=None, opener=urlopen):
    request = Request(f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=100",
                      headers={"Accept": "application/vnd.github+json", "User-Agent": "Telemetrie-Helfer/" + APP_VERSION})
    try:
        with opener(request, timeout=4) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000: raise ValueError
        releases = json.loads(raw)
        if not isinstance(releases, list): raise ValueError
        return newer_release(releases, include_previews=include_previews)
    except HTTPError as error:
        if error.code == 404:
            return ReleaseResult("Versionsprüfung nicht öffentlich erreichbar · Repository derzeit privat")
        return ReleaseResult("Versionsprüfung derzeit nicht verfügbar")
    except (OSError, URLError, ValueError, TimeoutError):
        return ReleaseResult("Versionsprüfung ohne Verbindung · Helfer ist weiterhin nutzbar")
