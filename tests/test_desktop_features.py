"""Exercise the actual Tk windows under Windows or an available X display."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.name == "nt" or os.environ.get("DISPLAY"), "Desktop-Anzeige benötigt")
class DesktopFeaturesTest(unittest.TestCase):
    def test_all_fields_default_on_and_saved_sharing_choices_are_preserved(self):
        import tkinter as tk
        from group_helper import GroupHelper
        from telemetry import load_response_type
        from telemetry_fields import theme_for
        response = load_response_type()
        for saved in (None, [], ["room.health"]):
            with self.subTest(saved=saved), TemporaryDirectory() as work, patch(
                "overlay_settings.config_directory", return_value=Path(work)/"overlays"
            ), patch("group_helper.CredentialStore") as credentials:
                from preferences import Preferences
                if saved is not None:
                    Preferences().set("shared_fields", saved)
                credentials.return_value.load.return_value = None
                root = tk.Tk()
                app = GroupHelper(root, response)
                try:
                    self.assertEqual(app.enabled, set(app.fields))
                    expected = ({key for key in app.fields if theme_for(key) != "haptics"}
                                | {"room.health", "room.status"}) if saved is None else set(saved)
                    self.assertEqual(app.shared_fields, expected)
                    self.assertEqual(app.sharing_picker.selected, expected)
                    for theme in app.tree.get_children():
                        self.assertEqual(app.tree.item(theme, "image"), (str(app.checkbox_images[True]),))
                    self.assertFalse(app.query.get())
                    self.assertFalse(app.group.send.get())
                finally:
                    app.close()

    def test_setup_start_stop_dynamic_overlay_and_independent_monitors(self):
        import tkinter as tk
        from group_helper import GroupHelper
        from telemetry import load_response_type
        response = load_response_type()
        root = tk.Tk()
        failures = []
        root.report_callback_exception = lambda _a, value, _c: failures.append(value)
        with TemporaryDirectory() as work, patch("overlay_settings.config_directory", return_value=Path(work)/"overlays"), patch(
            "group_helper.CredentialStore"
        ) as credentials, patch("group_helper.TelemetryReader") as reader, patch("group_helper.check_releases") as releases:
            from version_check import ReleaseResult
            releases.return_value = ReleaseResult("Test ohne Netz")
            credentials.return_value.load.return_value = None
            app = GroupHelper(root, response)
            def pump(predicate):
                until = monotonic() + 4
                while monotonic() < until:
                    root.update()
                    if predicate(): return
                    sleep(0.02)
                self.fail("Desktopzustand nicht erreicht")
            try:
                self.assertIn("Teilen pausiert", app.group.sharing_status.get())
                self.assertEqual(app.group.open_button.cget("text"), "Raum erstellen")
                self.assertFalse(hasattr(app.group, "local_button"))
                self.assertEqual(app.group.status.get(), "Raum erstellen oder einem Raum beitreten.")
                with patch("group_room.RoomSession") as session:
                    from room import RoomState
                    waiting = "Warte auf Cloudflare-Raumadresse … Wartezeit: 5:00."
                    session.return_value.snapshot.return_value = RoomState(message=waiting)
                    app.group.open_button.invoke()
                    self.assertTrue(session.call_args.kwargs["internet"])
                    self.assertIn("Cloudflare", app.group.status.get())
                    self.assertEqual(app.group.leave_button.cget("text"), "Raumaufbau abbrechen")
                    app.group.refresh(None, None, False)
                    self.assertEqual(app.group.status.get(), waiting)
                    self.assertFalse(app.group.connected)
                    self.assertTrue(app.group.copy_button.instate(["disabled"]))
                    app.group.leave_button.invoke()
                    session.return_value.close.assert_called_once()
                    self.assertEqual(app.group.status.get(), "Raumaufbau abgebrochen.")
                    self.assertIsNone(app.group.session)
                    self.assertTrue(app.group.open_button.instate(["!disabled"]))

                    app.group.open_button.invoke()
                    session.return_value.snapshot.return_value = RoomState(code=f"NET.harbor-team-demo.{'A' * 32}")
                    app.group.refresh(None, None, False)
                    self.assertTrue(app.group.connected)
                    self.assertEqual(app.group.leave_button.cget("text"), "Raum verlassen")
                    self.assertTrue(app.group.copy_button.instate(["!disabled"]))
                    app.group.leave()
                app.group.start_sharing_button.invoke()
                self.assertTrue(app.group.send.get())
                self.assertIn("Raumverbindung", app.group.sharing_status.get())
                self.assertTrue(app.group.start_sharing_button.instate(["disabled"]))
                app.group.pause_receiving_button.invoke()
                self.assertFalse(app.group.receive.get())
                self.assertTrue(app.group.send.get())
                self.assertIn("Empfang pausiert", app.group.receiving_status.get())
                app.group.pause_sharing_button.invoke()
                self.assertFalse(app.group.send.get())
                app.group.start_receiving_button.invoke()
                self.assertTrue(app.group.receive.get())
                self.assertFalse(app.group.send.get())
                root.geometry("650x800")
                pump(lambda: app.group.transfer_columns == 1)
                root.geometry("1060x800")
                pump(lambda: app.group.transfer_columns == 2)
                app.start_telemetry()
                self.assertFalse(app.query.get())
                self.assertTrue(app.setup_window.winfo_exists())
                app.setup_window.phrase.set("unit-test-only")
                app.setup_window.submit()
                pump(lambda: app.reader is not None)
                self.assertEqual(reader.call_args.args[2], "unit-test-only")
                credentials.return_value.save.assert_not_called()
                app.group.open_display()
                app.group.open_technical()
                self.assertIsNot(app.group.monitor, app.group.technical_monitor)
                self.assertTrue(all(k.startswith(("game.", "header.")) for k in app.group.technical_monitor.available))
                self.assertFalse(any(k.startswith(("game.", "header.")) for k in app.group.monitor.available))
                monitor = app.group.monitor
                monitor.view_tabs.select(monitor.control_page)
                balance = "actor.state.uec_balance"
                pump(lambda: balance in app.overlay_fields)
                app.overlays.preset.set("Schiff und Systeme")
                app.overlays.add()
                app.overlays.toggle()
                overlay = app.overlays.visible(app.overlays.selected)
                overlay.profile.hide_own_hud = False
                pump(lambda: "vehicle.state.name" in app.overlay_fields)
                frame = response()
                frame.actor.vitals.health.current = 80
                frame.actor.vitals.health.max = 100
                frame.vehicle.state.name = "Testschiff"
                frame.vehicle.state.health = 0
                frame.vehicle.state.power.engines = False
                frame.game.debug.fps = 60
                frame.actor.state.uec_balance = 1234
                publish = reader.call_args.args[1]
                publish("Stream verbunden", frame)
                pump(lambda: any("0 %" in tile[2].cget("text") and "Nein" in tile[2].cget("text")
                                 for tile in overlay.summary.tiles.values()))
                self.assertTrue(overlay.winfo_ismapped())
                self.assertFalse(app.group.monitor.rows)  # Strategy uses room data, not unshared local values.
                self.assertTrue(app.group.technical_monitor.rows)
                pump(lambda: monitor.control_view.tree.exists("local:" + balance) and
                     monitor.control_view.tree.set("local:" + balance, "status") == "Vorhanden")
                monitor.control_view.search.set("Kontostand")
                self.assertEqual(len(monitor.control_view.tree.get_children()), 1)
                monitor.view_tabs.select(monitor.cards_page)
                root.update()
                self.assertNotIn(balance, monitor.requested_fields())
                app.stop_telemetry()
                pump(lambda: not overlay.winfo_ismapped())
                self.assertIs(app.overlays.visible(app.overlays.selected), overlay)
                self.assertFalse(app.query.get())
                self.assertFalse(failures)
                app.check_version_once()
                pump(lambda: releases.call_count == 1)
                app.check_version_once()
                self.assertEqual(releases.call_count, 1)
            finally: app.close()


if __name__ == "__main__": unittest.main()
