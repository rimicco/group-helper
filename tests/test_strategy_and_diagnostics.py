import os
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from group_room import DisplayRow, GroupRoom
from overlay_settings import COMPACT, DETAIL, OverlayProfile, OverlayStore, preset_fields
from preferences import Preferences
from room import RoomMember, _LocalRoom, _RoomClient
from telemetry import TelemetryCheck, catalog, load_response_type
from telemetry_fields import theme_for


def fields():
    response = load_response_type()
    return response, {".".join(field.name for field in path): path for path in catalog(response.DESCRIPTOR)}


class StrategyDataTest(unittest.TestCase):
    def test_theme_defaults_migrate_without_hp_and_remember_disabled_fields(self):
        _, schema = fields()
        profile = OverlayProfile.from_preset("Umgebung")
        profile.fields["room.health"] = DETAIL
        profile.fields["room.status"] = COMPACT
        profile.position = (20, 40)
        profile.apply_catalog(schema)
        self.assertEqual(set(profile.fields), preset_fields("Umgebung", schema))
        self.assertTrue(all(theme_for(key) == "environment" for key in profile.fields))
        self.assertTrue(all(mode == COMPACT for mode in profile.fields.values()))
        key = "actor.environment.external_temperature"
        profile.fields.pop(key)
        profile.disabled_fields.append(key)
        with TemporaryDirectory() as work:
            store = OverlayStore(work)
            store.save(profile)
            restored = store.load()[profile.id]
            restored.apply_catalog(schema)
            self.assertNotIn(key, restored.fields)
            self.assertEqual(restored.position, (20, 40))
        custom = OverlayProfile.from_preset("Benutzerdefiniert")
        custom.fields = {"room.health": DETAIL}
        custom.apply_catalog(schema)
        self.assertEqual(custom.fields, {"room.health": DETAIL})

    def test_diagnostics_separate_stream_success_from_missing_vitals(self):
        response, schema = fields()
        check = TelemetryCheck(schema)
        frame = response()
        frame.vehicle.state.name = "Testfahrzeug"
        frame.vehicle.state.power.engines = False
        for sequence in range(10):
            frame.header.sequence = sequence
            check.observe(frame)
        check.observe(frame)
        target = SimpleNamespace(address="127.0.0.1:2942", game=SimpleNamespace(running=True, channel="LIVE", port=None, log_readable=True))
        check.probe = SimpleNamespace(bind_problem=None, live_setting="aktiviert")
        report = check.report("Stream verbunden", target)
        self.assertTrue(report.startswith("Stream empfangen"))
        self.assertIn("11 Frames", report)
        self.assertIn("1 Wiederholungen", report)
        self.assertIn("im Testzeitraum nicht geliefert", report)
        self.assertIn("Schiff und Systeme", report)
        self.assertNotIn("Windows-Benutzereinstellung", report)
        self.assertNotIn("kein Start des Telemetriedienstes", report)
        self.assertEqual(check.values["vehicle.state.power.engines"], False)

    def test_room_returns_only_approved_data_also_to_sender_and_revokes_it(self):
        room = _LocalRoom()
        self.addCleanup(room.close)
        speed = "vehicle.state.flight.instruments.speed"
        balance = "actor.state.uec_balance"
        client = _RoomClient(room.code, "Test")
        self.addCleanup(client.close)
        body = dict(token=client.token, send=True, receive=True, health=80, status="alive",
                    shared_fields=[speed], telemetry={speed: 0, balance: 500})
        own = client._post("/sync", body)["members"][0]
        self.assertTrue(own["own"])
        self.assertEqual(own["telemetry"], {speed: 0})
        self.assertIsNone(own["health"])
        body["shared_fields"] = []
        self.assertEqual(client._post("/sync", body)["members"][0]["telemetry"], {})

    def test_room_status_cannot_turn_into_a_measured_life_or_seat(self):
        member = RoomMember("id", "Player", True, True, False, None, None, {})
        row = GroupRoom.shared_member_row(member, True)
        self.assertFalse(row.values)
        self.assertIsNone(row.life)
        self.assertIn("pausiert", row.data_status)
        row = GroupRoom.shared_member_row(replace(member, sharing=True, telemetry={"vehicle.state.name": "Liberator"}), False)
        self.assertFalse(row.values)

    def test_independent_preferences_writers_keep_other_selections(self):
        with TemporaryDirectory() as work:
            path = Path(work)/"preferences.json"
            a, b = Preferences(path), Preferences(path)
            a.set("shared_fields", [])
            b.set("strategy_tile_layout", {"Test#1": {"x": 12}})
            self.assertEqual(Preferences(path).get("shared_fields"), [])


