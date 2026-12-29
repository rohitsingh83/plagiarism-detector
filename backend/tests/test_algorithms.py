"""Every algorithm against a slower and simpler answer, on random input."""
import difflib
import random

import pytest
from nltk.stem.porter import PorterStemmer

from nakal.aho import AhoCorasick
from nakal.align import COMMON, GAP, MISMATCH, SCORES, align, related
from nakal.minhash import LSH, MinHasher, chance, estimate, jaccard
from nakal.search import ALGORITHMS, STEPS, code, prefix_table, rolling
from nakal.stem import porter
from nakal.suffix import SuffixAutomaton
from nakal.tfidf import STOP, SentenceIndex
from nakal.tiling import cover, maximal_runs, tile
from nakal.text import read
from nakal.union_find import UnionFind, strongest_links
from nakal.winnow import FingerprintIndex, fingerprints, shingle_hashes, winnow


def word(rng, n, letters="ab"):
    return "".join(rng.choice(letters) for _ in range(n))


def everywhere(t, p):
    return [i for i in range(len(t) - len(p) + 1) if t[i:i + len(p)] == p]


@pytest.mark.parametrize("name", ALGORITHMS)
def test_search_matches_slicing(name, rng):
    for _ in range(40):
        t, p = word(rng, rng.randint(0, 60)), word(rng, rng.randint(1, 6))
        assert ALGORITHMS[name](t, p) == everywhere(t, p)
        words, phrase = t.replace("", " ").split(), p.replace("", " ").split()
        assert ALGORITHMS[name](words, phrase) == everywhere(t, p)


@pytest.mark.parametrize("name", STEPS)
def test_steps_agree_with_the_real_search(name, rng):
    for _ in range(20):
        t, p = word(rng, 50, "abc"), word(rng, rng.randint(1, 4), "abc")
        steps = list(STEPS[name](t, p))
        assert [i for i, _, kind in steps if kind == "found"] == everywhere(t, p)
        for i, j, kind in steps:
            if kind in ("same", "different"):
                assert (t[i + j] == p[j]) == (kind == "same")


@pytest.mark.parametrize("name", ALGORITHMS)
def test_search_edges(name):
    f = ALGORITHMS[name]
    assert f("", "a") == [] and f("abc", "") == [] and f("a", "ab") == [] and f("aaaa", "aa") == [0, 1, 2]


def test_kmp_compares_each_symbol_at_most_twice():
    t, p = "a" * 200, "a" * 20 + "b"
    count = {n: sum(k in ("same", "different") for *_, k in STEPS[n](t, p)) for n in ("naive", "kmp")}
    assert count["kmp"] <= 2 * len(t)
    assert count["naive"] > 15 * len(t)


def test_prefix_table():
    assert prefix_table("abacabab") == [0, 0, 1, 0, 1, 2, 3, 2]


def test_rolling_hash_equals_hash_from_scratch(rng):
    codes = [rng.randrange(1 << 60) for _ in range(40)]
    for w in (1, 5, 40):
        assert list(rolling(codes, w)) == [next(rolling(codes[i:i + w], w)) for i in range(41 - w)]
    assert list(rolling(codes, 41)) == []


def test_aho_corasick(rng):
    for _ in range(20):
        t = word(rng, 60)
        patterns = {word(rng, rng.randint(1, 5)) for _ in range(6)}
        want = sorted((i, i + len(p)) for p in patterns for i in everywhere(t, p))
        assert sorted(AhoCorasick(patterns).find(t)) == want


def test_suffix_automaton_longest_run(rng):
    for _ in range(20):
        a, b = word(rng, 40, "abc"), word(rng, 40, "abc")
        i, j, n = SuffixAutomaton(a).longest_common(b)
        assert a[i:i + n] == b[j:j + n]
        assert n == difflib.SequenceMatcher(None, a, b, False).find_longest_match().size
        assert len(SuffixAutomaton(a).next) < 2 * len(a)


def test_winnow_equals_the_minimum_of_each_window(rng):
    hashes = [rng.randrange(30) for _ in range(80)]
    for w in (1, 4, 9):
        slow = {max(range(i, i + w), key=lambda x: (-hashes[x], x)) for i in range(len(hashes) - w + 1)}
        assert [i for i, _ in winnow(hashes, w)] == sorted(slow)


def test_winnow_guarantee(rng):
    """Any shared run of t words leaves a shared fingerprint, whatever surrounds it."""
    def noise(n):
        return [str(rng.random()) for _ in range(n)]
    k, t = 4, 7
    shared = [f"w{i}" for i in range(t)]
    a, b = (noise(rng.randint(0, 30)) + shared + noise(rng.randint(0, 30)) for _ in range(2))
    assert {h for _, h in fingerprints(a, k, t)} & {h for _, h in fingerprints(b, k, t)}


def test_winnow_keeps_about_the_expected_share():
    rng = random.Random(1)
    n, w = 20_000, 9
    kept = len(winnow([rng.getrandbits(60) for _ in range(n)], w))
    assert kept / n == pytest.approx(2 / (w + 1), rel=0.05)


def test_fingerprint_index_forgets_a_removed_document():
    index = FingerprintIndex()
    text = "one two three four five six seven eight nine ten".split()
    index.add("a", text)
    index.add("b", text)
    index.remove("a")
    assert {d for _, d, _ in index.hits(text)} == {"b"}
    index.remove("b")
    assert not index.at


def test_minhash_estimates_jaccard(rng):
    hasher = MinHasher(400)
    pool = [rng.getrandbits(62) for _ in range(400)]
    a, b = set(pool[:300]), set(pool[rng.randint(0, 250):])
    assert estimate(hasher.signature(a), hasher.signature(b)) == pytest.approx(jaccard(a, b), abs=0.12)


