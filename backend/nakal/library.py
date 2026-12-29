"""The reference library: the documents submissions are checked against."""
import json
import re
import secrets
import threading
from pathlib import Path

from .detect import Corpus
from .minhash import LSH, MinHasher, estimate
from .search import kmp
from .text import read
from .winnow import shingle_hashes


class Library:
    def __init__(self, base: Path, own: Path):
        """`base` ships with the project. `own` holds what the user adds."""
        self.own = own
        self.lock = threading.RLock()
        self.corpus = Corpus()
        self.info: dict[str, dict] = {}
        self.hasher, self.lsh = MinHasher(), LSH(bands=20, rows=5)
        for folder, mine in ((base, False), (own, True)):
            index = folder / "index.json"
            for e in json.loads(index.read_text(encoding="utf-8")) if index.exists() else []:
                self._put(e["id"], (folder / f"{e['id']}.txt").read_text(encoding="utf-8"), {**e, "mine": mine})
        self.corpus.sentences.weight("")   # build the sentence index now, not on the first request

    def _put(self, doc_id, text, info):
        doc = read(text)
        self.corpus.add(doc_id, doc)
        self.lsh.add(doc_id, self.hasher.signature(shingle_hashes(doc.stems, 3)))
        self.info[doc_id] = {**info, "words": len(doc)}

    def _save_index(self):
        own = [{"id": i, "title": e["title"], "lang": e["lang"], "source": e["source"]}
               for i, e in self.info.items() if e["mine"]]
        (self.own / "index.json").write_text(json.dumps(own, indent=1, ensure_ascii=False), encoding="utf-8")

    def twin(self, text: str) -> str | None:
        """Title of a document that is already here and nearly the same, found with MinHash and LSH."""
        sig = self.hasher.signature(shingle_hashes(read(text).stems, 3))
        with self.lock:
            close = [(estimate(sig, self.lsh.sigs[i]), i) for i in self.lsh.query(sig)]
            best = max(close, default=(0, ""))
            return self.info[best[1]]["title"] if best[0] >= 0.9 else None

    def add(self, title: str, text: str) -> dict:
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "document"
        doc_id = f"own-{slug}-{secrets.token_hex(3)}"
        lang = "hi" if len(re.findall("[\u0900-\u097f]", text)) > len(text) / 4 else "en"
        with self.lock:
            self.own.mkdir(parents=True, exist_ok=True)
            (self.own / f"{doc_id}.txt").write_text(text, encoding="utf-8")
            self._put(doc_id, text, {"id": doc_id, "title": title, "lang": lang, "source": "Added by you", "mine": True})
            self._save_index()
            return self.info[doc_id]

    def remove(self, doc_id: str) -> bool:
        with self.lock:
            if not self.info.get(doc_id, {}).get("mine"):
                return False
            self.corpus.remove(doc_id)
            self.lsh.remove(doc_id)
            del self.info[doc_id]
            (self.own / f"{doc_id}.txt").unlink(missing_ok=True)
            self._save_index()
            return True

    def find(self, phrase: str, limit: int = 50) -> list[dict]:
        """Every place a phrase occurs, whatever its case or punctuation. Uses KMP over words."""
        words, out = read(phrase).words, []
        if not words:
            return out
        with self.lock:
            for doc_id, doc in self.corpus.docs.items():
                for i in kmp(doc.words, words):
                    start, end = doc.span(i, i + len(words))
                    left, right = max(0, start - 90), min(len(doc.raw), end + 90)
                    out.append({"id": doc_id, "title": self.info[doc_id]["title"], "before": doc.raw[left:start],
                                "hit": doc.raw[start:end], "after": doc.raw[end:right]})
                    if len(out) >= limit:
                        return out
        return out
