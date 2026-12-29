"""TF-IDF search over sentences, with an inverted index.

A rare word says more than a common one, so each word is weighted by
log(N / number of sentences that contain it). Reworded sentences keep most of
their rare words, which is how they are found.
"""
import heapq
import math
from collections import Counter, defaultdict

STOP = set("""a about after all also although am an and any are as at be because been before being between both but by
can could did do does doing during each either else even ever every few for from further get had has have having he her
here hers him his how however i if in into is it its itself just like made make many may me might more most much must
my no nor not now of often on once one only or other our out over own same shall she should since so some still such
than that the their them then there therefore these they this those through thus to too under until up upon us use used
using very was we were what when where whether which while who whom whose why will with within without would yet you
your है हैं था थे थी का की के को में से और एक यह वह इस उस ने पर भी जो तो ही कि कर करने किया गया लिए साथ नहीं हो होता होती
होते या अपने इसके उनके द्वारा जा रहा रहे रही तक जब तब बाद कुछ जैसे""".split())


class SentenceIndex:
    def __init__(self):
        self.docs = {}            # id -> Doc
        self.sentences = []       # (document id, sentence number)
        self.postings = {}        # stem -> [(sentence, weight)]
        self.idf = {}
        self.stale = False

    def add(self, doc_id, doc):
        self.docs[doc_id] = doc
        self.stale = True

    def remove(self, doc_id):
        self.docs.pop(doc_id, None)
        self.stale = True

    def _build(self):
        self.sentences, counts, df = [], [], Counter()
        for doc_id, doc in self.docs.items():
            for n, (a, b) in enumerate(doc.sentences):
                c = Counter(s for w, s in zip(doc.words[a:b], doc.stems[a:b]) if w not in STOP)
                self.sentences.append((doc_id, n))
                counts.append(c)
                df.update(c.keys())
        total = len(counts) or 1
        self.idf = {s: math.log(1 + total / n) for s, n in df.items()}
        self.unseen = math.log(1 + total)
        postings = defaultdict(list)
        for i, c in enumerate(counts):
            weights = {s: (1 + math.log(tf)) * self.idf[s] for s, tf in c.items()}
            norm = math.sqrt(sum(x * x for x in weights.values())) or 1
            for s, x in weights.items():
                postings[s].append((i, x / norm))
        self.postings = dict(postings)
        self.stale = False

    def weight(self, stem: str) -> float:
        if self.stale:
            self._build()
        return self.idf.get(stem, self.unseen)

    def query(self, words, stems, top: int = 5, only=None) -> list[tuple[float, str, int]]:
        """Best (cosine, document, sentence number), best first."""
        if self.stale:
            self._build()
        q = Counter(s for w, s in zip(words, stems) if w not in STOP)
        weights = {s: (1 + math.log(tf)) * self.weight(s) for s, tf in q.items()}
        norm = math.sqrt(sum(x * x for x in weights.values())) or 1
        score = defaultdict(float)
        for s, x in weights.items():
            for i, y in self.postings.get(s, ()):
                score[i] += x * y / norm
        if only is not None:
            score = {i: v for i, v in score.items() if self.sentences[i][0] in only}
        best = heapq.nlargest(top, score.items(), key=lambda e: e[1])
        return [(v, *self.sentences[i]) for i, v in best]
