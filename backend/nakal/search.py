"""Find a pattern in a sequence: naive, KMP, Rabin-Karp and Boyer-Moore-Horspool.

All four work on a string or on a list of words, and return every start
position. Each also has a `*_steps` twin that yields what it does, one
comparison at a time, for the Lab page.
"""
from collections.abc import Iterator, Sequence
from functools import lru_cache

MOD = (1 << 61) - 1   # a Mersenne prime, so two different windows almost never share a hash
BASE = 1_000_003


def prefix_table(p: Sequence) -> list[int]:
    """table[i] = length of the longest proper prefix of p[:i+1] that is also its suffix."""
    table = [0] * len(p)
    k = 0
    for i in range(1, len(p)):
        while k and p[i] != p[k]:
            k = table[k - 1]
        if p[i] == p[k]:
            k += 1
        table[i] = k
    return table


def naive(t: Sequence, p: Sequence) -> list[int]:
    n, m = len(t), len(p)
    found = []
    for i in range(n - m + 1 if m else 0):
        j = 0
        while j < m and t[i + j] == p[j]:
            j += 1
        if j == m:
            found.append(i)
    return found


def kmp(t: Sequence, p: Sequence) -> list[int]:
    """Knuth-Morris-Pratt. Never moves backwards in the text: O(n + m)."""
    if not p:
        return []
    table, found, j = prefix_table(p), [], 0
    for i, c in enumerate(t):
        while j and c != p[j]:
            j = table[j - 1]
        if c == p[j]:
            j += 1
        if j == len(p):
            found.append(i - j + 1)
            j = table[j - 1]
    return found


@lru_cache(maxsize=300_000)
def code(symbol) -> int:
    """A number for one symbol: its code point, or a hash of the whole word."""
    if len(symbol) == 1:
        return ord(symbol)
    h = 0
    for c in symbol:
        h = (h * BASE + ord(c) + 1) % MOD
    return h


def rolling(codes: Sequence[int], w: int) -> Iterator[int]:
    """Hash of every window of w codes. Each step drops one code and adds one: O(1)."""
    if w <= 0 or len(codes) < w:
        return
    top = pow(BASE, w - 1, MOD)
    h = 0
    for c in codes[:w]:
        h = (h * BASE + c) % MOD
    yield h
    for i in range(w, len(codes)):
        h = ((h - codes[i - w] * top) * BASE + codes[i]) % MOD
        yield h


def rabin_karp(t: Sequence, p: Sequence) -> list[int]:
    """Compare hashes first, and check the symbols only when the hashes agree."""
    m = len(p)
    if not m or len(t) < m:
        return []
    want = next(rolling([code(c) for c in p], m))
    return [i for i, h in enumerate(rolling([code(c) for c in t], m)) if h == want and t[i:i + m] == p]


def horspool(t: Sequence, p: Sequence) -> list[int]:
    """Compare from the right, then jump by how far the last symbol is from the pattern's end."""
    n, m = len(t), len(p)
    if not m:
        return []
    jump = {c: m - 1 - i for i, c in enumerate(p[:-1])}
    found, i = [], 0
    while i <= n - m:
        j = m - 1
        while j >= 0 and t[i + j] == p[j]:
            j -= 1
        if j < 0:
            found.append(i)
        i += jump.get(t[i + m - 1], m)
    return found


ALGORITHMS = {"naive": naive, "kmp": kmp, "rabin_karp": rabin_karp, "horspool": horspool}

# --- The same algorithms, one step at a time -------------------------------------------------
# A step is (shift, pattern index or None, kind). `shift` is where the pattern sits under the
# text. Kinds: "same", "different", "found", and for Rabin-Karp "hash" and "hash-hit".


def naive_steps(t, p):
    for i in range(len(t) - len(p) + 1):
        for j in range(len(p)):
            if t[i + j] != p[j]:
                yield i, j, "different"
                break
            yield i, j, "same"
        else:
            yield i, None, "found"


def kmp_steps(t, p):
    table, i, j = prefix_table(p), 0, 0
    while i < len(t):
        if t[i] == p[j]:
            yield i - j, j, "same"
            i, j = i + 1, j + 1
            if j == len(p):
                yield i - j, None, "found"
                j = table[j - 1]
        else:
            yield i - j, j, "different"
            if j:
                j = table[j - 1]
            else:
                i += 1


def rabin_karp_steps(t, p, mod=101, base=31):
    """Uses a tiny modulus so that false alarms are common enough to see."""
    m = len(p)

    def h(s):
        x = 0
        for c in s:
            x = (x * base + ord(c)) % mod
        return x

    want = h(p)
    for i in range(len(t) - m + 1):
        if h(t[i:i + m]) != want:   # recomputed here for clarity; rolling() does it in O(1)
            yield i, None, "hash"
            continue
        yield i, None, "hash-hit"
        for j in range(m):
            if t[i + j] != p[j]:
                yield i, j, "different"
                break
            yield i, j, "same"
        else:
            yield i, None, "found"


def horspool_steps(t, p):
    m = len(p)
    jump = {c: m - 1 - i for i, c in enumerate(p[:-1])}
    i = 0
    while i <= len(t) - m:
        for j in range(m - 1, -1, -1):
            if t[i + j] != p[j]:
                yield i, j, "different"
                break
            yield i, j, "same"
        else:
            yield i, None, "found"
        i += jump.get(t[i + m - 1], m)


STEPS = {"naive": naive_steps, "kmp": kmp_steps, "rabin_karp": rabin_karp_steps, "horspool": horspool_steps}
