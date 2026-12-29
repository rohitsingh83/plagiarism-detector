"""The detector: find copied, edited and reworded passages, and add them up.

1. Fingerprints pick the sources worth reading closely.
2. Rabin-Karp tiling finds every run of at least RUN words that is identical.
3. For what is left, TF-IDF finds the closest source sentences, and
   Smith-Waterman decides whether each was edited, reworded or is unrelated.
4. The score is the share of the submission's words with evidence against them.
"""
from collections import Counter
from dataclasses import dataclass, field

from .aho import AhoCorasick
from .align import SAME, align, related
from .text import Doc
from .tfidf import STOP, SentenceIndex
from .tiling import cover, maximal_runs
from .winnow import FingerprintIndex

RUN = 7              # shortest identical run that counts as copied
GAP = 3              # copied runs this close together are one passage
EDGE = 3             # a run may end this far into the next sentence by chance
SOURCES = 12         # sources read closely
REWORDED = 0.54      # least likeness for a reworded sentence, see tools/evaluate.py
EDITED = 0.62        # share of words kept in place that makes it "edited"
MIN_RARE = 5         # a match needs this many meaningful words in common
WEIGHT = {"copied": 1.0, "edited": 0.9, "reworded": 0.6, "quoted": 0.5, "cited": 0.0}


@dataclass
class Match:
    kind: str                     # copied, edited, reworded, quoted or cited
    source: str
    a: int                        # words a to b of the submission
    b: int
    sa: int                       # words sa to sb of the source
    sb: int
    likeness: float
    pairs: list = field(default_factory=list)   # (word, source word, same | form | synonym)
    note: str = ""


@dataclass
class Result:
    matches: list[Match]
    ignored: list[tuple[int, int]]
    score: int
    words: Counter                # kind -> number of words


class Corpus:
    """Documents with the two indexes the detector needs."""

    def __init__(self):
        self.docs: dict[str, Doc] = {}
        self.prints = FingerprintIndex(k=4, t=RUN)
        self.sentences = SentenceIndex()

    def add(self, doc_id: str, doc: Doc) -> None:
        self.remove(doc_id)
        self.docs[doc_id] = doc
        self.prints.add(doc_id, doc.words)
        self.sentences.add(doc_id, doc)

    def remove(self, doc_id: str) -> None:
        if self.docs.pop(doc_id, None) is not None:
            self.prints.remove(doc_id)
            self.sentences.remove(doc_id)


def check(q: Doc, corpus: Corpus, only: set[str] | None = None, ignore: list[Doc] = ()) -> Result:
    """Compare a submission with the corpus, or with the documents named in `only`."""
    skip = bytearray(len(q))
    ignored = _ignored(q, ignore)
    for a, b in ignored:
        skip[a:b] = b"\1" * (b - a)

    matches = _copied(q, corpus, only, skip)
    taken = bytearray(skip)
    for m in matches:
        taken[m.a:m.b] = b"\1" * (m.b - m.a)
    reworded = _reworded(q, corpus, only, taken, matches)
    matches += reworded
    matches.sort(key=lambda m: m.a)
    for m in matches:
        _credit(q, m)

    words = Counter()
    for m in matches:
        words[m.kind] += m.b - m.a - sum(skip[m.a:m.b])
    total = len(q) - sum(skip)
    points = sum(WEIGHT[k] * n for k, n in words.items())
    return Result(matches, ignored, round(100 * points / total) if total else 0, words)


def _ignored(q: Doc, phrases: list[Doc]) -> list[tuple[int, int]]:
    """Where the submission repeats text the teacher said to skip, sentence by sentence."""
    patterns = [p.words[a:b] for p in phrases for a, b in p.sentences]
    out: list[tuple[int, int]] = []
    for a, b in sorted(AhoCorasick(patterns).find(q.words)):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def _copied(q, corpus, only, skip) -> list[Match]:
    votes = Counter(d for _, d, _ in corpus.prints.hits(q.words) if only is None or d in only)
    runs = []
    for source, _ in votes.most_common(SOURCES):
        runs += [(*r, source) for r in maximal_runs(q.words, corpus.docs[source].words, RUN)]
    # Words the teacher chose to ignore are cut out of the runs before tiling.
    runs = [piece for r in runs for piece in _without(r, skip)]
    tiles = [_trim(q, *t) for t in cover(runs, len(q), RUN)]

    matches: list[Match] = []
    for i, j, n, source in tiles:
        last = matches[-1] if matches else None
        if last and last.source == source and 0 <= i - last.b <= GAP and 0 <= j - last.sb <= GAP:
            last.b, last.sb = i + n, j + n
            last.pairs += [(i + x, j + x, SAME) for x in range(n)]
        else:
            matches.append(Match("copied", source, i, i + n, j, j + n, 1.0, [(i + x, j + x, SAME) for x in range(n)]))
    for m in matches:
        m.likeness = len(m.pairs) / max(m.b - m.a, m.sb - m.sa)
        if m.likeness < 0.92:
            m.kind = "edited"
    return matches


