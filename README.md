# Nakal नकल: a plagiarism detector that shows its working

**[Try it live](https://nakal-plagiarism-detector.vercel.app)** (the first visit after a quiet spell takes a few seconds to start)

Paste an essay and get it back marked in red pen: what was copied, what was edited, what was reworded, and where each part came from. Every string matching algorithm is written from scratch in Python. *Nakal* is Hindi for "copy", and for cheating in an exam.

![An essay marked like a teacher's answer sheet](docs/screenshots/check.jpg)

## What it does

**Check.** Compares an essay with a library of 87 documents and puts each match beside its source, word by word. Quoted lines with a source get credit instead of blame. Reads text, Word, PDF and code files, and prints a report.

**Disguise.** Finds tricks that beat a simple checker: look-alike letters from another alphabet, invisible characters, and hidden white text in Word files.

![Look-alike letters and invisible characters, ringed on the sheet](docs/screenshots/disguised.jpg)

**Hindi.** Hindi essays work too, with their own stemmer and stop words.

![A Hindi essay with a copied line and an edited line](docs/screenshots/hindi.jpg)

**Class.** Drop in a whole class and see who shares text with whom, in groups. The assignment question can be left out of the count.

![Twelve essays, three groups that share text](docs/screenshots/class.jpg)

**Code.** Renaming variables, rewriting comments and moving functions does not hide a copied program.

![Two programs with different names and the same structure](docs/screenshots/code.jpg)

**Lab.** Watch four search algorithms race one step at a time, slide the winnowing window, and tune LSH.

![Naive, KMP, Rabin-Karp and Horspool side by side](docs/screenshots/lab.jpg)

## Algorithms

| Problem | Method | File |
|---|---|---|
| Find a phrase | Naive, KMP, Rabin-Karp, Horspool | `backend/nakal/search.py` |
| Find many phrases at once (skip the question paper) | Aho-Corasick automaton | `backend/nakal/aho.py` |
| Pick likely sources out of a large library | Winnowing with a monotonic deque, inverted index | `backend/nakal/winnow.py` |
| Pick similar pairs without comparing all pairs | MinHash and LSH | `backend/nakal/minhash.py` |
| Find every copied passage | Greedy string tiling on Rabin-Karp hashes | `backend/nakal/tiling.py` |
| Longest passage two texts share | Suffix automaton | `backend/nakal/suffix.py` |
| Find the source of an edited sentence | TF-IDF with an inverted index | `backend/nakal/tfidf.py` |
| Line up edited words with the source | Smith-Waterman dynamic programming | `backend/nakal/align.py` |
| Match "running" with "run" | Porter stemmer, small Hindi stemmer | `backend/nakal/stem.py` |
| Match renamed code | Lexer and tiling, hashed syntax trees (Python) | `backend/nakal/code.py` |
| Groups in a class | Union-Find, maximum spanning forest (Kruskal) | `backend/nakal/union_find.py` |

NumPy does the arithmetic for MinHash. No algorithm above comes from a library.

## Results

**On essays.** 95 short answers from a published study, where people were told to copy, edit or reword a Wikipedia article, or to write in their own words. Checked against 92 documents.

| | Nakal | Blend of TF-IDF and Jaccard |
|---|---:|---:|
| Right when tested on a question it was not tuned on | **96.8%** | 91.6% |
| Average score, own words | 1% | 28% |
| Average score, heavily reworded | 45% | 43% |
| Average score, lightly edited | 65% | 49% |
| Average score, copied | 68% | 54% |

At the app's cut-off of 10%, it catches 55 of 57 copies and flags none of the 38 honest answers. The two it misses copied from pages that are not in the library.

Only the cut-off and the rewording threshold were tuned with a question held out. Smaller settings, such as the shortest copied run, were chosen on the full set, so expect somewhat lower accuracy on new essays.

**On code.** 460 Java programs, disguised at six levels. The number is how often a copy scores above an honest answer, and 50% is a coin toss.

| Comments, layout | Names | Lines moved | Methods split | Statements rewritten | Logic rewritten |
|---:|---:|---:|---:|---:|---:|
| 96% | 92% | 80% | 61% | 50% | 42% |

So it sees through renaming, and it does not catch code whose logic was rewritten.

**Speed.** From `python tools/benchmark.py`. Times depend on the computer. The first table searches 300,000 characters.

| Search | English text: letters compared | Time | Worst case (aaa...): letters compared | Time |
|---|---:|---:|---:|---:|
| Naive | 312,411 | 24 ms | 19,095,000 | 698 ms |
| KMP | 309,944 | 15 ms | 195,000 | 8 ms |
| Rabin-Karp | 40 | 82 ms | 0 | 30 ms |
| Horspool | 20,589 | 2 ms | 95,000 | 12 ms |

Rabin-Karp compares almost no letters because it compares hashes, one per position.

| Documents | Possible pairs | Compared after LSH | Compare all | MinHash and LSH | Planted copies found |
|---:|---:|---:|---:|---:|---:|
| 100 | 4,950 | 24 | 68 ms | 17 ms | 10 of 10 |
| 400 | 79,800 | 331 | 1,373 ms | 75 ms | 40 of 40 |
| 1,000 | 499,500 | 1,815 | 8,165 ms | 226 ms | 100 of 100 |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest backend/tests
```

510 tests. Each algorithm is checked on random input against a slower and simpler method. The Porter stemmer must agree with NLTK on more than 15,000 words. NLTK is a referee in the tests only.

## Run it

With Docker:

```bash
docker build -t nakal . && docker run -p 8000:8000 nakal
```

Or with Python 3.13 and Node 22:

```bash
pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
uvicorn nakal.api:app --app-dir backend --port 8000
```

Then open http://localhost:8000. The API is documented at http://localhost:8000/docs. For frontend work, run `npm run dev` in `frontend` beside the server.

Documents you add to the library are saved in `var/library`, or in the folder named by `NAKAL_DATA`. There are no accounts, so set `NAKAL_PUBLIC=1` before you put a copy on the open internet. The library is then read only, and what a visitor checks is not kept.

## How it fits together

```
file -> clean words -> fingerprints pick the sources -> tiling finds copied runs
     -> TF-IDF and alignment judge the remaining sentences -> quotes and citations -> score
```

The score is the share of the essay's words that match a source. A copied word counts 1, an edited one 0.9, a reworded one 0.6, a quote without a source 0.5, and a quote with a source 0. Jaccard similarity is shown but not used for the score: a short essay copied from a long article can share 28% of its phrases and still have a Jaccard similarity of 1.6%.

## Limits

- It finds only sources that are in the library or the class. It does not search the web.
- It does not detect writing by AI.
- Translated text, or ideas fully rethought in new words, can pass.
- A match is evidence to read, not proof of cheating.
- The sample essays, programs and student names are made up. See [data/README.md](data/README.md) for the real data and its licences.

Tech: Python, FastAPI, NumPy, React, TypeScript, Docker, GitHub Actions.