def test_lsh_finds_twins_and_skips_strangers():
    rng, hasher, lsh = random.Random(3), MinHasher(100), LSH(20, 5)
    sets = [{rng.getrandbits(62) for _ in range(200)} for _ in range(60)]
    sets.append(set(list(sets[0])[:190]))
    for i, s in enumerate(sets):
        lsh.add(i, hasher.signature(s))
    assert lsh.pairs() == {(0, 60)}
    lsh.remove(60)
    assert lsh.pairs() == set()


def test_lsh_curve_matches_simulation():
    rng, hits = random.Random(5), 0
    for _ in range(4000):
        hits += any(all(rng.random() < 0.6 for _ in range(4)) for _ in range(10))
    assert hits / 4000 == pytest.approx(chance(0.6, 10, 4), abs=0.03)


def test_tiles_are_equal_separate_and_long(rng):
    a, b = word(rng, 60, "abc"), word(rng, 60, "abc")
    seen_a, seen_b = set(), set()
    for i, j, n in tile(a, b, 3):
        assert n >= 3 and a[i:i + n] == b[j:j + n]
        assert seen_a.isdisjoint(range(i, i + n)) and seen_b.isdisjoint(range(j, j + n))
        seen_a |= set(range(i, i + n))
        seen_b |= set(range(j, j + n))
    # Nothing long enough is left over.
    left_a = "".join(c if i not in seen_a else "1" for i, c in enumerate(a))
    left_b = "".join(c if i not in seen_b else "2" for i, c in enumerate(b))
    assert difflib.SequenceMatcher(None, left_a, left_b, False).find_longest_match().size < 3


def test_maximal_runs(rng):
    a, b = word(rng, 40), word(rng, 40)
    want = set()
    for i in range(40):
        for j in range(40):
            if i and j and a[i - 1] == b[j - 1]:
                continue
            n = 0
            while i + n < 40 and j + n < 40 and a[i + n] == b[j + n]:
                n += 1
            if n >= 4:
                want.add((i, j, n))
    assert set(maximal_runs(a, b, 4)) == want


def test_cover_survives_moved_paragraphs():
    a, b = "abcdefgh" + "stuvwxyz", "stuvwxyz" + "abcdefgh"
    assert sum(n for _, _, n in tile(a, b, 4)) == 16
    assert cover([], 5, 3) == []


def test_alignment_has_the_best_score(rng):
    vocab = "solar energy the of light heat sun power".split()
    a, b = ([rng.choice(vocab) for _ in range(rng.randint(1, 12))] for _ in range(2))
    sa, sb = [porter(w) for w in a], [porter(w) for w in b]

    def gain(i, j):
        kind = related(a[i], sa[i], b[j], sb[j])
        return MISMATCH if kind is None else COMMON if a[i] in STOP else SCORES[kind]

    best = {}
    for i in range(len(a) + 1):
        for j in range(len(b) + 1):
            best[i, j] = 0 if not i or not j else max(
                0, best[i - 1, j - 1] + gain(i - 1, j - 1), best[i - 1, j] + GAP, best[i, j - 1] + GAP)
    pairs = align(a, sa, b, sb)
    assert all(x[0] < y[0] and x[1] < y[1] for x, y in zip(pairs, pairs[1:]))
    # Score the returned pairs again. Between two pairs, take mismatches or gaps, whichever is cheaper.
    total = sum(gain(i, j) for i, j, _ in pairs)
    for (i, j, _), (x, y, _) in zip(pairs, pairs[1:]):
        p, q = x - i - 1, y - j - 1
        total += max(m * MISMATCH + (p + q - 2 * m) * GAP for m in range(min(p, q) + 1))
    assert total == pytest.approx(max(best.values()))


def test_stemmer_matches_nltk():
    nltk = PorterStemmer(mode=PorterStemmer.ORIGINAL_ALGORITHM)
    from nakal.align import SYNONYM_FILE
    words = sorted({w for line in SYNONYM_FILE.read_text().splitlines() for w in line.split()})
    assert len(words) > 15_000
    wrong = [(w, porter(w), nltk.stem(w)) for w in words if len(w) > 2 and porter(w) != nltk.stem(w)]
    assert wrong == []


def test_sentence_index_prefers_the_sentence_with_the_rare_words():
    index = SentenceIndex()
    index.add("a", read("The cat sat on the mat. Photosynthesis happens in the chloroplast. The dog ran home."))
    index.add("b", read("The cat ran to the dog. The mat was red."))
    q = read("A chloroplast is where photosynthesis happens")
    assert index.query(q.words, q.stems)[0][1:] == ("a", 1)
    index.remove("a")
    assert all(d == "b" for _, d, _ in index.query(q.words, q.stems))


def test_union_find_and_forest(rng):
    n = 12
    edges = [(a, b, rng.randint(1, 100)) for a in range(n) for b in range(a) if rng.random() < 0.15]
    tree, groups = strongest_links(range(n), edges)
    for cut in (0, 30, 60):
        # The forest gives the same groups as the full graph at every cut-off.
        full, slim = UnionFind(range(n)), UnionFind(range(n))
        for a, b, w in edges:
            if w >= cut:
                full.union(a, b)
        for a, b, w in tree:
            if w >= cut:
                slim.union(a, b)
        assert sorted(map(sorted, full.groups())) == sorted(map(sorted, slim.groups()))
    assert len(tree) == n - len(groups)


def test_word_codes_are_stable():
    assert code("a") == 97 and code("solar") == code("sol" + "ar") != code("lunar")
    assert shingle_hashes(["a", "b"], 3) == []
