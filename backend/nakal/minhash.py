"""MinHash and locality-sensitive hashing: find similar pairs without comparing all pairs.

For a random hash function, the chance that two sets have the same smallest
hash equals their Jaccard similarity. A signature of n such minimums is a small
sample of the whole set. LSH cuts it into bands and puts documents that agree
on a whole band into the same bucket, so only bucket mates are compared.
"""
import random
from collections import defaultdict
from collections.abc import Iterable

import numpy as np

PRIME = 4_294_967_311   # the first prime above 2**32


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a or b else 0.0


class MinHasher:
    def __init__(self, n: int = 100, seed: int = 7):
        r = random.Random(seed)
        self.n = n
        # a stays below 2**31 so that a * x + b fits in 64 bits. NumPy only does the arithmetic.
        self.a = np.array([r.randrange(1, 1 << 31) for _ in range(n)], dtype=np.uint64)[:, None]
        self.b = np.array([r.randrange(PRIME) for _ in range(n)], dtype=np.uint64)[:, None]

    def signature(self, hashes: Iterable[int]) -> np.ndarray:
        x = np.array([h & 0xFFFFFFFF for h in hashes], dtype=np.uint64)
        if not len(x):
            return np.full(self.n, PRIME, dtype=np.uint64)
        return ((self.a * x + self.b) % np.uint64(PRIME)).min(axis=1)


def estimate(s1: np.ndarray, s2: np.ndarray) -> float:
    return float((s1 == s2).mean())


def chance(similarity: float, bands: int, rows: int) -> float:
    """Probability that LSH proposes a pair with this Jaccard similarity."""
    return 1 - (1 - similarity ** rows) ** bands


class LSH:
    def __init__(self, bands: int = 25, rows: int = 4):
        self.bands, self.rows = bands, rows
        self.tables = [defaultdict(set) for _ in range(bands)]
        self.sigs: dict = {}

    def _keys(self, sig):
        r = self.rows
        return [sig[b * r:(b + 1) * r].tobytes() for b in range(self.bands)]

    def add(self, key, sig: np.ndarray) -> None:
        self.remove(key)
        self.sigs[key] = sig
        for table, k in zip(self.tables, self._keys(sig)):
            table[k].add(key)

    def remove(self, key) -> None:
        sig = self.sigs.pop(key, None)
        if sig is None:
            return
        for table, k in zip(self.tables, self._keys(sig)):
            table[k].discard(key)
            if not table[k]:
                del table[k]

    def query(self, sig: np.ndarray) -> set:
        found = set()
        for table, k in zip(self.tables, self._keys(sig)):
            found |= table.get(k, set())
        return found

    def pairs(self) -> set[tuple]:
        return {tuple(sorted((a, b))) for table in self.tables for bucket in table.values()
                for a in bucket for b in bucket if a != b}
