"""학습 스레드의 Windows 자동 절전 방지 요청을 관리한다."""
import ctypes
import logging
import sys

CONTINUOUS = 0x80000000
SYSTEM_REQUIRED = 0x00000001


def set_execution_state(flags):
    function = ctypes.WinDLL("kernel32", use_last_error=True).SetThreadExecutionState
    function.argtypes = [ctypes.c_uint32]
    function.restype = ctypes.c_uint32
    if not function(flags):
        raise OSError("Windows가 전원 요청을 거부했습니다")


class SleepGuard:
    """설정과 해제 모두 요청을 만든 동일한 학습 스레드에서 실행한다."""
    def __init__(self):
        self.status = "off"

    def set_active(self, enabled):
        if sys.platform != "win32":
            self.status = "unsupported"
            return
        target = "on" if enabled else "off"
        if self.status == target:
            return
        try:
            set_execution_state(CONTINUOUS | SYSTEM_REQUIRED if enabled else CONTINUOUS)
            self.status = target
        except OSError:
            self.status = "failed"
            logging.exception("Windows 자동 절전 방지 요청 변경 실패")
