"""FNV-1a, a short and well-known string hash. Python's own hash() changes on every run."""


def text_hash(s: str) -> int:
    h = 0xCBF29CE484222325
    for byte in s.encode():
        h = (h ^ byte) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return h
