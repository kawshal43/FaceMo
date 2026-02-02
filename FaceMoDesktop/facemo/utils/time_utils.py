# facemo/utils/time_utils.py
import time

def now_ms() -> int:
    return int(time.time() * 1000)
