"""What the detector must and must not find."""
import io
import json

import pytest

from nakal import classroom, code
from nakal.api import ROOT, library
from nakal.detect import Corpus, check
from nakal.ingest import CannotRead, extract
from nakal.text import read

SOURCE = """The monsoon brings most of the yearly rain to the Indian subcontinent. Farmers wait for the first clouds
in June, because the sowing of rice depends on wet fields. When the rains are late, prices in the city markets rise
within a few weeks. Weather offices now use satellites and ocean buoys to predict the arrival of the winds."""


@pytest.fixture
def corpus():
    c = Corpus()
    c.add("monsoon", read(SOURCE))
    c.add("solar", library.corpus.docs["solar-energy"])
    return c


def kinds(text, corpus, **kw):
    return [m.kind for m in check(read(text), corpus, **kw).matches]


# --- reading text ---

def test_every_word_points_at_its_place_in_the_original():
    raw = "  “Don’t panic!”  The café’s naïve ﬁsh\n\ncost ₹1,200 — e.g. two. नमस्ते दुनिया।"
    d = read(raw)
    assert d.words == ["dont", "panic", "the", "cafe", "naive", "fish", "cost", "1", "200", "e", "g", "two", "नमस्ते", "दुनिया"]
    assert raw[d.starts[3]:d.ends[3]] == "café’s" and raw[d.starts[5]:d.ends[5]] == "ﬁsh"


def test_sentences_are_not_cut_at_abbreviations():
    d = read("Dr. Rao met Mr. K. Iyer at 5. They talked. वह गया। वह आया।")
    assert [d.words[a] for a, _ in d.sentences] == ["dr", "they", "वह", "वह"]


def test_disguised_letters_are_folded_and_reported():
    d = read("The d\u0435tector s\u200bees this")     # Cyrillic e, zero-width space
    assert d.words == ["the", "detector", "sees", "this"]
    assert set(d.tricks) == {"lookalike", "invisible"}


def test_soft_hyphens_are_removed_but_not_suspicious():
    d = read("\ufeffcom\u00adpression works")
    assert d.words == ["compression", "works"] and not d.tricks


def test_copied_run_does_not_spill_into_the_next_sentence(corpus):
    r = check(read("The sowing of rice depends on wet fields. When the river is high we stay at home."), corpus)
    assert [(m.a, m.b) for m in r.matches] == [(0, 8)]


def test_real_scripts_are_not_reported_as_tricks():
    assert not read("Привет мир. Ελληνικά. क्\u200dष और र्\u200dय. Crème brûlée").tricks
    assert read("Привет").words == ["привет"]


# --- finding matches ---

def test_exact_copy(corpus):
    r = check(read(SOURCE), corpus)
    assert r.score == 100 and {m.kind for m in r.matches} == {"copied"}


def test_case_punctuation_and_line_breaks_do_not_hide_a_copy(corpus):
    messy = SOURCE.upper().replace(".", " ;;").replace(" ", "\n")
    assert check(read(messy), corpus).score == 100


def test_edited(corpus):
    r = check(read("Farmers wait for the first big clouds of June, since the sowing of rice depends on wet fields."), corpus)
    assert [m.kind for m in r.matches] == ["edited"] and r.matches[0].source == "monsoon"


def test_reworded_with_a_synonym(corpus):
    text = "If rains come late, the price at a market in the city climbs after a few weeks."
    assert kinds(text, corpus) == ["reworded"]


def test_same_topic_in_own_words_is_not_flagged(corpus):
    text = ("Last July our lane flooded up to my knees. My uncle grows vegetables near Karnal and he says the soil "
            "stays soft until Diwali. I like the smell of the first shower more than anything else in the year.")
    assert check(read(text), corpus).score == 0


def test_quotes_and_citations(corpus):
    line = "the sowing of rice depends on wet fields"
    cited = check(read(f'As the report says, "{line}" (Rao, 2019). I agree with it.'), corpus)
    assert [m.kind for m in cited.matches] == ["cited"] and cited.score == 0
    assert kinds(f'He wrote, "{line}" and left.', corpus) == ["quoted"]
    bare = check(read(f"We know that {line} (Rao, 2019)."), corpus).matches[0]
    assert bare.kind == "copied" and "quotation marks" in bare.note


def test_question_text_is_ignored(corpus):
    question = "Explain why the sowing of rice depends on wet fields and heavy rain."
    text = question + " My answer is that seedlings drown weeds."
    assert check(read(text), corpus).score > 0
    r = check(read(text), corpus, ignore=[read(question)])
    assert r.score == 0 and len(r.ignored) == 1


def test_matches_never_overlap_and_score_stays_in_range():
    docs = library.corpus.docs
    for source in ("solar-energy", "database", "gene", "hi-oxygen"):
        words = docs[source].raw.split()
        for step in (3, 7, 11):    # drop every nth word
            text = " ".join(w for i, w in enumerate(words[:600]) if i % step)
            r = check(read(text), library.corpus)
            assert 0 < r.score <= 100
            assert all(x.b <= y.a for x, y in zip(r.matches, r.matches[1:]))
            assert all(m.a < m.b and m.sa < m.sb for m in r.matches)


def test_two_sources_in_one_essay():
    d = library.corpus.docs
    text = d["database"].raw[:500] + "\n\n" + d["gene"].raw[:500]
    r = check(read(text), library.corpus)
    assert {m.source for m in r.matches} == {"database", "gene"} and r.score >= 95


