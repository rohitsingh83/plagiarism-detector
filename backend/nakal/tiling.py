"""Greedy string tiling with Rabin-Karp seeds (Wise, 1993), the method behind JPlag.

Cover two sequences with the longest shared runs, longest first, using each
position once. Moving a paragraph or a function does not hide it, because each
tile is matched on its own.
"""
import heapq
from collections import defaultdict
from collections.abc import Sequence

from .search import code, rolling


def maximal_runs(a: Sequence, b: Sequence, least: int) -> list[tuple[int, int, int]]:
    """Every (start in a, start in b, length >= least) that cannot be made longer."""
    at = defaultdict(list)
    for j, h in enumerate(rolling([code(x) for x in b], least)):
        at[h].append(j)
    runs = []
    reach = {}   # diagonal -> where the last run on it ended, so that no run is walked twice
    for i, h in enumerate(rolling([code(x) for x in a], least)):
        for j in at.get(h, ()):
            if reach.get(i - j, -1) > i or a[i:i + least] != b[j:j + least]:
                continue
            n = least
            while i + n < len(a) and j + n < len(b) and a[i + n] == b[j + n]:
                n += 1
            reach[i - j] = i + n
            runs.append((i, j, n))
    return runs


def cover(runs, length_a: int, least: int, lengths_b: dict | None = None) -> list[tuple]:
    """Pick non-overlapping runs, longest first.

    A run is (start in a, start in b, length, source). A position in `a` is used
    once. Give `lengths_b` (source -> length) to use each source position once too.
    """
    heap = [(-n, i, j, s) for i, j, n, s in runs]
    heapq.heapify(heap)
    used_a = bytearray(length_a)
    used_b = {s: bytearray(n) for s, n in (lengths_b or {}).items()}
    tiles = []
    while heap:
        n, i, j, s = heapq.heappop(heap)
        n, taken = -n, used_b.get(s)
        free = [not used_a[i + x] and not (taken and taken[j + x]) for x in range(n)]
        if all(free):
            tiles.append((i, j, n, s))
            used_a[i:i + n] = b"\1" * n
            if taken:
                taken[j:j + n] = b"\1" * n
            continue
        # Part of this run is taken: put the free pieces back and look again later.
        x = 0
        while x < n:
            y = x
            while y < n and free[y]:
                y += 1
            if y - x >= least:
                heapq.heappush(heap, (x - y, i + x, j + x, s))
            x = y + 1
    return sorted(tiles)


def tile(a: Sequence, b: Sequence, least: int) -> list[tuple[int, int, int]]:
    """Greedy string tiling of two sequences."""
    runs = [(*r, "") for r in maximal_runs(a, b, least)]
    return [t[:3] for t in cover(runs, len(a), least, {"": len(b)})]
