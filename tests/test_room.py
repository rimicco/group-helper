import os
from queue import Empty
import socket
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import unittest
from unittest.mock import Mock, call, patch

from overlay_settings import COMPACT, DETAIL, OXYGEN, PRESETS, ROOM_FIELDS, ROOM_OVERLAY, OverlayProfile, OverlayStore
from internet_tunnel import QuickTunnel, TunnelError
from room import (RoomDNSUnavailable, RoomError, RoomSession, RoomUnavailable, _LocalRoom, _RoomClient,
                  gauge_percent, internet_code, parse_code, post_json, room_connection)


def wait_for(predicate, pump=lambda: None):
    deadline = monotonic() + 6
    while monotonic() < deadline:
        pump()
        result = predicate()
        if result:
            return result
        sleep(0.02)
    raise AssertionError("Erwarteter Fenster- oder Raumzustand wurde nicht erreicht.")


class TunnelStartupTest(unittest.TestCase):
    def test_tunnel_address_can_arrive_after_several_minutes(self):
        stop = Event()
        clock = [0]
        tunnel = QuickTunnel.__new__(QuickTunnel)
        tunnel.process = Mock()
        tunnel.process.poll.return_value = None
        tunnel.labels = Mock()

        def delayed_label(**_kwargs):
            clock[0] += 120
            if clock[0] < 360:
                raise Empty
            return "harbor-team-demo"

        tunnel.labels.get.side_effect = delayed_label
        with patch("internet_tunnel.monotonic", side_effect=lambda: clock[0]):
            self.assertEqual(tunnel.wait_label(stop), "harbor-team-demo")
        self.assertEqual(tunnel.labels.get.call_count, 3)

    def test_waiting_for_tunnel_address_can_be_cancelled(self):
        stop = Event()
        tunnel = QuickTunnel.__new__(QuickTunnel)
        tunnel.process = Mock()
        tunnel.process.poll.return_value = None
        tunnel.labels = Mock()

        def cancel(**_kwargs):
            stop.set()
            raise Empty

        tunnel.labels.get.side_effect = cancel
        self.assertIsNone(tunnel.wait_label(stop))

    def test_readiness_waits_through_dns_and_https_delays_on_the_same_tunnel(self):
        host = Mock(secret="A" * 32)
        tunnel = Mock()
        tunnel.wait_label.return_value = "harbor-team-demo"
        tunnel.running.return_value = True
        connection = Mock()
        stop = Event()
        clock = [0]
        progress = []

        def advance(seconds):
            clock[0] += seconds
            return False

        with patch("room.room_connection", return_value=connection), patch(
            "room.post_json", side_effect=[RoomDNSUnavailable("DNS"), RoomDNSUnavailable("DNS"),
                                           RoomUnavailable("HTTP 503"), {"ready": True}]
        ) as probe, patch("room.monotonic", side_effect=lambda: clock[0]), patch(
            "room.INTERNET_READY_POLL", 120
        ), patch.object(stop, "wait", side_effect=advance):
            code = internet_code(host, tunnel, stop, progress.append)

        self.assertEqual(code, f"NET.harbor-team-demo.{host.secret}")
        self.assertEqual(clock[0], 360)
        self.assertEqual(probe.call_count, 4)
        tunnel.wait_label.assert_called_once_with(stop)
        tunnel.close.assert_not_called()
        connection.close.assert_called_once()
        self.assertTrue(any("Cloudflare-Raumadresse" in message for message in progress))
        self.assertIn("Cloudflare-Verbindung", progress[-1])
        self.assertIn("4:00", progress[-1])

    def test_manual_cancellation_closes_tunnel_and_room_in_each_startup_phase(self):
        for phase in ("address", "dns"):
            with self.subTest(phase=phase):
                host = _LocalRoom(internet=True)
                tunnel = Mock()
                tunnel.wait_label.return_value = "harbor-team-demo"
                tunnel.running.return_value = True
                pending = Event()
                connection = Mock()

                def wait_label(stop):
                    pending.set()
                    stop.wait(5)
                    return None

                def unresolved(*_args):
                    pending.set()
                    raise RoomDNSUnavailable("DNS")

                if phase == "address":
                    tunnel.wait_label.side_effect = wait_label
                with patch("room._LocalRoom", return_value=host), patch(
                    "room.QuickTunnel", return_value=tunnel
                ), patch("room.room_connection", return_value=connection), patch(
                    "room.post_json", side_effect=unresolved
                ):
                    session = RoomSession("Gastgeber", internet=True)
                    try:
                        wait_for(lambda: pending.is_set() and
                                 (phase == "address" or session.snapshot().message))
                        self.assertFalse(session.snapshot().code)
                        session.close(wait=True)
                        self.assertFalse(session.worker.is_alive())
                        self.assertFalse(session.snapshot().error)
                        tunnel.close.assert_called_once()
                        self.assertEqual(host.server.socket.fileno(), -1)
                        if phase == "dns":
                            connection.close.assert_called_once()
                    finally:
                        session.close(wait=True)
                        host.close()

    def test_actual_tunnel_exit_is_reported_instead_of_waiting_forever(self):
        host = Mock(secret="A" * 32)
        tunnel = Mock()
        tunnel.wait_label.return_value = "harbor-team-demo"
        tunnel.running.return_value = False
        connection = Mock()
        with patch("room.room_connection", return_value=connection):
            with self.assertRaisesRegex(TunnelError, "Tunnel wurde beendet"):
                internet_code(host, tunnel, Event())
        connection.close.assert_called_once()


