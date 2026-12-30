"""HTTP API. Run with: uvicorn nakal.api:app --app-dir backend"""
import json
import os
import time
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import classroom, code
from .detect import RUN, Match, check
from .ingest import MAX_BYTES, MAX_CHARS, CannotRead, extract
from .library import Library
from .minhash import chance, jaccard
from .search import STEPS, prefix_table
from .text import Doc, read
from .winnow import shingle_hashes, winnow

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "data" / "samples"
library = Library(ROOT / "data" / "library", Path(os.environ.get("NAKAL_DATA", ROOT / "var" / "library")))
# Both cut-offs come from tools/evaluate.py: no honest essay there scored 10 or more.
LOOK, SERIOUS = 10, 45
MAX_CLASS = 60
PUBLIC = os.environ.get("NAKAL_PUBLIC") == "1"   # on the open internet, visitors cannot change the shared library

app = FastAPI(title="Nakal", description="Plagiarism detector built on string-matching algorithms written from scratch.")


CLOSED = "The library of this public copy is read only. Run Nakal on your own computer to add documents."


class NewDocument(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=MAX_CHARS)


class Submission(BaseModel):
    text: str = Field(max_length=MAX_CHARS)
    ignore: str = Field("", max_length=20_000, description="The question paper, or other text everyone may repeat")


