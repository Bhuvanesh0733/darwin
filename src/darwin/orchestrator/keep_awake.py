import ctypes
import sys

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

def set_keep_awake(active: bool) -> bool:
    if sys.platform != "win32":
        return False
    
    kernel32 = getattr(ctypes, "windll", None)
    if kernel32 is None:
        return False
    
    flags = ES_CONTINUOUS | ES_SYSTEM_REQUIRED if active else ES_CONTINUOUS
    kernel32.kernel32.SetThreadExecutionState(flags)
    return True

class KeepAwakeGuard:
    def __enter__(self):
        set_keep_awake(True)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        set_keep_awake(False)
