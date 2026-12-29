"""Winnowing (Schleimer, Wilkerson and Aiken, 2003), the method behind MOSS.

Hash every run of k words, slide a window over the hashes and keep the smallest
in each window. This keeps a fraction of the hashes and still guarantees that
any shared run of `t` words or more leaves at least one shared fingerprint.
"""
from collections import defaultdict, deque
from collections.abc import Sequence

from .search import code, rolling


def mix(h: int) -> int:
    """Scramble the bits, so that "smallest hash" is a random choice and not alphabetical."""
    h = (h ^ (h >> 30)) * 0xBF58476D1CE4E5B9 & 0xFFFFFFFFFFFFFFFF
    h = (h ^ (h >> 27)) * 0x94D049BB133111EB & 0xFFFFFFFFFFFFFFFF
    return h ^ (h >> 31)


def shingle_hashes(symbols: Sequence[str], k: int) -> list[int]:
    return [mix(h) for h in rolling([code(s) for s in symbols], k)]


def winnow(hashes: Sequence[int], w: int) -> list[tuple[int, int]]:
    """(position, hash) of the rightmost smallest hash in every window of w.

    A deque holds the candidates in rising order, so each hash enters and leaves
    once and the pass is O(n). Taking min() of each window would be O(n * w).
    """
    if not hashes:
        return []
    w = min(w, len(hashes))
    queue, kept = deque(), []
    for i, h in enumerate(hashes):
        while queue and hashes[queue[-1]] >= h:
            queue.pop()
        queue.append(i)
        if queue[0] <= i - w:
            queue.popleft()
        if i >= w - 1 and (not kept or kept[-1][0] != queue[0]):
            kept.append((queue[0], hashes[queue[0]]))
    return kept


def fingerprints(symbols: Sequence[str], k: int, t: int) -> list[tuple[int, int]]:
    return winnow(shingle_hashes(symbols, k), t - k + 1)


class FingerprintIndex:
    """hash -> where it occurs. Adding or removing one document does not rebuild the rest."""

    def __init__(self, k: int = 4, t: int = 7):
        self.k, self.t = k, t
        self.at: dict[int, list[tuple[str, int]]] = defaultdict(list)
        self.of: dict[str, list[int]] = {}

    def add(self, doc_id: str, symbols: Sequence[str]) -> None:
        prints = fingerprints(symbols, self.k, self.t)
        self.of[doc_id] = [h for _, h in prints]
        for pos, h in prints:
            self.at[h].append((doc_id, pos))

    def remove(self, doc_id: str) -> None:
        for h in set(self.of.pop(doc_id, ())):
            left = [x for x in self.at[h] if x[0] != doc_id]
            if left:
                self.at[h] = left
            else:
                del self.at[h]

    def hits(self, symbols: Sequence[str]) -> list[tuple[int, str, int]]:
        """(position in symbols, document, position in document) for every shared fingerprint."""
        return [(pos, d, q) for pos, h in fingerprints(symbols, self.k, self.t) for d, q in self.at.get(h, ())]
