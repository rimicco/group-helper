import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest.mock import patch

from group_room import DisplayRow
from overlay_settings import ROOM_OVERLAY, OverlayProfile, OverlayStore
from telemetry_control import control_records


class ControlDataTest(unittest.TestCase):
    def test_control_lists_missing_fields_without_claiming_unshared_peer_values(self):
        speed = "vehicle.state.flight.instruments.speed"
        power = "vehicle.state.power.engines"
        balance = "actor.state.uec_balance"
        own = DisplayRow("me", "Du", "Lokale Abfrage aus", None, True, {power: False})
        peer = DisplayRow("peer", "Team", "Wartet auf Spieldaten", 0, False, {speed: 0})
        fields = {speed, power, balance, "room.health", "room.status"}
        records = {r[0]: r for r in control_records([own, peer], fields)}
        self.assertEqual(len(records), 10)
        self.assertEqual(records["me:" + power][4:6], ("Nein", "Vorhanden"))
        self.assertEqual(records["peer:" + speed][4:6], ("0 m/s", "Vorhanden"))
        self.assertEqual(records["peer:room.health"][4:6], ("0.0 %", "Vorhanden"))
        self.assertEqual(records["peer:room.status"][5], "Nicht empfangen")
        self.assertEqual(records["peer:" + balance][5], "Nicht empfangen")
        visible = control_records([own, peer], fields, only_present=True)
        self.assertEqual(len(visible), 3)
        self.assertEqual(len(control_records([own, peer], fields, search="Team Geschwindigkeit")), 1)

    def test_deleted_default_does_not_return_after_restart_and_can_be_recreated(self):
        with TemporaryDirectory() as work:
            store = OverlayStore(work)
            group = store.load()[ROOM_OVERLAY]
            store.save(group)
            custom = OverlayProfile.from_preset("Umgebung")
            store.save(custom)
            store.delete(ROOM_OVERLAY)
            self.assertNotIn(ROOM_OVERLAY, OverlayStore(work).load())
            self.assertIn(custom.id, OverlayStore(work).load())
            store.delete(custom.id)
            self.assertEqual(OverlayStore(work).load(), {})
            store.save(group)
            self.assertIn(ROOM_OVERLAY, OverlayStore(work).load())


@unittest.skipUnless(os.name == "nt" or os.environ.get("DISPLAY"), "Desktop-Anzeige benötigt")
class ControlDesktopTest(unittest.TestCase):
    def test_delete_visible_last_overlay_and_reopen_empty_manager(self):
        import tkinter as tk
        from overlays import OverlayManager
        root = tk.Tk()
        failures = []
        root.report_callback_exception = lambda _a, value, _c: failures.append(value)
        with TemporaryDirectory() as work, patch("overlay_settings.config_directory", return_value=Path(work)/"overlays"):
            manager = OverlayManager(root)
            manager.pack(fill="both", expand=True)
            root.update()
            try:
                self.assertFalse(manager.delete_button.instate(["disabled"]))
                manager.delete_button.invoke()
                self.assertEqual(manager.profiles, {})
                self.assertIsNone(manager.selected)
                self.assertTrue(manager.delete_button.instate(["disabled"]))
                manager.preset.set("Umgebung")
                manager.add()
                uid = manager.selected
                manager.toggle()
                window = manager.windows[uid]
                manager.remove()
                self.assertFalse(window.winfo_exists())
                until = monotonic() + 0.4
                while monotonic() < until:
                    root.update()
                    sleep(0.02)
                self.assertFalse((Path(work)/"overlays"/(uid+".json")).exists())
                self.assertEqual(manager.store.load(), {})
                reopened = OverlayManager(root)
                self.assertEqual(reopened.profiles, {})
                self.assertIsNone(reopened.selected)
                reopened.close()
                reopened.destroy()
                manager.toggle(ROOM_OVERLAY)
                self.assertIn(ROOM_OVERLAY, manager.profiles)
                manager.close()
                self.assertIn(ROOM_OVERLAY, manager.store.load())
                self.assertFalse(failures)
            finally:
                manager.close()
                root.destroy()

    def test_shared_field_checkbox_uses_same_scaled_images_and_row_height(self):
        import tkinter as tk
        from tkinter import ttk
        from field_picker import FieldPicker
        root = tk.Tk()
        try:
            picker = FieldPicker(root, ["room.health", "room.status"], ["room.health"])
            picker.pack(fill="both", expand=True)
            root.update()
            self.assertEqual(picker.tree.item("room.health", "image"), (str(picker.checkbox_images[True]),))
            self.assertEqual(picker.tree.item("theme:vitals", "image"), (str(picker.checkbox_images["mixed"]),))
            self.assertGreaterEqual(int(ttk.Style(root).lookup("FieldPicker.Treeview", "rowheight")), 30)
            picker.toggle("room.status")
            self.assertEqual(picker.tree.item("theme:vitals", "image"), (str(picker.checkbox_images[True]),))
            picker.toggle("theme:vitals")
            self.assertEqual(picker.selected, set())
        finally: root.destroy()


if __name__ == "__main__": unittest.main()
