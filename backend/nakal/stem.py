"""Porter's stemmer (1980), and a light suffix stripper for Hindi.

Stemming maps "compute", "computing" and "computed" to one form, so changing
the ending of a word does not hide a match.
"""
from functools import lru_cache

VOWELS = set("aeiou")


def _is_cons(w: str, i: int) -> bool:
    if w[i] in VOWELS:
        return False
    if w[i] == "y":
        return i == 0 or not _is_cons(w, i - 1)
    return True


def _measure(w: str) -> int:
    """How many vowel-to-consonant changes the word has: tree 0, trouble 1, private 2."""
    m, previous_vowel = 0, False
    for i in range(len(w)):
        cons = _is_cons(w, i)
        if cons and previous_vowel:
            m += 1
        previous_vowel = not cons
    return m


def _has_vowel(w: str) -> bool:
    return any(not _is_cons(w, i) for i in range(len(w)))


def _double_cons(w: str) -> bool:
    return len(w) > 1 and w[-1] == w[-2] and _is_cons(w, len(w) - 1)


def _cvc(w: str) -> bool:
    n = len(w)
    return (n > 2 and _is_cons(w, n - 3) and not _is_cons(w, n - 2)
            and _is_cons(w, n - 1) and w[-1] not in "wxy")


STEP2 = [("ational", "ate"), ("tional", "tion"), ("enci", "ence"), ("anci", "ance"), ("izer", "ize"),
         ("abli", "able"), ("alli", "al"), ("entli", "ent"), ("eli", "e"), ("ousli", "ous"),
         ("ization", "ize"), ("ation", "ate"), ("ator", "ate"), ("alism", "al"), ("iveness", "ive"),
         ("fulness", "ful"), ("ousness", "ous"), ("aliti", "al"), ("iviti", "ive"), ("biliti", "ble")]
STEP3 = [("icate", "ic"), ("ative", ""), ("alize", "al"), ("iciti", "ic"), ("ical", "ic"), ("ful", ""), ("ness", "")]
STEP4 = ["ement", "ance", "ence", "able", "ible", "ment", "ant", "ent", "ism", "ate", "iti", "ous", "ive", "ize",
         "ion", "al", "er", "ic", "ou"]


def _swap(w: str, rules) -> str:
    """Apply the first rule whose ending fits, if what is left has a measure above 0."""
    for end, new in rules:
        if w.endswith(end):
            root = w[: -len(end)]
            return root + new if _measure(root) > 0 else w
    return w


@lru_cache(maxsize=200_000)
def porter(w: str) -> str:
    if len(w) < 3:
        return w
    # Step 1a: plurals
    if w.endswith("sses") or w.endswith("ies"):
        w = w[:-2]
    elif w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    # Step 1b: -ed and -ing
    if w.endswith("eed"):
        if _measure(w[:-3]) > 0:
            w = w[:-1]
    else:
        root = w[:-2] if w.endswith("ed") else w[:-3] if w.endswith("ing") else None
        if root is not None and _has_vowel(root):
            w = root
            if w.endswith(("at", "bl", "iz")):
                w += "e"
            elif _double_cons(w) and w[-1] not in "lsz":
                w = w[:-1]
            elif _measure(w) == 1 and _cvc(w):
                w += "e"
    # Step 1c: happy -> happi
    if w.endswith("y") and _has_vowel(w[:-1]):
        w = w[:-1] + "i"
    # Steps 2 and 3: long endings become shorter ones
    w = _swap(w, STEP2)
    w = _swap(w, STEP3)
    # Step 4: drop the remaining ending
    for end in STEP4:
        if w.endswith(end):
            root = w[: -len(end)]
            if _measure(root) > 1 and (end != "ion" or root[-1:] in ("s", "t")):
                w = root
            break
    # Step 5: tidy a final e or double l
    if w.endswith("e"):
        root = w[:-1]
        m = _measure(root)
        if m > 1 or (m == 1 and not _cvc(root)):
            w = root
    if w.endswith("ll") and _measure(w) > 1:
        w = w[:-1]
    return w


# Case and plural endings, longest first (after Ramanathan and Rao, 2003).
HINDI = sorted("ियों ियाँ ियां ाओं ुओं ाएं ाएँ ुएं ुएँ ताओं ताएं ों ें ीं ीय ाई ाए ने नी ना ते ता ती ो े ू ु ी ि ा".split(),
               key=len, reverse=True)


@lru_cache(maxsize=50_000)
def hindi(w: str) -> str:
    for end in HINDI:
        if w.endswith(end) and len(w) - len(end) >= 2:
            return w[: -len(end)]
    return w


def stem(w: str) -> str:
    if w.isascii():
        return porter(w) if w.isalpha() else w
    return hindi(w) if "\u0900" <= w[0] <= "\u097f" else w
