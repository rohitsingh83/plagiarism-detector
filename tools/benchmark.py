"""Time the algorithms and print the tables in the README.

    python tools/benchmark.py
"""
import random
import sys
import time
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from nakal.minhash import LSH, MinHasher, jaccard     # noqa: E402
from nakal.search import ALGORITHMS, STEPS            # noqa: E402
from nakal.text import read                           # noqa: E402
from nakal.winnow import shingle_hashes, winnow       # noqa: E402

NAMES = {"naive": "Naive", "kmp": "KMP", "rabin_karp": "Rabin-Karp", "horspool": "Horspool"}


def clock(f, *args):
    start = time.perf_counter()
    out = f(*args)
    return out, 1000 * (time.perf_counter() - start)


library = " ".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "data/library").glob("[a-g]*.txt")))[:300_000].lower()
cases = {"English text": (library, "concentration gradients across membranes"),
         "Worst case (aaa...)": ("a" * 100_000, "a" * 200 + "b")}
print("| Search | " + " | ".join(f"{c}: symbols compared | time" for c in cases) + " |")
print("|---|" + "---:|---:|" * len(cases))
for name, f in ALGORITHMS.items():
    row = []
    for t, p in cases.values():
        found, ms = clock(f, t, p)
        assert found == ALGORITHMS["kmp"](t, p)
        # Steps are counted on a smaller piece in the worst case, then scaled up.
        part = t if t is library else t[:4000]
        compared = sum(k in ("same", "different") for *_, k in STEPS[name](part, p)) if name != "rabin_karp" \
            else len(found) * len(p)    # it compares hashes, and symbols only when the hashes agree
        row += [f"{round(compared * len(t) / len(part)):,}", f"{ms:.0f} ms"]
    print(f"| {NAMES[name]} | " + " | ".join(row) + " |")

print("\n| Window | Winnowing with a deque | Taking min() of every window | Hashes kept |")
print("|---:|---:|---:|---:|")
hashes = shingle_hashes(read(library).words, 5)
for w in (4, 16, 64):
    kept, fast = clock(winnow, hashes, w)
    slow, brute = clock(lambda: {max(range(i, i + w), key=lambda x: (-hashes[x], x)) for i in range(len(hashes) - w + 1)})
    assert slow == {i for i, _ in kept}
    print(f"| {w} | {fast:.0f} ms | {brute:.0f} ms | {len(kept) / len(hashes):.0%} |")

print("\n| Documents | Pairs | Pairs compared after LSH | Compare all | MinHash and LSH | Planted copies found |")
print("|---:|---:|---:|---:|---:|---:|")
rnd, hasher = random.Random(4), MinHasher(100)
words = read(library).stems
for n in (100, 400, 1000):
    sets = []
    for i in range(n):
        start = rnd.randrange(len(words) - 300)
        text = words[start:start + 250]
        if i % 10 == 9:   # every tenth document copies the one before it and changes 5% of the words
            text = [w if rnd.random() > 0.05 else "changed" + str(rnd.random()) for w in last]
        last = text
        sets.append(set(shingle_hashes(text, 3)))
    truth, slow = clock(lambda: {(a, b) for a, b in combinations(range(n), 2) if jaccard(sets[a], sets[b]) >= 0.5})

    def fast():
        lsh = LSH(20, 5)
        for i, s in enumerate(sets):
            lsh.add(i, hasher.signature(s))
        pairs = lsh.pairs()
        return pairs, {p for p in pairs if jaccard(sets[p[0]], sets[p[1]]) >= 0.5}
    (pairs, found), quick = clock(fast)
    planted = {(i - 1, i) for i in range(9, n, 10)}
    print(f"| {n:,} | {n * (n - 1) // 2:,} | {len(pairs):,} | {slow:,.0f} ms | {quick:,.0f} ms | {len(found & planted)} of {len(planted)} |")