@unittest.skipUnless(os.name == "nt" or os.environ.get("DISPLAY"), "Desktop-Anzeige benötigt")
class StrategyDesktopTest(unittest.TestCase):
    def test_tile_values_keep_widgets_position_selection_and_do_not_merge_same_model(self):
        import tkinter as tk
        from tactical_display import TacticalDisplay
        root = tk.Tk()
        failures = []
        root.report_callback_exception = lambda _a, value, _c: failures.append(value)
        with TemporaryDirectory() as work, patch("overlay_settings.config_directory", return_value=Path(work)/"overlays"):
            monitor = TacticalDisplay(root)
            speed = "vehicle.state.flight.instruments.speed"
            seat = "actor.state.seat_name"
            rows = [DisplayRow("a", "Alpha", "Lebt", 80, False, {"vehicle.state.name": "Liberator", speed: 0, seat: "Pilot"}, "alive", "Aktuelle Raumdaten"),
                    DisplayRow("b", "Bravo", "Lebt", 50, False, {"vehicle.state.name": "Liberator", speed: 10}, "alive", "Aktuelle Raumdaten")]
            try:
                # Private local data cannot enter the strategy board through the diagnostic argument.
                monitor.render("Test", rows)
                self.assertFalse(monitor.board.tiles)
                monitor.render("Test", rows, room_rows=rows)
                root.update()
                self.assertEqual(len(monitor.board.tiles), 2)
                tile = monitor.board.tiles["a"]
                label = tile.fields.lines[speed][1]
                ids = tile.health.find_all()
                monitor.view_tabs.select(monitor.control_page)
                root.update()
                monitor.control_view.render(rows, force=True)
                monitor.control_view.tree.selection_set("a:" + speed)
                monitor.control_view.tree.see("a:" + speed)
                scroll = monitor.control_view.tree.yview()
                original = tile.geometry.copy()
                monitor.board.begin_drag(tile, SimpleNamespace(x_root=10, y_root=10))
                monitor.board.drag(SimpleNamespace(x_root=160, y_root=94))
                self.assertEqual(tile.geometry, original)
                monitor.board.editing.set(True)
                monitor.board.edit_changed()
                monitor.board.begin_drag(tile, SimpleNamespace(x_root=10, y_root=10))
                monitor.board.drag(SimpleNamespace(x_root=160, y_root=94))
                monitor.board.end_drag()
                monitor.board.begin_drag(tile, SimpleNamespace(x_root=0, y_root=0), resize=True)
                monitor.board.drag(SimpleNamespace(x_root=40, y_root=60))
                monitor.board.end_drag()
                self.assertGreater(tile.geometry["w"], original["w"])
                geometry = tile.geometry.copy()
                for value in range(15):
                    rows[0] = replace(rows[0], health=float(value), values={"vehicle.state.name": "Liberator", speed: value, seat: "Pilot"})
                    monitor.render("Test", rows, room_rows=rows)
                    monitor.control_view.render(rows, force=True)
                    root.update()
                    self.assertIs(tile.fields.lines[speed][1], label)
                    self.assertEqual(tile.health.find_all(), ids)
                    self.assertEqual(tile.geometry, geometry)
                    self.assertEqual(monitor.control_view.tree.selection(), ("a:" + speed,))
                    self.assertEqual(monitor.control_view.tree.yview(), scroll)
                self.assertIn("14", label.cget("text"))
                # Revoke the source's fields: the existing labels are cleared, not retained as live values.
                rows[0] = replace(rows[0], health=None, life=None, values={}, status="Teilt keine Telemetrie", data_status="Teilen pausiert")
                monitor.render("Test", rows, room_rows=rows)
                self.assertEqual(label.cget("text"), "")
                self.assertIsNone(tile.health.value)
                monitor.close()
                again = TacticalDisplay(root)
                again.render("Test", rows, room_rows=rows)
                self.assertEqual(again.board.tiles["a"].geometry, geometry)
                again.close()
                self.assertFalse(failures)
            finally:
                root.destroy()


if __name__ == "__main__": unittest.main()
