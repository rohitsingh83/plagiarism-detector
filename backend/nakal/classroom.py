"""Compare every submission in a class with every other, without comparing every pair.

MinHash with LSH and shared fingerprints propose the pairs worth reading. The
rest are never compared. A maximum spanning forest of the results then gives
the groups at any cut-off: drop its links below the cut-off and see what stays
connected.
"""
from .code import LEAST, Program, compare
from .detect import RUN, Corpus, Match, check
from .minhash import LSH, MinHasher
from .suffix import SuffixAutomaton
from .text import Doc
from .union_find import strongest_links
from .winnow import FingerprintIndex, shingle_hashes

HASHER = MinHasher(n=100)
BANDS, ROWS = 50, 2       # keen on purpose: a missed pair is worse than an extra check


def candidates(sequences: dict[str, list[str]], k: int, t: int) -> set[tuple[str, str]]:
    """Pairs that share a fingerprint or land in one LSH bucket."""
    lsh, prints = LSH(BANDS, ROWS), FingerprintIndex(k, t)
    for name, symbols in sequences.items():
        if len(symbols) >= 2:
            lsh.add(name, HASHER.signature(shingle_hashes(symbols, 2)))
        prints.add(name, symbols)
    found = lsh.pairs()
    for places in prints.at.values():
        names = sorted({d for d, _ in places})
        found |= {(a, b) for i, a in enumerate(names) for b in names[i + 1:]}
    return found


def essays(docs: dict[str, Doc], question: list[Doc] = ()) -> dict:
    corpus = Corpus()
    for name, d in docs.items():
        corpus.add(name, d)
    pairs, automata = [], {}
    todo = candidates({n: d.stems for n, d in docs.items()}, 4, RUN)
    for a, b in sorted(todo):
        one, two = check(docs[a], corpus, {b}, question), check(docs[b], corpus, {a}, question)
        if one.score or two.score:
            # Show the direction that explains more.
            flip = two.score > one.score
            best = two if flip else one
            x, y = (b, a) if flip else (a, b)
            if y not in automata:
                automata[y] = SuffixAutomaton(docs[y].words)
            _, _, longest = automata[y].longest_common(docs[x].words)
            pairs.append({"a": x, "b": y, "score": best.score, "back": min(one.score, two.score), "longest": longest,
                          "matches": best.matches})
    return _finish(docs, pairs, len(todo))


def programs(files: dict[str, Program], starter: Program | None = None) -> dict:
    pairs = []
    todo = candidates({n: p.symbols for n, p in files.items()}, 5, LEAST + 1)
    for a, b in sorted(todo):
        value, tiles = compare(files[a], files[b], starter)
        if tiles:
            matches = [Match("copied", b, i, i + n, j, j + n, 1.0) for i, j, n in tiles]
            pairs.append({"a": a, "b": b, "score": round(100 * value), "back": round(100 * value),
                          "longest": max(n for _, _, n in tiles), "matches": matches})
    return _finish(files, pairs, len(todo))


def _finish(items, pairs, compared) -> dict:
    pairs.sort(key=lambda p: -p["score"])
    tree, _ = strongest_links(items, [(p["a"], p["b"], p["score"]) for p in pairs])
    n = len(items)
    return {"pairs": pairs, "tree": tree, "compared": compared, "possible": n * (n - 1) // 2}
