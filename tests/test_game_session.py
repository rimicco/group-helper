from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from game_session import GameSession, LOG_SECTION_BYTES, inspect_game_session, service_port, windows_process_image


class GameSessionTest(unittest.TestCase):
    def test_detects_the_channel_and_startup_port_after_a_long_session(self):
        with TemporaryDirectory() as directory:
            channel = Path(directory) / "PTU"
            executable = channel / "Bin64" / "StarCitizen.exe"
            executable.parent.mkdir(parents=True)
            log = channel / "Game.log"
            log.write_bytes(b"<GameTelemetry> Local services server is running on 127.0.0.1:12942\n"
                            + b"log message\n" * LOG_SECTION_BYTES)
            with patch("game_session.sys", SimpleNamespace(platform="win32")), patch(
                "game_session.windows_process_image", return_value=executable
            ):
                self.assertEqual(inspect_game_session(), GameSession(True, "PTU", True, 12942))
                with log.open("ab") as output:
                    output.write(b"<GameTelemetry> Local services server is running on 127.0.0.1:12943\n")
                self.assertEqual(inspect_game_session(), GameSession(True, "PTU", True, 12943))
                log.write_bytes(b"Branch: sc-alpha-5.0\n")
                self.assertEqual(inspect_game_session(), GameSession(True, "PTU", True))

    def test_rejects_remote_hosts_and_invalid_ports(self):
        for address in (b"10.0.0.1:2942", b"127.0.0.1:2942.net", b"127.0.0.1:0", b"127.0.0.1:65536"):
            self.assertIsNone(service_port(b"<GameTelemetry> Local services server is running on " + address + b"\n"))

    @unittest.skipUnless(sys.platform == "win32", "Windows-Prozesspfad")
    def test_reads_a_running_executable_path(self):
        name = Path(sys.executable).name
        executable = windows_process_image(name)
        self.assertIsInstance(executable, Path)
        self.assertEqual(executable.name.casefold(), name.casefold())
