import ctypes
import sys
import threading
import unittest
from unittest.mock import patch

from genesis.training.power import SleepGuard, CONTINUOUS, SYSTEM_REQUIRED


class PowerTests(unittest.TestCase):
    @patch("genesis.training.power.sys.platform", "win32")
    @patch("genesis.training.power.set_execution_state")
    def test_pause_resume(self, api):
        guard = SleepGuard()
        for active in (True, True, False, True, False, False):
            guard.set_active(active)
        self.assertEqual([call.args[0] for call in api.call_args_list],
                         [0x80000001, 0x80000000] * 2)
        self.assertEqual(guard.status, "off")

    @patch("genesis.training.power.sys.platform", "win32")
    @patch("genesis.training.power.set_execution_state", side_effect=OSError())
    def test_failure(self, api):
        guard = SleepGuard()
        with self.assertLogs(level="ERROR"):
            guard.set_active(True)
        self.assertEqual(guard.status, "failed")

    @unittest.skipUnless(sys.platform == "win32", "Windows 전용 검사")
    def test_windows_thread(self):
        states = []

        def check():
            guard = SleepGuard()
            api = ctypes.WinDLL("kernel32").SetThreadExecutionState
            api.argtypes = [ctypes.c_uint32]
            api.restype = ctypes.c_uint32
            try:
                guard.set_active(True)
                states.append(api(CONTINUOUS | SYSTEM_REQUIRED))
                guard.set_active(False)
                states.append(api(CONTINUOUS))
            finally:
                api(CONTINUOUS)

        worker = threading.Thread(target=check)
        worker.start()
        worker.join(5)
        self.assertEqual(len(states), 2)
        self.assertEqual(states[0] & 3, SYSTEM_REQUIRED)
        self.assertEqual(states[1] & 3, 0)
        self.assertNotEqual(states[1], 0)