class ClassFile(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    text: str = Field(max_length=50_000)


class ClassSet(BaseModel):
    kind: str = Field("essays", pattern="^(essays|code)$")
    files: list[ClassFile] = Field(min_length=2, max_length=MAX_CLASS)
    ignore: str = Field("", max_length=20_000, description="The question paper, or the starter code")


class SearchLab(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    pattern: str = Field(min_length=1, max_length=40)


class WinnowLab(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    k: int = Field(3, ge=1, le=8)
    t: int = Field(6, ge=1, le=16)


def _compact(pairs, q: Doc, s: Doc) -> list[list]:
    """Word pairs as character ranges, with neighbours of one kind joined."""
    out: list[list] = []
    last = None
    for i, j, kind in pairs:
        if last and out[-1][4] == kind and (i, j) == (last[0] + 1, last[1] + 1):
            out[-1][1], out[-1][3] = q.ends[i], s.ends[j]
        else:
            out.append([q.starts[i], q.ends[i], s.starts[j], s.ends[j], kind])
        last = (i, j)
    return out


def _match(n: int, m: Match, q: Doc, s: Doc) -> dict:
    start, end = q.span(m.a, m.b)
    s_start, s_end = s.span(m.sa, m.sb)
    return {"id": n, "kind": m.kind, "source": m.source, "start": start, "end": end, "s_start": s_start, "s_end": s_end,
            "words": m.b - m.a, "likeness": round(m.likeness, 2), "note": m.note, "pairs": _compact(m.pairs, q, s)}


def _excerpt(match: dict, s: Doc) -> None:
    """Attach the source passage with a little text around it."""
    left = max(0, match["s_start"] - 160)
    right = min(len(s.raw), match["s_end"] + 160)
    while 0 < left < match["s_start"] and not s.raw[left - 1].isspace():      # start and stop at whole words
        left += 1
    while match["s_end"] < right < len(s.raw) and not s.raw[right].isspace():
        right -= 1
    match["passage"], match["passage_at"] = s.raw[left:right], left


def _phrases(text: str) -> list[Doc]:
    return [read(text)] if text.strip() else []


@app.get("/api/info")
def info():
    docs = library.info.values()
    return {"documents": len(docs), "words": sum(d["words"] for d in docs),
            "fingerprints": sum(map(len, library.corpus.prints.of.values())),
            "public": PUBLIC, "look": LOOK, "serious": SERIOUS, "run": RUN,
            "samples": json.loads((SAMPLES / "check" / "index.json").read_text(encoding="utf-8"))}


@app.get("/api/samples/check/{name}")
def sample(name: str):
    known = {s["id"] for s in json.loads((SAMPLES / "check" / "index.json").read_text(encoding="utf-8"))}
    if name not in known:
        raise HTTPException(404, "There is no sample with that name.")
    return {"text": (SAMPLES / "check" / f"{name}.txt").read_text(encoding="utf-8")}


@app.get("/api/samples/class/{kind}")
def sample_class(kind: str):
    if kind not in ("essays", "code"):
        raise HTTPException(404, "There is no sample with that name.")
    files = [p for p in sorted((SAMPLES / kind).iterdir()) if p.name[0] != "_" and p.suffix in (".txt", ".py")]
    question = SAMPLES / kind / "_question.txt"
    return {"kind": kind, "ignore": question.read_text(encoding="utf-8").strip() if question.exists() else "",
            "files": [{"name": p.stem if kind == "essays" else p.name, "text": p.read_text(encoding="utf-8")}
                      for p in files]}


@app.post("/api/extract")
def read_files(files: Annotated[list[UploadFile], File()]):
    """Turn uploaded files into text. One bad file does not stop the others."""
    if len(files) > MAX_CLASS:
        raise HTTPException(413, f"Choose at most {MAX_CLASS} files at a time.")
    out = []
    for f in files:
        name = Path(f.filename or "file").name
        try:
            text, notes = extract(name, f.file.read(MAX_BYTES + 1))
            out.append({"name": name, "text": text, "notes": notes})
        except CannotRead as e:
            out.append({"name": name, "error": str(e)})
    return out


@app.get("/api/library")
def documents():
    return sorted(library.info.values(), key=lambda d: (not d["mine"], d["title"].lower()))


@app.get("/api/library/{doc_id}")
def document(doc_id: str):
    doc = library.corpus.docs.get(doc_id)
    if doc is None:
        raise HTTPException(404, "That document is not in the library.")
    return {**library.info[doc_id], "text": doc.raw}


@app.post("/api/index", status_code=201)
def index(d: NewDocument):
    """Add a document to the library."""
    if PUBLIC:
        raise HTTPException(403, CLOSED)
    if not read(d.text).words:
        raise HTTPException(422, "The document has no words.")
    if twin := library.twin(d.text):
        raise HTTPException(409, f"The library already has a nearly identical document: {twin}.")
    return library.add(d.title.strip(), d.text)


@app.delete("/api/library/{doc_id}", status_code=204)
def remove(doc_id: str):
    if PUBLIC:
        raise HTTPException(403, CLOSED)
    if not library.remove(doc_id):
        raise HTTPException(404, "Only documents you added can be removed.")
    return Response(status_code=204)


@app.get("/api/find")
def find(q: str):
    """Every place a phrase occurs in the library."""
    if len(q) > 500:
        raise HTTPException(422, "Search for a shorter phrase.")
    return library.find(q)


@app.post("/api/analyze")
def analyze(s: Submission):
    """Check a submission against the library."""
    started = time.perf_counter()
    q = read(s.text)
    if not q.words:
        raise HTTPException(422, "Add some text to check.")
    with library.lock:
        result = check(q, library.corpus, ignore=_phrases(s.ignore))
        matches = []
        for n, m in enumerate(result.matches):
            source = library.corpus.docs[m.source]
            matches.append(_match(n, m, q, source))
            _excerpt(matches[-1], source)
        sources = [_source(d, q, matches) for d in dict.fromkeys(m["source"] for m in matches)]
    sources.sort(key=lambda x: -x["words"])
    ignored = [q.span(a, b) for a, b in result.ignored]
    return {"score": result.score, "level": "serious" if result.score >= SERIOUS else "look" if result.score >= LOOK else "clear",
            "total": len(q) - sum(b - a for a, b in result.ignored), "words": result.words, "matches": matches,
            "sources": sources, "ignored": ignored, "tricks": q.tricks,
            "ms": round(1000 * (time.perf_counter() - started))}


def _source(doc_id: str, q: Doc, matches: list[dict]) -> dict:
    d = library.corpus.docs[doc_id]
    mine, theirs = set(shingle_hashes(q.stems, 3)), set(shingle_hashes(d.stems, 3))
    return {"id": doc_id, "title": library.info[doc_id]["title"], "link": library.info[doc_id]["source"],
            "words": sum(m["words"] for m in matches if m["source"] == doc_id),
            "jaccard": round(jaccard(mine, theirs), 4),
            "contained": round(len(mine & theirs) / len(mine), 4) if mine else 0}


@app.post("/api/class")
def compare_class(c: ClassSet):
    """Compare every submission with every other."""
    started = time.perf_counter()
    names = [f.name for f in c.files]
    if len(set(names)) < len(names):
        raise HTTPException(422, "Two files have the same name. Rename one of them.")
    if c.kind == "code":
        docs = {f.name: code.lex(f.text, f.name) for f in c.files}
        out = classroom.programs(docs, code.lex(c.ignore, names[0]) if c.ignore.strip() else None)
        for p in out["pairs"]:
            tree = code.tree_similarity(docs[p["a"]].raw, docs[p["b"]].raw) if docs[p["a"]].language == "python" else None
            p["tree"] = None if tree is None else round(100 * tree)
        library_scores = {}
    else:
        docs = {f.name: read(f.text) for f in c.files}
        ignore = _phrases(c.ignore)
        out = classroom.essays(docs, ignore)
        library_scores = {}
        with library.lock:
            for name, d in docs.items():
                r = check(d, library.corpus, ignore=ignore) if len(d) else None
                if r and r.score >= LOOK:
                    best = max({m.source for m in r.matches}, key=lambda s: sum(m.b - m.a for m in r.matches if m.source == s))
                    library_scores[name] = {"score": r.score, "title": library.info[best]["title"]}
    for p in out["pairs"]:
        a, b = docs[p["a"]], docs[p["b"]]
        p["matches"] = [_range_match(n, m, a, b) for n, m in enumerate(p["matches"])]
    return {**out, "library": library_scores, "sizes": {n: len(d) for n, d in docs.items()},
            "ms": round(1000 * (time.perf_counter() - started))}


def _range_match(n, m, a, b):
    return {"id": n, "kind": m.kind, "start": a.starts[m.a], "end": a.ends[m.b - 1],
            "s_start": b.starts[m.sa], "s_end": b.ends[m.sb - 1]}


@app.post("/api/lab/search")
def lab_search(s: SearchLab):
    """Every step of four search algorithms on one text."""
    if len(s.pattern) > len(s.text):
        raise HTTPException(422, "The pattern is longer than the text.")
    return {"table": prefix_table(s.pattern),
            "runs": {name: list(steps(s.text, s.pattern)) for name, steps in STEPS.items()}}


@app.post("/api/lab/winnow")
def lab_winnow(s: WinnowLab):
    """Shingles, hashes and the fingerprints winnowing keeps."""
    if s.t < s.k:
        raise HTTPException(422, "The guaranteed run must be at least as long as a shingle.")
    d = read(s.text)
    hashes = [h % 1000 for h in shingle_hashes(d.words, s.k)]   # small numbers are easier to follow
    return {"words": d.words, "shingles": [" ".join(d.words[i:i + s.k]) for i in range(len(hashes))], "hashes": hashes,
            "window": s.t - s.k + 1, "kept": [i for i, _ in winnow(hashes, s.t - s.k + 1)]}


@app.get("/api/lab/lsh")
def lab_lsh(bands: int = 20, rows: int = 5):
    """The chance that LSH proposes a pair, for similarities from 0 to 100%."""
    if not (1 <= bands <= 100 and 1 <= rows <= 20):
        raise HTTPException(422, "Use 1 to 100 bands and 1 to 20 rows.")
    return [round(chance(s / 50, bands, rows), 4) for s in range(51)]


@app.get("/api/accuracy")
def accuracy():
    return json.loads((ROOT / "data" / "evaluation.json").read_text(encoding="utf-8"))


web = ROOT / "frontend" / "dist"
if web.exists():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