class RoomTest(unittest.TestCase):
    def test_internet_code_is_restricted_to_tunnel_hosts(self):
        secret = "A" * 32
        remote = parse_code(f"NET.harbor-team-demo.{secret}")
        self.assertEqual((remote.host, remote.port, remote.internet), ("harbor-team-demo.trycloudflare.com", 443, True))
        self.assertFalse(parse_code("39100-123456789ABC").internet)
        for code in (f"NET.127.0.0.1.{secret}", f"NET.example.org.{secret}", f"NET.a/route.{secret}", "NET.stage.BAD"):
            with self.assertRaises(RoomError):
                parse_code(code)

    def test_readiness_requires_invite_secret(self):
        room = _LocalRoom(internet=True)
        self.addCleanup(room.close)
        address = parse_code(room.code)
        self.assertEqual(len(address.secret), 32)
        conn = room_connection(address)
        self.addCleanup(conn.close)
        with self.assertRaises(RoomError):
            post_json(conn, "/ready", {"secret": "0"})
        self.assertEqual(post_json(conn, "/ready", {"secret": address.secret}), {"ready": True})

    def test_tunnel_dns_retries_and_preserves_the_tls_hostname(self):
        address = parse_code(f"NET.harbor-team-demo.{'A' * 32}")
        connection = room_connection(address)
        self.addCleanup(connection.close)
        self.assertTrue(connection._context.check_hostname)
        tunnel_ip = "104.16.133.229"
        tcp_socket = Mock(spec=socket.socket)

        def dial(target, _timeout, _source_address):
            if target[0] == address.host:
                raise socket.gaierror(socket.EAI_NONAME, "Tunnel hostname not resolved by Windows")
            self.assertEqual(target, (tunnel_ip, address.port))
            return tcp_socket

        with patch("internet_tunnel.socket.create_connection", side_effect=dial), patch(
            "internet_tunnel.HTTPSConnection"
        ) as resolver, patch.object(connection._context, "wrap_socket", return_value=tcp_socket) as tls:
            dns_connection = resolver.return_value
            response = dns_connection.getresponse.return_value
            response.status = 200
            response.read.side_effect = [
                b'{"Status":3}',
                b'{"Status":3}',
                b'{"Status":0,"Answer":[{"type":1,"data":"104.16.133.229","TTL":30}]}',
            ]
            with self.assertRaisesRegex(RoomDNSUnavailable, "Tunneladresse per DNS"):
                post_json(connection, "/ready", {"secret": address.secret})
            for _ in range(2):
                connection.connect()
                connection.close()

        self.assertEqual(tls.call_args_list, [call(tcp_socket, server_hostname=address.host)] * 2)
        self.assertEqual(dns_connection.request.call_args_list, [
            call("GET", f"/dns-query?name={address.host}&type={record_type}",
                 headers={"Accept": "application/dns-json"})
            for record_type in (1, 28, 1)
        ])

    def test_guest_retries_when_tunnel_dns_is_temporarily_unavailable(self):
        room = _LocalRoom(internet=True)
        self.addCleanup(room.close)
        client = _RoomClient(room.code, "Gast")
        code = f"NET.harbor-team-demo.{room.secret}"
        with patch("room._RoomClient", side_effect=[RoomDNSUnavailable("DNS unavailable"), client]) as join:
            guest = RoomSession("Gast", code)
            try:
                wait_for(lambda: guest.snapshot().code == code)
                self.assertEqual(join.call_count, 2)
                self.assertFalse(guest.snapshot().error)
            finally:
                guest.close(wait=True)

    def test_consent_and_leave(self):
        host = RoomSession("Gastgeber")
        self.addCleanup(host.close)
        code = wait_for(lambda: host.snapshot().code)
        guest = RoomSession("Zweitfenster", code.lower())
        self.addCleanup(guest.close)

        def host_in_guest():
            return next((row for row in guest.snapshot().members if not row.own), None)

        host.update(True, True, gauge_percent(0, 100), "downed")
        wait_for(lambda: host_in_guest() and host_in_guest().status == "downed")
        self.assertEqual(host_in_guest().health, 0)

        guest.update(False, False, None, None)
        wait_for(lambda: host_in_guest() and host_in_guest().health is None)
        self.assertIsNone(host_in_guest().status)
        self.assertTrue(host_in_guest().sharing)
        self.assertEqual(len(guest.snapshot().members), 2)

        host.update(True, True, 0, "dead")
        guest.update(False, True, None, None)
        wait_for(lambda: host_in_guest() and host_in_guest().status == "dead")
        host.update(False, True, 30, "alive")
        wait_for(lambda: host_in_guest() and not host_in_guest().sharing)
        self.assertIsNone(host_in_guest().health)
        self.assertIsNone(host_in_guest().status)

        guest.close()
        wait_for(lambda: len(host.snapshot().members) == 1)
        other = RoomSession("Wieder da", code)
        self.addCleanup(other.close)
        wait_for(lambda: len(host.snapshot().members) == 2)
        host.close()
        wait_for(lambda: other.snapshot().error)
        self.assertFalse(other.snapshot().members)

    def test_room_wire_excludes_oxygen(self):
        room = _LocalRoom()
        self.addCleanup(room.close)
        host = _RoomClient(room.code, "Gastgeber")
        guest = _RoomClient(room.code, "Zweitfenster")
        with patch.object(host, "_post", wraps=host._post) as request:
            host.sync(True, True, 80, "alive")
            self.assertEqual(set(request.call_args.args[1]), {"token", "send", "receive", "health", "status"})
        host._post("/sync", {"token": host.token, "send": True, "receive": True,
                             "health": 80, "status": "alive", "oxygen": 72})
        other = next(row for row in guest.sync(False, True, None, None)["members"] if not row["own"])
        self.assertEqual((other["health"], other["status"]), (80, "alive"))
        self.assertNotIn("oxygen", other)

    def test_profiles_round_trip_independent_changes(self):
        with TemporaryDirectory() as path:
            store = OverlayStore(path)
            group = store.load()[ROOM_OVERLAY]
            self.assertEqual(set(group.fields), set(ROOM_FIELDS))
            ship = OverlayProfile.from_preset("Schiffswerte")
            group.title = "Meine Gruppe"
            group.border = True
            group.opacity = 73
            group.position = (-850, 240)
            group.fields["room.status"] = DETAIL
            store.save(group)
            store.save(ship)
            restored = store.load()
            self.assertEqual(restored[group.id], group)
            self.assertEqual(restored[ship.id], ship)
            self.assertEqual(PRESETS[group.preset][1]["room.status"], COMPACT)

    @unittest.skipUnless(os.name == "nt", "Windows-Fenster")
    def test_two_windows_and_configurable_displays(self):
        from concurrent.futures import ThreadPoolExecutor
        import ctypes
        from ctypes import wintypes
        from pathlib import Path
        import tkinter as tk
        from types import SimpleNamespace

        import grpc

        from game_session import GameSession
        from group_helper import GroupHelper
        from overlay_window import CLICK_THROUGH, EX_STYLE, get_window_long, window_handle
        from telemetry import SERVICE, load_response_type

        root = tk.Tk()
        guest_window = tk.Toplevel(root)
        failures = []
        root.report_callback_exception = lambda _kind, value, _traceback: failures.append(value)
        response_type = load_response_type()
        frame = response_type()
        frame.actor.vitals.health.current = 80
        frame.actor.vitals.health.max = 100
        frame.actor.vitals.oxygen.current = 1
        frame.actor.vitals.oxygen.max = 2
        frame.actor.state.seat_name = "Langer Testwert für den Umbruch. " * 150
        frame.events.events.add(type="GAME_EVENT_TYPE_ACTOR_SPAWN")
        data = frame.SerializeToString()

        def telemetry(_request, context):
            while context.is_active():
                yield data
                sleep(0.05)

        server = grpc.server(ThreadPoolExecutor(max_workers=1))
        server.add_generic_rpc_handlers((grpc.method_handlers_generic_handler(
            SERVICE, {"TelemetryStream": grpc.unary_stream_rpc_method_handler(telemetry)}
        ),))
        port = server.add_insecure_port("127.0.0.1:0")
        server.start()
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        with patch("overlay_settings.config_directory", return_value=Path(work.name)):
            host = GroupHelper(root, response_type)
            guest = GroupHelper(guest_window, response_type)

        def host_row():
            return next((row for row in guest.group.rows if row.name == "Gastgeber"), None)

        try:
            host.group.name.set("Gastgeber")
            host.group.connect(True, internet=False)
            wait_for(lambda: host.group.connected, root.update)
            guest.group.name.set("Zweitfenster")
            guest.group.code.set(host.group.code.get())
            guest.group.connect(False)
            wait_for(lambda: len(host.group.rows) == len(guest.group.rows) == 2, root.update)
            game = GameSession(running=True, channel="LIVE", log_readable=True, port=port)
            with patch("telemetry.inspect_game_session", return_value=game), patch(
                "telemetry.enable_live_telemetry"
            ) as setup_live:
                host.query.set(True)
                host.toggle_reader()
                host.group.send.set(True)
                wait_for(lambda: host_row() and host_row().health == 80 and host_row().status == "Lebt", root.update)
                root.update()
                setup_live.assert_not_called()
                self.assertFalse(host.notice.get())
                self.assertEqual(host.reader.target.port, port)
            guest.group.toggle_compact()
            guest.group.open_display()
            overlay = guest.overlays.windows[ROOM_OVERLAY]
            wait_for(lambda: overlay.summary.tiles.get((host_row().id, True)), root.update)
            self.assertTrue(overlay.overrideredirect())
            self.assertTrue(overlay.attributes("-topmost"))
            self.assertFalse(guest.group.monitor.attributes("-topmost"))
            self.assertEqual(overlay.summary.tiles[(host_row().id, True)][3].value, 80)
            self.assertEqual(guest.group.monitor.rows[host_row().id][2].value, 80)

            guest.overlays.caption.set("Crew A")
            guest.overlays.border.set(True)
            guest.overlays.update_style()
            self.assertEqual(overlay.heading.cget("text"), "Crew A")
            self.assertEqual(int(overlay.frame.cget("highlightthickness")), 1)
            guest.overlays.caption.set("")
            root.update()
            self.assertFalse(overlay.heading.winfo_manager())

            get_layered = ctypes.WinDLL("user32", use_last_error=True).GetLayeredWindowAttributes
            get_layered.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD),
                                    ctypes.POINTER(wintypes.BYTE), ctypes.POINTER(wintypes.DWORD))
            get_layered.restype = wintypes.BOOL
            key, alpha, flags = wintypes.DWORD(), wintypes.BYTE(), wintypes.DWORD()
            self.assertTrue(get_layered(window_handle(overlay), ctypes.byref(key),
                                        ctypes.byref(alpha), ctypes.byref(flags)))
            self.assertEqual(key.value, 0xFF00FF)
            self.assertEqual(flags.value & 3, 3)
            self.assertAlmostEqual(alpha.value / 255, 0.86, delta=0.02)

            def click_through():
                return bool(get_window_long(window_handle(overlay), EX_STYLE) & CLICK_THROUGH)

            wait_for(click_through, root.update)
            self.assertTrue(overlay.handle.winfo_ismapped())
            overlay.arrow.invoke()
            root.update()
            self.assertTrue(overlay.expanded)
            self.assertFalse(click_through())
            overlay.arrow.invoke()
            root.update()
            self.assertTrue(click_through())
            guest.group.toggle_move()
            self.assertFalse(click_through())
            self.assertEqual(guest.group.move_button.cget("text"), "Position bestätigen")
            x, y = overlay.winfo_rootx(), overlay.winfo_rooty()
            overlay.start_drag(SimpleNamespace(x_root=x + 20, y_root=y + 15))
            overlay.drag(SimpleNamespace(x_root=x + 74, y_root=y + 52))
            overlay.end_drag(None)
            wait_for(lambda: (overlay.winfo_rootx(), overlay.winfo_rooty()) == (x + 54, y + 37), root.update)
            guest.group.toggle_move()
            self.assertTrue(click_through())
            confirmed = overlay.profile.position
            guest.group.toggle_compact()
            root.update()
            self.assertEqual(overlay.state(), "withdrawn")
            guest.group.toggle_compact()
            root.update()
            self.assertIs(guest.overlays.windows[ROOM_OVERLAY], overlay)
            self.assertEqual((overlay.winfo_rootx(), overlay.winfo_rooty()), confirmed)

            host.overlays.preset.set("Benutzerdefiniert")
            host.overlays.add()
            host.overlays.fields.selection_set(OXYGEN)
            host.overlays.set_mode(COMPACT)
            host.overlays.toggle()
            environment = host.overlays.visible(host.overlays.selected)
            environment.profile.hide_own_hud = False
            host.overlays.fields.selection_set("actor.state.seat_name")
            host.overlays.set_mode(DETAIL)
            wait_for(lambda: any("50 %" in tile[2].cget("text") for tile in environment.summary.tiles.values()), root.update)
            environment.arrow.invoke()
            wait_for(lambda: any("Langer Testwert" in tile[2].cget("text") for tile in environment.detail.tiles.values()), root.update)
            wait_for(lambda: environment.detail.canvas.yview()[1] < 1, root.update)
            environment.scroll(3)
            self.assertGreater(environment.detail.canvas.yview()[0], 0)

            host.group.send.set(False)
            wait_for(lambda: host_row() and host_row().health is None, root.update)
            self.assertNotIn((host_row().id, True), overlay.summary.tiles)
            self.assertIsNone(guest.group.monitor.rows[host_row().id][2].value)
            self.assertFalse(failures)
        finally:
            guest.close()
            host.close()
            server.stop(0).wait()


if __name__ == "__main__":
    unittest.main()

