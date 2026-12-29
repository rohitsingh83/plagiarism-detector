"""Measure accuracy on two public labelled sets and write data/evaluation.json.

    python tools/evaluate.py ESSAYS_DIR JAVA_DIR

ESSAYS_DIR  95 short answers with their five Wikipedia sources (Clough and Stevenson, 2011),
            as packed for Udacity: https://s3.amazonaws.com/video.udacity-data.com/topher/2019/January/5c4147f9_data/data.zip
JAVA_DIR    IR-Plag-Dataset, unpacked from github.com/oscarkarnalim/sourcecodeplagiarismdataset

Neither set is copied into this repository. Only the scores are stored.
"""
import csv
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from nakal import code, detect                       # noqa: E402
from nakal.detect import Corpus, check               # noqa: E402
from nakal.ingest import _plain                      # noqa: E402
from nakal.minhash import jaccard                    # noqa: E402
from nakal.text import read                          # noqa: E402

LEVELS = {"non": "Own words", "heavy": "Heavily reworded", "light": "Lightly edited", "cut": "Copied"}


def auc(copies, honest):
    """Chance that a random copy scores above a random honest answer."""
    return sum((x > y) + 0.5 * (x == y) for x in copies for y in honest) / (len(copies) * len(honest))


def f1(rows, cut):
    tp = sum(r["copy"] and r["score"] >= cut for r in rows)
    wrong = sum(r["copy"] != (r["score"] >= cut) for r in rows)
    return 2 * tp / (2 * tp + wrong) if tp else 0.0


def best_cut(rows):
    """The cut-off with the best F1. Ties go to the middle of the winning range."""
    scored = [(f1(rows, c), c) for c in range(1, 100)]
    top = max(scored)[0]
    return int(median(c for v, c in scored if v == top))


def held_out(versions):
    """Leave one question out. Settings are chosen on four questions and tested on the fifth.

    `versions` maps a setting of detect.REWORDED to the scores it gives, so both that setting
    and the cut-off are picked without looking at the question being tested.
    """
    right, chosen, size = 0, [], len(next(iter(versions.values())))
    for task in "abcde":
        def train(rows):
            return [r for r in rows if r["task"] != task]
        setting = max(versions, key=lambda v: f1(train(versions[v]), best_cut(train(versions[v]))))
        cut = best_cut(train(versions[setting]))
        chosen.append([setting, cut])
        right += sum(r["copy"] == (r["score"] >= cut) for r in versions[setting] if r["task"] == task)
    return right / size, chosen


def template_score(q, ref):
    """The blended score suggested in the course template, for comparison."""
    from math import sqrt
    grams = [{" ".join(d.words[i:i + 4]) for i in range(len(d) - 3)} for d in (q, ref)]
    counts = [Counter(d.words) + Counter(zip(d.words, d.words[1:])) for d in (q, ref)]
    dot = sum(n * counts[1][w] for w, n in counts[0].items())
    cosine = dot / sqrt(sum(n * n for n in counts[0].values()) * sum(n * n for n in counts[1].values()))
    j = jaccard(*grams)
    return round(100 * (0.3 * 0.8 * j + 0.5 * cosine + 0.2 * j))


def essays(folder):
    corpus = Corpus()
    for e in json.loads((ROOT / "data/library/index.json").read_text()):
        corpus.add(e["id"], read((ROOT / f"data/library/{e['id']}.txt").read_text()))
    sources = {}
    for t in "abcde":
        sources[t] = read(_plain((folder / f"orig_task{t}.txt").read_bytes()))
        corpus.add("source-" + t, sources[t])
    rows, template, seconds, kinds = [], [], [], defaultdict(Counter)
    usual = detect.REWORDED
    versions = {v: [] for v in (0.5, 0.54, 0.58, 0.62)}
    for r in csv.DictReader(open(folder / "file_information.csv")):
        label = r["Category"].strip()
        if label == "orig":
            continue
        q = read(_plain((folder / r["File"]).read_bytes()))
        start = time.perf_counter()
        result = check(q, corpus)
        seconds.append(time.perf_counter() - start)
        row = {"task": r["Task"], "label": label, "copy": label != "non", "file": r["File"]}
        rows.append({**row, "score": result.score})
        for detect.REWORDED in versions:
            versions[detect.REWORDED].append({**row, "score": check(q, corpus).score})
        detect.REWORDED = usual
        template.append({**row, "score": template_score(q, sources[r["Task"]])})
        for m in result.matches:
            kinds[label][m.kind] += 1
    honest = [r["score"] for r in rows if not r["copy"]]
    out = {"answers": len(rows), "library": len(corpus.docs), "ms": round(1000 * median(seconds))}
    for name, rs, vs in (("nakal", rows, versions), ("template", template, {"-": template})):
        acc, chosen = held_out(vs)
        out[name] = {"accuracy": round(acc, 3), "chosen": chosen, "cut": best_cut(rs), "f1": round(f1(rs, best_cut(rs)), 3),
                     "auc": round(auc([r["score"] for r in rs if r["copy"]], [r["score"] for r in rs if not r["copy"]]), 3)}
    out["levels"] = [{"key": k, "name": n, "mean": round(mean(s := [r["score"] for r in rows if r["label"] == k]), 1),
                      "scores": sorted(s), "template": sorted(r["score"] for r in template if r["label"] == k)}
                     for k, n in LEVELS.items()]
    for k, c in kinds.items():
        print(k, dict(c))
    print("missed or wrongly flagged:", [(r["file"], r["label"], r["score"]) for r in rows
                                         if r["copy"] != (r["score"] >= out["nakal"]["cut"])])
    print("highest honest score", max(honest))
    return out


def java(folder):
    levels, count, sizes = defaultdict(list), 0, []
    for case in sorted(folder.glob("case-*")):
        original = code.lex(_plain(next((case / "original").glob("*.java")).read_bytes()), "a.java")
        for f in sorted(case.rglob("*.java")):
            parts = f.relative_to(case).parts
            if parts[0] == "original":
                continue
            p = code.lex(_plain(f.read_bytes()), "a.java")
            sizes.append(len(p))
            levels["non" if parts[0] == "non-plagiarized" else parts[1]].append(round(100 * code.compare(original, p)[0]))
            count += 1
    honest = levels.pop("non")
    names = {"L1": "Comments and layout changed", "L2": "Names changed", "L3": "Lines and declarations moved",
             "L4": "Methods split or joined", "L5": "Statements rewritten", "L6": "Logic rewritten"}
    return {"files": count, "median_tokens": round(median(sizes)), "honest": sorted(honest),
            "levels": [{"key": k, "name": names[k], "auc": round(auc(v, honest), 2), "scores": sorted(v)}
                       for k, v in sorted(levels.items())]}


if __name__ == "__main__":
    essay_dir, java_dir = map(Path, sys.argv[1:3])
    result = {"essays": essays(essay_dir), "java": java(java_dir)}
    (ROOT / "data/evaluation.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
    print(json.dumps({k: v for k, v in result["essays"].items() if k != "levels"}, indent=1))
    print([(x["name"], x["mean"]) for x in result["essays"]["levels"]])
    print([(x["key"], x["auc"]) for x in result["java"]["levels"]])
