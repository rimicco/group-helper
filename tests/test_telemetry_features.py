import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from credentials import CredentialError, CredentialStore, extract_passphrase, recognize_image
from group_room import DisplayRow, sending_status, receiving_status
from overlays import TelemetryOverlay
from room import _Room, RoomMember, shared_values
from telemetry import FrameCache, catalog, field_value, load_response_type, read_stream
from telemetry_fields import field_label, formatted, present, theme_for
from version_check import check_releases, newer_release, version_key


class TelemetryFeaturesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.response = load_response_type()
        cls.fields = {".".join(f.name for f in path): path for path in catalog(cls.response.DESCRIPTOR)}

    def test_all_schema_fields_have_readable_labels_and_themes(self):
        self.assertEqual(len(self.fields), 179)
        for key in self.fields:
            self.assertNotIn("_", field_label(key), key)
            self.assertTrue(theme_for(key))

    def test_missing_values_do_not_hide_zero_or_false(self):
        for value in (0, 0.0, False, [0], [False]): self.assertTrue(present(value))
        for value in (None, "", [], [None], float("nan")): self.assertFalse(present(value))
        self.assertEqual(formatted("vehicle.state.flight.instruments.hydrogen_fuel", 0), "0 %")
        self.assertEqual(formatted("vehicle.state.power.engines", False), "Nein")

    def test_sending_indicator_requires_connection_permission_data_and_confirmation(self):
        speed = "vehicle.state.flight.instruments.speed"
        engines = "vehicle.state.power.engines"
        arguments = (True, True, True, {speed, engines}, None, None, {speed: 0, engines: False})
        self.assertIn("Raumbestätigung", sending_status(*arguments)[0])
        self.assertIn("2 Felder", sending_status(*arguments, acknowledged=True)[0])
        self.assertIn("pausiert", sending_status(False, *arguments[1:], acknowledged=True)[0])
        self.assertIn("Raumverbindung", sending_status(True, False, *arguments[2:])[0])
        self.assertIn("Telemetrie zuerst starten", sending_status(True, True, False, *arguments[3:])[0])
        self.assertIn("keine Felder", sending_status(True, True, True, set(), None, None, {speed: 0})[0])
        self.assertIn("wartet auf freigegebene Spieldaten", sending_status(True, True, True, {speed}, None, None, {})[0])
        self.assertIn("1 Feld", sending_status(True, True, True, {"room.health"}, 0, None, {}, acknowledged=True)[0])

    def test_receiving_indicator_excludes_own_offline_and_unshared_values(self):
        own = RoomMember("own", "Du", True, True, True, 80, "alive")
        peer = RoomMember("peer", "Team", False, True, True, 0)
        self.assertIn("pausiert", receiving_status(False, True, [peer])[0])
        self.assertIn("Raumverbindung", receiving_status(True, False, [peer])[0])
        self.assertIn("keine weiteren Teilnehmer", receiving_status(True, True, [own])[0])
        self.assertIn("1 Spieler", receiving_status(True, True, [own, peer])[0])
        silent = RoomMember("silent", "Team", False, True, False, None)
        self.assertIn("niemand teilt", receiving_status(True, True, [silent])[0])
        waiting = RoomMember("waiting", "Team", False, True, True, None)
        self.assertIn("wartet auf freigegebene Gruppendaten", receiving_status(True, True, [waiting])[0])

    def test_overlay_follows_each_member_and_hides_only_own_hud_fields(self):
        speed = "vehicle.state.flight.instruments.speed"
        oxygen = "actor.vitals.oxygen.current"
        own = DisplayRow("me", "Du", "Lebt", 80, True, {speed: 12})
        peer = DisplayRow("peer", "Team", "Lebt", 0, False, {speed: 0, oxygen: None})
        entries = TelemetryOverlay.entries(["room.name", "room.health", speed, oxygen], own.values, [own, peer], False)
        self.assertTrue(all(entry[0][0] != "me" for entry in entries))
        self.assertTrue(any(entry[4] == 0 for entry in entries))
        self.assertTrue(any("0 m/s" in entry[2] for entry in entries))
        self.assertFalse(any("Blutsauerstoff" in entry[2] for entry in entries))
        shown = TelemetryOverlay.entries([speed], own.values, [own], False, hide_own_hud=False)
        self.assertIn("12 m/s", shown[0][2])
        self.assertEqual(TelemetryOverlay.entries([speed], {}, [], False), [])

    def test_frame_cache_retains_contract_until_revision_or_contract_changes(self):
        cache = FrameCache()
        title = "actor.state.tracked_contract.details.title"
        frame = self.response()
        frame.actor.state.tracked_contract.revision = 1
        frame.actor.state.tracked_contract.details.title = "Lieferauftrag"
        frame.actor.vitals.health.current = 0
        frame.actor.vitals.health.max = 100
        keys = {title, "actor.vitals.health.current"}
        cache.update(frame, self.fields, keys, 1)
        frame.actor.state.tracked_contract.ClearField("details")
        cache.update(frame, self.fields, keys, 20)
        self.assertEqual(cache.values[title], (20, "Lieferauftrag"))
        self.assertEqual(cache.values["actor.vitals.health.current"][1], 0)
        frame.actor.state.tracked_contract.revision = 2
        cache.update(frame, self.fields, keys, 21)
        self.assertNotIn(title, cache.values)
        frame.actor.state.ClearField("tracked_contract")
        cache.update(frame, self.fields, keys, 22)
        self.assertIsNone(cache.contract_revision)
        frame.ClearField("actor")
        cache.update(frame, self.fields, keys, 23)
        self.assertFalse(cache.values)

    def test_frozen_frame_does_not_refresh_measurements(self):
        cache = FrameCache()
        frame = self.response()
        frame.header.sequence = 42
        frame.actor.vitals.health.current = 50
        key = "actor.vitals.health.current"
        cache.update(frame, self.fields, {key}, 1)
        cache.update(frame, self.fields, {key}, 20)
        self.assertEqual(cache.values[key][0], 1)

    def test_room_filters_per_field_and_replaces_revoked_data(self):
        room = _Room("dummy")
        a = room.request("/join", {"name": "A", "secret": "dummy"})["token"]
        b = room.request("/join", {"name": "B", "secret": "dummy"})["token"]
        speed = "vehicle.state.flight.instruments.speed"
        balance = "actor.state.uec_balance"
        update = dict(token=a, send=True, receive=True, health=80, status="alive",
                      shared_fields=[speed], telemetry={speed: 0, balance: 12345, "passphrase": "never-forward"})
        room.request("/sync", update)
        peer = next(x for x in room.request("/sync", dict(token=b, receive=True))["members"] if not x["own"])
        self.assertEqual(peer["telemetry"], {speed: 0})
        self.assertIsNone(peer["health"])
        self.assertIsNone(peer["status"])
        update["shared_fields"] = []
        room.request("/sync", update)
        peer = next(x for x in room.request("/sync", dict(token=b, receive=True))["members"] if not x["own"])
        self.assertEqual(peer["telemetry"], {})
        self.assertEqual(shared_values({speed: float("inf")}, [speed]), {})

    def test_stream_sends_passphrase_as_metadata(self):
        channel = Mock()
        read_stream(channel, self.response, "unit-test-only")
        call = channel.unary_stream.return_value
        self.assertEqual(call.call_args.kwargs["metadata"], (("authorization", "Bearer unit-test-only"),))

    def test_credentials_use_backend_and_can_be_removed(self):
        values = {}
        backend = Mock()
        backend.get_password.side_effect = lambda a, b: values.get((a,b))
        backend.set_password.side_effect = lambda a,b,c: values.__setitem__((a,b),c)
        backend.delete_password.side_effect = lambda a,b: values.pop((a,b),None)
        store = CredentialStore(backend)
        store.save("unit-test-only")
        self.assertEqual(store.load(), "unit-test-only")
        store.delete()
        self.assertIsNone(store.load())
        with patch("keyring.get_keyring", return_value=object()):
            with self.assertRaises(CredentialError): CredentialStore().save("unit-test-only")

    def test_ocr_candidate_requires_confirmation_and_temporary_image_is_removed(self):
        from PIL import Image
        self.assertEqual(extract_passphrase("Game Telemetry Passphrase\nunit - test - only"), "unit-test-only")
        with self.assertRaises(CredentialError): extract_passphrase("There is no credential here")
        paths = []
        def fake_run(command, **kwargs):
            path = next(Path(item) for item in command if item.endswith("input.png"))
            paths.append(path)
            self.assertTrue(path.is_file())
            return SimpleNamespace(returncode=0, stdout=b"unit-test-only")
        with patch("credentials.shutil.which", return_value="tesseract"), patch("credentials.subprocess.run", side_effect=fake_run):
            self.assertEqual(recognize_image(Image.new("RGB", (300, 60))), "unit-test-only")
        self.assertTrue(paths)
        self.assertFalse(paths[0].exists())

    def test_release_comparison_includes_preview_numbers_and_excludes_drafts(self):
        releases = [dict(tag_name="v0.2.0-preview.10", prerelease=True),
                    dict(tag_name="v0.2.0-preview.2", prerelease=True),
                    dict(tag_name="v9.0.0", draft=True)]
        self.assertEqual(newer_release(releases, "0.2.0-preview.1").version, "v0.2.0-preview.10")
        self.assertFalse(newer_release(releases, "0.1.0").version)
        self.assertGreater(version_key("0.2.0"), version_key("0.2.0-preview.99"))
        self.assertIsNone(version_key("not-a-version"))
        self.assertFalse(check_releases(opener=Mock(side_effect=OSError)).url)
        stable = releases + [dict(tag_name="v1.0.0", prerelease=False)]
        self.assertEqual(newer_release(stable, "0.2.0-preview.6").version, "v1.0.0")
        self.assertEqual(newer_release(stable, "0.2.0-preview.6", include_previews=False).version, "v1.0.0")
        self.assertFalse(newer_release(stable, "1.0.0").version)
        self.assertFalse(newer_release([dict(tag_name="v1.1.0-preview.1", prerelease=True)], "1.0.0").version)


if __name__ == "__main__": unittest.main()
