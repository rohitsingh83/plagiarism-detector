"""Turn raw text into words that can be compared, without losing where each came from.

Every word keeps its start and end in the original text. All matching works on
word positions, and the page highlights the original characters.
"""
import re
import unicodedata
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field

from .stem import stem

# Letters that look like Latin ones. Swapping them in is a known way to beat a detector.
LOOKALIKES = {
    **str.maketrans("аеорсухіјѕһԁӏԛԝ", "aeopcyxijshdlqw"),   # Cyrillic small
    **str.maketrans("АВЕКМНОРСТУХІЈЅ", "ABEKMHOPCTYXIJS"),   # Cyrillic capital
    **str.maketrans("αινορ", "aivop"),   # Greek small
    **str.maketrans("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ", "ABEZHIKMNOPTYX"),   # Greek capital
}
INVISIBLE = "\u00ad\u200b\u200c\u200d\u200e\u200f\u2060\u2061\u2062\u2063\u2064\ufeff"
DEVANAGARI = "\u0900-\u0963\u0966-\u097f"
_CHAR = rf"[\w{DEVANAGARI}\u0300-\u036f{INVISIBLE}]"
WORD = re.compile(rf"{_CHAR}+(?:['\u2019]{_CHAR}+)*")
_INVISIBLE_RE = re.compile(f"[{INVISIBLE}]")
SENTENCE_END = re.compile(r"[.!?।]+[\"'\u201d\u2019)\]]*(?:\[\d+\])*(?=\s)|\n\s*\n")
ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "prof", "sir", "st", "e.g", "i.e", "etc", "vs", "fig", "no", "al", "cf", "u.s", "u.k"}
QUOTE = re.compile(r"\u201c([^\u201c\u201d]{3,1500})\u201d|\"([^\"]{3,1500})\"|\u00ab([^\u00ab\u00bb]{3,1500})\u00bb")
CITATION = re.compile(
    r"\[\d{1,3}(?:\s*[,\u2013-]\s*\d{1,3})*\]"                             # [3] or [3, 5]
    r"|\((?:[^()\n]{0,80}?,?\s)?(?:1[5-9]|20)\d\d[a-z]?(?:,\s*pp?\.?\s*[\d\u2013-]+)?\)"  # (Smith, 2004, p. 3)
    r"|\((?:source|from|via|see)\b[^()\n]{2,120}\)", re.I)


@dataclass
class Doc:
    raw: str
    words: list[str] = field(default_factory=list)   # folded words, for exact matching
    stems: list[str] = field(default_factory=list)   # stems, for edited and reworded text
    starts: list[int] = field(default_factory=list)  # word i is raw[starts[i]:ends[i]]
    ends: list[int] = field(default_factory=list)
    sentences: list[tuple[int, int]] = field(default_factory=list)  # word ranges, end not included
    quoted: list[tuple[int, int]] = field(default_factory=list)     # word ranges inside quotation marks
    cited: list[int] = field(default_factory=list)                  # character position of each citation
    tricks: dict[str, list[tuple[int, int]]] = field(default_factory=dict)  # kind -> character ranges

    def __len__(self):
        return len(self.words)

    def span(self, a: int, b: int) -> tuple[int, int]:
        """Characters covered by words a to b, b not included."""
        return self.starts[a], self.ends[b - 1]


def fold(word: str) -> tuple[str, str | None]:
    """Lower-case form of a word, and the trick it was using, if any."""
    trick = None
    if word.isascii():
        return word.lower(), None
    hindi = any("\u0900" <= c <= "\u097f" for c in word)
    if _INVISIBLE_RE.search(word):
        before, word = word, _INVISIBLE_RE.sub("", word)
        # Hindi spelling uses two of the invisible joiners. Soft hyphens and byte order marks
        # come from ordinary programs. Anything else has no reason to be inside a word.
        if not hindi and not set(before) & set(INVISIBLE) <= set("\u00ad\ufeff"):
            trick = "invisible"
    word = unicodedata.normalize("NFKC", word).replace("\u2019", "'")
    # A word in real Russian or Greek has no Latin letters: only mixtures are lookalikes.
    if any("a" <= c.lower() <= "z" for c in word):
        swapped = word.translate(LOOKALIKES)
        if swapped != word:
            word, trick = swapped, "lookalike"
    if not hindi:
        word = "".join(c for c in unicodedata.normalize("NFD", word) if unicodedata.category(c) != "Mn")
    return word.lower(), trick


def read(raw: str) -> Doc:
    d = Doc(raw)
    for m in WORD.finditer(raw):
        word, trick = fold(m.group())
        if trick:
            d.tricks.setdefault(trick, []).append(m.span())
        if word.endswith("'s"):
            word = word[:-2]
        word = word.replace("'", "").replace("_", "")
        if not word:
            continue
        d.words.append(word)
        d.stems.append(stem(word))
        d.starts.append(m.start())
        d.ends.append(m.end())
    _sentences(d)
    for m in QUOTE.finditer(raw):
        a, b = words_in(d, *m.span())
        if b - a >= 3:
            d.quoted.append((a, b))
    d.cited = [m.start() for m in CITATION.finditer(raw)]
    return d


def words_in(d: Doc, start: int, end: int) -> tuple[int, int]:
    """Word range that lies inside a character range."""
    return bisect_left(d.starts, start), bisect_right(d.ends, end)


def _sentences(d: Doc) -> None:
    first = 0
    for m in SENTENCE_END.finditer(d.raw):
        _, after = words_in(d, 0, m.start())
        if after <= first:
            continue
        last = d.raw[d.starts[after - 1]: m.start()].lower()
        if m.group()[0] == "." and (last in ABBREVIATIONS or (len(last) == 1 and last.isalpha())):
            continue
        d.sentences.append((first, after))
        first = after
    if first < len(d.words):
        d.sentences.append((first, len(d.words)))
