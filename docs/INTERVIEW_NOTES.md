# Interview notes

Read this with the app open. Each answer names the file to look at.

## The project in 30 seconds

"Nakal checks an essay against a library or a whole class and shows which words were copied, edited or reworded, next to the source. I wrote the string algorithms from scratch: KMP, Rabin-Karp, Aho-Corasick, a suffix automaton, winnowing, MinHash with LSH and Smith-Waterman. I tested it on 95 essays from a published study. It caught 55 of 57 copies and flagged none of the 38 honest essays."

## A two-minute demo

1. **Check, Solar panels essay:** red is word for word, orange is edited, purple is reworded, green is quoted with a source. Click a mark to see the source beside it.
2. **Check, Disguised copy:** the text looks normal, but some letters are Cyrillic and some characters are invisible. They are ringed.
3. **Class, 12 essays:** three groups appear. Rohan and Sana match each other because both copied Wikipedia.
4. **Lab:** press Play. Horspool finishes first. Then try "Worst case for naive".

## How a check runs

1. Split the text into words and undo disguises. (`text.py`)
2. Fingerprints find the likely sources. (`winnow.py`)
3. Tiling finds every shared run of 7 or more words. (`tiling.py`)
4. For other sentences, TF-IDF finds the closest source sentence and Smith-Waterman lines up the words. (`tfidf.py`, `align.py`)
5. Quotes and citations get credit, then the score is added up. (`detect.py`)

## Questions you should expect

**How does KMP avoid going back?**
For each prefix of the pattern, a table stores the longest proper prefix that is also its suffix. After a mismatch, that many letters are already matched, so the pattern slides and the text pointer stays. Building the table is O(m) and searching is O(n). (`search.py`)

**How does Rabin-Karp work?**
Hash the pattern, then slide a window over the text. The next hash comes from the last one in O(1): remove the first symbol, multiply, add the new one. Letters are compared only when hashes agree. It is O(n + m) on average, and O(nm) if the hashes keep colliding.

**If Horspool is fastest, why use Rabin-Karp in the detector?**
Horspool finds one known phrase. A detector does not know the phrase: it wants any 7 words that two texts share. Rabin-Karp hashes every 7-word window of the source once, and then each window of the essay is one dictionary lookup.

**Why Aho-Corasick?**
Students repeat the question in their answers, and that is not copying. I search for all sentences of the question in one pass. It is a trie with failure links, which are KMP's table spread over a tree. (`aho.py`)

**What is winnowing?**
Storing every hash is wasteful. Slide a window over the hashes and keep the smallest in each. With runs of k = 4 words and a window of 4, any shared run of 7 words must leave a common fingerprint. In general the window is t - k + 1. MOSS, the code checker from Stanford, uses this method. (`winnow.py`)

**Why a deque there?**
Taking the minimum of each window costs O(n·w). The deque keeps candidates in rising order, and each hash enters and leaves once, so it is O(n). For a window of 64, that was 12 ms against 222 ms.

**What is MinHash?**
Jaccard similarity is shared items divided by all items. For a random hash function, the chance that two sets have the same smallest hash equals their Jaccard similarity. With 100 hash functions, the share of equal minimums estimates it. (`minhash.py`)

**And LSH?**
Cut the signature into bands. Two documents become a candidate pair if one whole band is equal. The chance is 1 - (1 - s^r)^b, an S-shaped curve you can move in the Lab. For 1,000 documents it left 1,815 of 499,500 pairs to compare. It can miss a pair, so in a class I also use shared fingerprints.

**Why not use Jaccard for the final score?**
Length ruins it. The solar essay takes 28% of its phrases from a long article, but their Jaccard is 1.6%. I count the share of the essay's words that match instead.

**What does the suffix automaton do?**
It is a small graph that contains every substring of a text, with at most 2n - 1 states, built in O(n). Reading the other text through it gives the longest shared run. (`suffix.py`)

**Why Smith-Waterman and not edit distance?**
Edit distance compares whole sequences. Smith-Waterman finds the best matching part, so a copied clause inside a longer sentence still scores. A cell never goes below zero, which lets a match start anywhere. It is O(nm), so I run it only on the few best sentences. (`align.py`)

**What is TF-IDF for?**
Words that are rare in the library say more about the source than common words. An inverted index from word to sentences means only sentences that share a word are scored. (`tfidf.py`)

**How do you catch renamed variables?**
The lexer turns every name into `NAME`, every number into `NUM`, and drops comments. Then the same tiling runs on tokens, as in JPlag. For Python I also hash every subtree of the syntax tree, bottom up, so equal shapes get equal hashes. (`code.py`)

**How do you find groups in a class?**
Each student is a node and each match is an edge. I sort edges by score and add one only if it joins two groups, using Union-Find. That is Kruskal's algorithm for a maximum spanning forest. Cutting links below the slider gives the groups at that level. (`union_find.py`)

**How do you know it works?**
510 tests compare each algorithm with a slower, simpler one on random input. Then I measured the whole detector on essays where the truth is known: 96.8% right, against 91.6% for a blend of TF-IDF and Jaccard.

**Is that number fair?**
The cut-off was chosen on four questions and tested on the fifth, for all five. A few smaller settings, like 7 words, were chosen on the full set, so I expect somewhat less on new essays. The set is also small.

**Which copies did it miss?**
Two essays copied pages that are not in the library. No local detector can find those. And in the Java test, copies whose logic was rewritten score no higher than honest answers.

**What would you improve in the sample code from the brief?**
- It collapses spaces after building its position map, so highlights drift.
- It strips every non-English letter, so Hindi vanishes.
- It fits TF-IDF on only two documents, so rare words get no real weight.
- Its overall score averages the top sources, so one perfect copy is diluted by weaker matches.

**How would you scale it to millions of documents?**
Keep the fingerprints in a database or sharded store, sample them more thinly, and add a web search step for sources. The two-stage design stays the same.

**What are its limits?**
No web search. No detection of AI writing. Translation and full rewriting can pass. The score is evidence for a teacher to read, not a verdict.

## Try these before the interview

- In `winnow.py`, change `t - k + 1` to `t - k + 4` in `fingerprints` and run the tests. Explain why the guarantee breaks.
- In the Lab, set "Repeating pattern" and read the small numbers under the KMP row. Work them out by hand.
- In `detect.py`, change `REWORDED` from 0.54 to 0.4, restart, and check the solar essay. The score rises from 26% to 30%. Which sentence turned purple, and is that fair?
- Paste a paragraph from the library and reword it until the score drops to zero. What did you have to change?
