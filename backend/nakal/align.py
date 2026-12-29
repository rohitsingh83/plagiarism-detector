"""Smith-Waterman local alignment over words.

The dynamic programme biologists use to compare genes. It finds the best way to
line up part of one sentence with part of another when words were added,
dropped or replaced.
"""
from functools import lru_cache
from pathlib import Path

from .stem import stem
from .tfidf import STOP

SAME, STEM, SYNONYM = "same", "form", "synonym"
SCORES = {SAME: 2.0, STEM: 1.7, SYNONYM: 1.3}
COMMON = 0.6      # two equal little words ("the", "of") prove little
MISMATCH = -0.7
GAP = -0.35       # cheap, because rewording adds and drops many words
SYNONYM_FILE = Path(__file__).resolve().parents[2] / "data" / "synonyms.txt"


@lru_cache(maxsize=1)
def synonym_groups() -> dict[str, frozenset[int]]:
    groups: dict[str, set[int]] = {}
    if SYNONYM_FILE.exists():
        for n, line in enumerate(SYNONYM_FILE.read_text(encoding="utf-8").splitlines()):
            for w in line.split():
                groups.setdefault(stem(w), set()).add(n)
    return {w: frozenset(g) for w, g in groups.items()}


def related(w1: str, s1: str, w2: str, s2: str) -> str | None:
    if w1 == w2:
        return SAME
    if s1 == s2:
        return STEM
    g = synonym_groups()
    a = g.get(s1)
    if a and w1 not in STOP and w2 not in STOP and not a.isdisjoint(g.get(s2, ())):
        return SYNONYM
    return None


def align(words_a, stems_a, words_b, stems_b) -> list[tuple[int, int, str]]:
    """Matched word pairs (index in a, index in b, kind), in order. O(len(a) * len(b))."""
    n, m = len(words_a), len(words_b)
    score = [[0.0] * (m + 1) for _ in range(n + 1)]
    kinds = [[None] * (m + 1) for _ in range(n + 1)]
    best, end = 0.0, (0, 0)
    for i in range(1, n + 1):
        w, s, row, above = words_a[i - 1], stems_a[i - 1], score[i], score[i - 1]
        common = w in STOP
        for j in range(1, m + 1):
            kind = related(w, s, words_b[j - 1], stems_b[j - 1])
            gain = MISMATCH if kind is None else COMMON if common else SCORES[kind]
            v = max(0.0, above[j - 1] + gain, above[j] + GAP, row[j - 1] + GAP)
            row[j], kinds[i][j] = v, kind
            if v > best:
                best, end = v, (i, j)
    pairs, (i, j) = [], end
    while i and j and score[i][j] > 0:
        kind = kinds[i][j]
        gain = MISMATCH if kind is None else COMMON if words_a[i - 1] in STOP else SCORES[kind]
        if abs(score[i][j] - (score[i - 1][j - 1] + gain)) < 1e-9:
            if kind:
                pairs.append((i - 1, j - 1, kind))
            i, j = i - 1, j - 1
        elif abs(score[i][j] - (score[i - 1][j] + GAP)) < 1e-9:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]
