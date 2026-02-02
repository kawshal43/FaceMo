# facemo/utils/math_utils.py
def clamp(x: float, lo: float, hi: float) -> float:
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x


def clamp01(x: float) -> float:
    return clamp(x, 0.0, 1.0)


def clamp11(x: float) -> float:
    return clamp(x, -1.0, 1.0)
