"""Platform checks exercised by the private Windows release workflow."""
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
from uuid import uuid4


@unittest.skipUnless(os.name == "nt", "Windows-Integration")
class WindowsIntegrationTest(unittest.TestCase):
    def test_native_credential_store_round_trip(self):
        from credentials import CredentialStore
        with patch("credentials.SERVICE", "Telemetrie Helfer Tests"), patch("credentials.ACCOUNT", uuid4().hex):
            store = CredentialStore()
            try:
                store.save("unit-test-only")
                self.assertEqual(CredentialStore().load(), "unit-test-only")
            finally: store.delete()
            self.assertIsNone(CredentialStore().load())

    def test_windows_ocr_script_parses(self):
        script = Path(__file__).resolve().parents[1] / "windows_ocr.ps1"
        quoted = str(script).replace("'", "''")
        command = "$tokens=$null; $errors=$null; $null=[System.Management.Automation.Language.Parser]::ParseFile('" + quoted + "',[ref]$tokens,[ref]$errors); if($errors.Count){ exit 1 }"
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, "Windows-OCR-Skript enthält einen Syntaxfehler")

    def test_native_windows_ocr_when_language_pack_is_available(self):
        from PIL import Image, ImageDraw, ImageFont
        from credentials import recognize_image
        probe = "try { $null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]; if([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages.Count -gt 0){exit 0}; exit 2 } catch {exit 2}"
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", probe], capture_output=True, timeout=20)
        if result.returncode == 2: self.skipTest("Runner hat kein Windows-OCR-Sprachpaket")
        self.assertEqual(result.returncode, 0)
        image = Image.new("RGB", (800, 120), "white")
        font = ImageFont.truetype(str(Path(os.environ["WINDIR"]) / "Fonts" / "consola.ttf"), 36)
        ImageDraw.Draw(image).text((20, 32), "unit-test-only", fill="black", font=font)
        self.assertEqual(recognize_image(image), "unit-test-only")


if __name__ == "__main__": unittest.main()