@pytest.mark.parametrize("name,low,high,want", [
    ("solar", 20, 35, {"copied", "edited", "reworded", "cited"}), ("disguised", 45, 65, {"copied"}),
    ("hindi", 30, 50, {"copied", "edited"}), ("own", 0, 0, set())])
def test_samples(name, low, high, want):
    r = check(read((ROOT / f"data/samples/check/{name}.txt").read_text()), library.corpus)
    assert low <= r.score <= high and {m.kind for m in r.matches} == want


def test_empty_and_tiny_submissions(corpus):
    for text in ("", "...", "Yes", "a b c"):
        assert check(read(text), corpus).score == 0
    assert check(read("hello world"), Corpus()).matches == []


# --- the whole class ---

def essays():
    folder = ROOT / "data/samples/essays"
    return {p.stem[:2]: read(p.read_text()) for p in folder.glob("[0-9]*.txt")}


def test_class_finds_every_planted_copy_without_comparing_every_pair():
    question = read((ROOT / "data/samples/essays/_question.txt").read_text())
    r = classroom.essays(essays(), [question])
    strong = {frozenset((p["a"], p["b"])) for p in r["pairs"] if p["score"] >= 30}
    assert strong == {frozenset(p) for p in [("01", "02"), ("02", "03"), ("01", "03"), ("05", "06"), ("08", "09")]}
    assert r["compared"] < r["possible"] / 4


def test_lsh_and_fingerprints_miss_nothing_that_a_full_comparison_finds():
    docs = essays()
    corpus = Corpus()
    for n, d in docs.items():
        corpus.add(n, d)
    slow = {frozenset((a, b)) for a in docs for b in docs if a != b and check(docs[a], corpus, {b}).score >= 10}
    fast = {frozenset((p["a"], p["b"])) for p in classroom.essays(docs)["pairs"] if p["score"] >= 10}
    assert fast == slow


def program(name):
    p = next((ROOT / "data/samples/code").glob(f"{name}*.py"))
    return code.lex(p.read_text(), p.name)


def test_renamed_and_reordered_program_is_caught():
    value, _ = code.compare(program("01"), program("02"))
    assert value > 0.9
    assert code.tree_similarity(program("01").raw, program("02").raw) > 0.9
    assert code.compare(program("01"), program("03"))[0] < 0.3


def test_starter_code_is_not_evidence():
    a, b = program("01"), program("02")
    assert code.compare(a, b, starter=a)[0] < 0.1


def test_lexer_drops_comments_and_joins_equal_ideas():
    a = code.lex("// sum\nfor (int i = 0; i < n; i++) { total += x[i]; } /* end */", "a.java")
    b = code.lex("for (long k = 0; k < m; k++) sum += arr[k];", "b.java")
    assert a.symbols == b.symbols
    assert code.lex("x = 7 // 2  # half", "a.py").symbols == ["NAME", "=", "NUM", "//", "NUM"]
    assert code.lex("#include <stdio.h>", "a.c").symbols[0] == "#"
    assert code.lex('s = "never closed', "a.py").symbols == ["NAME", "=", "STR"]


def test_tree_hash_ignores_the_order_of_a_sum():
    a, b = "def f(a, b):\n    return a + b * 2\n", "def g(x, y):\n    return y * 2 + x\n"
    assert code.tree_similarity(a, b) == 1
    assert code.tree_similarity("def broken(", a) is None


# --- files ---

def docx(*runs):
    from docx import Document
    from docx.shared import RGBColor
    d = Document()
    p = d.add_paragraph()
    for text, white in runs:
        r = p.add_run(text)
        if white:
            r.font.color.rgb = RGBColor(255, 255, 255)
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


def test_word_file_with_hidden_text():
    text, notes = extract("a.docx", docx(("Visible words here.", False), (" secret padding", True)))
    assert text.strip() == "Visible words here." and notes[0].startswith("2 words were hidden")


def test_pdf():
    stream = b"BT /F1 12 Tf 72 720 Td (Copied from a PDF page) Tj ET"
    objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
               b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    pdf, places = b"%PDF-1.4\n", []
    for i, o in enumerate(objects, 1):
        places.append(len(pdf))
        pdf += b"%d 0 obj%s endobj\n" % (i, o)
    table = b"0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % x for x in places)
    pdf += b"xref\n0 6\n%strailer<</Root 1 0 R/Size 6>>\nstartxref\n%d\n%%%%EOF" % (table, len(pdf))
    assert extract("a.pdf", pdf)[0].strip() == "Copied from a PDF page"


@pytest.mark.parametrize("name,data", [("a.exe", b"MZ"), ("a.docx", b"not a zip"), ("a.pdf", b"junk"), ("a.txt", b"  \n"),
                                       ("big.txt", b"a" * 8_000_001)])
def test_bad_files_are_explained(name, data):
    with pytest.raises(CannotRead, match=name):
        extract(name, data)


def test_encodings():
    assert extract("a.txt", "naïve".encode("cp1252"))[0] == "naïve"
    assert extract("a.txt", "नकल".encode("utf-16"))[0] == "नकल"


def test_stored_accuracy_is_what_the_readme_claims():
    e = json.loads((ROOT / "data/evaluation.json").read_text())["essays"]
    assert e["nakal"]["accuracy"] > e["template"]["accuracy"] and max(e["levels"][0]["scores"]) < 10
