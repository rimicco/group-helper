import os
from time import monotonic, sleep
import unittest

from room import RoomSession, gauge_percent


def wait_for(predicate, pump=lambda: None):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        pump()
        result = predicate()
        if result:
            return result
        sleep(0.02)
    raise AssertionError("Raumzustand wurde nicht erreicht.")


class RoomTest(unittest.TestCase):
    def test_consent_and_leave(self):
        host = RoomSession("Gastgeber")
        self.addCleanup(host.close)
        code = wait_for(lambda: host.snapshot().code)
        guest = RoomSession("Zweitfenster", code.lower())
        self.addCleanup(guest.close)

        def host_in_guest():
            return next((row for row in guest.snapshot().members if not row.own), None)

        host.update(True, True, gauge_percent(0, 100), gauge_percent(9, 10))
        wait_for(lambda: host_in_guest() and host_in_guest().oxygen == 90)
        self.assertEqual(host_in_guest().health, 0)

        guest.update(False, False, None, None)
        wait_for(lambda: host_in_guest() and host_in_guest().oxygen is None)
        self.assertTrue(host_in_guest().sharing)
        self.assertEqual(len(guest.snapshot().members), 2)

        host.update(True, True, 0, 90)
        guest.update(False, True, None, None)
        wait_for(lambda: host_in_guest() and host_in_guest().oxygen == 90)
        host.update(False, True, 30, 60)
        wait_for(lambda: host_in_guest() and not host_in_guest().sharing)
        self.assertIsNone(host_in_guest().health)
        self.assertIsNone(host_in_guest().oxygen)

        guest.close()
        wait_for(lambda: len(host.snapshot().members) == 1)
        other = RoomSession("Wieder da", code)
        self.addCleanup(other.close)
        wait_for(lambda: len(host.snapshot().members) == 2)
        host.close()
        wait_for(lambda: other.snapshot().error)
        self.assertFalse(other.snapshot().members)

    @unittest.skipUnless(os.name == "nt", "Windows-Fenster")
    def test_two_windows_and_group_displays(self):
        from concurrent.futures import ThreadPoolExecutor
        import ctypes
        from ctypes import wintypes
        import tkinter as tk
        from types import SimpleNamespace
        from unittest.mock import patch

        import grpc

        from group_helper import GroupHelper
        from group_room import OVERLAY_OPACITY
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
        with patch("group_helper.live_setting_status", return_value="fehlt"):
            host = GroupHelper(root, response_type)
        guest = GroupHelper(guest_window, response_type)

        def host_row():
            return next((row for row in guest.group.rows if row.name == "Gastgeber"), None)

        try:
            host.group.name.set("Gastgeber")
            host.group.connect(True)
            wait_for(lambda: host.group.connected, root.update)
            guest.group.name.set("Zweitfenster")
            guest.group.code.set(host.group.code.get())
            guest.group.connect(False)
            wait_for(lambda: len(host.group.rows) == len(guest.group.rows) == 2, root.update)
            with patch("telemetry.ADDRESS", f"127.0.0.1:{port}"):
                host.query.set(True)
                host.toggle_reader()
            host.group.send.set(True)
            wait_for(lambda: host_row() and host_row().health == 80, root.update)
            self.assertFalse(host.activation_button.winfo_manager())
            guest.group.toggle_compact()
            guest.group.open_display(False)
            root.update()
            overlay = guest.group.windows[True]
            wait_for(lambda: overlay.attributes("-topmost"), root.update)
            self.assertTrue(overlay.overrideredirect())
            self.assertFalse(guest.group.windows[False].attributes("-topmost"))

            get_layered = ctypes.WinDLL("user32", use_last_error=True).GetLayeredWindowAttributes
            get_layered.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD),
                                    ctypes.POINTER(wintypes.BYTE), ctypes.POINTER(wintypes.DWORD))
            get_layered.restype = wintypes.BOOL
            key, alpha, flags = wintypes.DWORD(), wintypes.BYTE(), wintypes.DWORD()
            self.assertTrue(get_layered(window_handle(overlay), ctypes.byref(key),
                                        ctypes.byref(alpha), ctypes.byref(flags)))
            self.assertEqual(key.value, 0xFF00FF)
            self.assertEqual(flags.value & 3, 3)  # Color key and alpha are both active.
            self.assertAlmostEqual(alpha.value / 255, OVERLAY_OPACITY, delta=0.02)

            def click_through():
                return bool(get_window_long(window_handle(overlay), EX_STYLE) & CLICK_THROUGH)

            wait_for(click_through, root.update)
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
            guest.group.toggle_compact()
            root.update()
            self.assertEqual(overlay.state(), "withdrawn")
            guest.group.toggle_compact()
            root.update()
            self.assertIs(guest.group.windows[True], overlay)
            self.assertEqual((overlay.winfo_rootx(), overlay.winfo_rooty()), (x + 54, y + 37))
            self.assertTrue(click_through())

            for display in guest.group.windows.values():
                self.assertEqual(len(display.rows), 2)
                _, _, health, oxygen = display.rows[host_row().id]
                self.assertEqual((health.value, oxygen.value), (80, 50))
            host.group.send.set(False)
            wait_for(lambda: host_row() and host_row().health is None, root.update)
            for display in guest.group.windows.values():
                _, _, health, oxygen = display.rows[host_row().id]
                self.assertIsNone(health.value)
                self.assertIsNone(oxygen.value)
            self.assertFalse(failures)
        finally:
            guest.close()
            host.close()
            server.stop(0).wait()


if __name__ == "__main__":
    unittest.main()