def _trim(q: Doc, i: int, j: int, n: int, source: str) -> tuple[int, int, int, str]:
    """Drop up to EDGE words that spill into the next or previous sentence by chance."""
    starts = [a for a, _ in q.sentences]
    head = next((a - i for a in starts if 0 < a - i <= EDGE), 0)
    if n - head >= RUN:
        i, j, n = i + head, j + head, n - head
    tail = next((i + n - a for a in starts if 0 < i + n - a <= EDGE), 0)
    if n - tail >= RUN:
        n -= tail
    return i, j, n, source


def _without(run, skip):
    i, j, n, source = run
    x = 0
    while x < n:
        if skip[i + x]:
            x += 1
            continue
        y = x
        while y < n and not skip[i + y]:
            y += 1
        if y - x >= RUN:
            yield i + x, j + x, y - x, source
        x = y


def _reworded(q, corpus, only, taken, copied) -> list[Match]:
    """Judge each sentence that the copied runs do not fully explain.

    `copied` is changed in place: a short copied run inside a sentence that was edited as a
    whole becomes part of that sentence's match, so that no two matches overlap.
    """
    found = []
    for first, last in q.sentences:
        inside = [m for m in copied if first <= m.a and m.b <= last]
        a, b = first, last
        for m in copied:                      # a run that crosses the edge keeps its words
            if m not in inside and m.a < last and m.b > first:
                a, b = (max(a, m.b), b) if m.a <= first else (a, min(b, m.a))
        rare = [i for i in range(a, b) if not taken[i] and q.words[i] not in STOP]
        if len(rare) < MIN_RARE:
            continue
        words, stems = [q.words[i] for i in rare], [q.stems[i] for i in rare]
        best = None
        for _, source, n in corpus.sentences.query(words, stems, 6, only):
            m = _compare(q, a, b, rare, corpus, source, n)
            if m and (best is None or m.likeness > best.likeness):
                best = m
        if best and all(m.source == best.source for m in inside):
            if inside:
                best.kind = "edited"
                copied[:] = [m for m in copied if m not in inside]
        elif best:
            # The sentence mixes two sources: keep the longest free stretch for this one.
            edges = [a, *sorted(x for m in inside for x in (m.a, m.b)), b]
            best.a, best.b = max(zip(edges[::2], edges[1::2]), key=lambda e: e[1] - e[0])
            best.pairs = [p for p in best.pairs if best.a <= p[0] < best.b]
            if not best.pairs:
                best = None
        if best:
            found.append(best)
    return found


def likeness(q: Doc, a: int, b: int, rare: list[int], corpus: Corpus, source: str, n: int):
    """How much of words a to b is explained by sentence n of the source and its neighbours.

    Two views are averaged: which meaningful words appear at all (survives a change of
    order), and which line up in the same order (evidence that the sentence was followed).
    """
    doc = corpus.docs[source]
    sa = doc.sentences[max(0, n - 1)][0]
    sb = doc.sentences[min(len(doc.sentences) - 1, n + 1)][1]
    weight = {i: corpus.sentences.weight(q.stems[i]) for i in rare}
    total = sum(weight.values())
    window = list(range(sa, sb))
    kept = {}
    for i in rare:
        kinds = {related(q.words[i], q.stems[i], doc.words[j], doc.stems[j]) for j in window}
        if SAME in kinds or "form" in kinds:
            kept[i] = 1.0
        elif "synonym" in kinds:
            kept[i] = 0.7
    pairs = align(q.words[a:b], q.stems[a:b], doc.words[sa:sb], doc.stems[sa:sb])
    pairs = [(a + i, sa + j, k) for i, j, k in pairs]
    in_order = {i for i, _, _ in pairs}
    bag = sum(weight[i] * v for i, v in kept.items()) / total
    order = sum(weight[i] * kept.get(i, 0) for i in rare if i in in_order) / total
    return (bag + order) / 2, pairs, len(kept)


def _compare(q, a, b, rare, corpus, source, n) -> Match | None:
    value, pairs, shared = likeness(q, a, b, rare, corpus, source, n)
    if value < REWORDED or shared < MIN_RARE or not pairs:
        return None
    same = sum(k == SAME for _, _, k in pairs) / (b - a)
    return Match("edited" if same >= EDITED else "reworded", source, a, b, pairs[0][1], pairs[-1][1] + 1, value, pairs)


def _credit(q: Doc, m: Match) -> None:
    """Give credit for quotation marks and citations."""
    start, end = q.span(m.a, m.b)
    sentence_end = next((q.ends[b - 1] for a, b in q.sentences if a < m.b <= b), end)
    cited = any(start - 80 <= c <= sentence_end + 60 for c in q.cited)
    inside = max((min(b, m.b) - max(a, m.a) for a, b in q.quoted), default=0)
    if inside >= 0.8 * (m.b - m.a):
        m.kind, m.note = ("cited", "Quoted, with a source") if cited else ("quoted", "Quoted, but no source is named")
    elif cited and m.kind == "reworded":
        m.kind, m.note = "cited", "Reworded, with a source"
    elif cited:
        m.note = "A source is named, but copied words need quotation marks"
