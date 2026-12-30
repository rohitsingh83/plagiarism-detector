import pytest
from fastapi.testclient import TestClient

from nakal.api import app, library

client = TestClient(app)
TEXT = """My own notes on kite flying. A kite needs a tail when the wind is rough, and a lighter paper when it is calm.
The string is coated with rice paste in our lane, which I do not like because birds get hurt every January."""


def test_info_and_pages():
    i = client.get("/api/info").json()
    assert i["documents"] == 87 and len(i["samples"]) == 4
    for s in i["samples"]:
        assert client.get(f"/api/samples/check/{s['id']}").json()["text"]
    assert client.get("/api/samples/check/..%2f..%2frequirements").status_code == 404
    assert client.get("/api/samples/class/secret").status_code == 404


@pytest.mark.parametrize("name", ["solar", "disguised", "hindi", "own"])
def test_highlights_point_at_equal_words(name):
    text = client.get(f"/api/samples/check/{name}").json()["text"]
    r = client.post("/api/analyze", json={"text": text}).json()
    end = 0
    for m in r["matches"]:
        assert end <= m["start"] < m["end"] <= len(text)
        end = m["end"]
        source = library.corpus.docs[m["source"]].raw
        assert source[m["passage_at"]:][:len(m["passage"])] == m["passage"]
        for a, b, c, d, kind in m["pairs"]:
            assert m["start"] <= a < b <= m["end"] and m["s_start"] <= c < d <= m["s_end"]
            if kind == "same" and name == "solar":
                assert text[a:b].lower().split()[0].strip(",.") == source[c:d].lower().split()[0].strip(",.")


def test_add_check_find_and_remove():
    d = client.post("/api/index", json={"title": "Kites!", "text": TEXT}).json()
    assert d["mine"] and d["words"] > 30
    again = client.post("/api/index", json={"title": "Copy", "text": TEXT.replace("January", "winter")})
    assert again.status_code == 409 and "Kites!" in again.json()["detail"]
    r = client.post("/api/analyze", json={"text": TEXT}).json()
    assert r["score"] == 100 and r["level"] == "serious" and r["sources"][0]["title"] == "Kites!"
    hits = client.get("/api/find", params={"q": "RICE, paste"}).json()
    assert [h["hit"] for h in hits] == ["rice paste"] and hits[0]["id"] == d["id"]
    from nakal.library import Library
    assert d["id"] in Library(library.own / "none", library.own).info          # it survives a restart
    assert client.delete(f"/api/library/{d['id']}").status_code == 204
    assert client.post("/api/analyze", json={"text": TEXT}).json()["score"] == 0
    assert client.delete("/api/library/solar-energy").status_code == 404        # shipped documents stay
    assert client.get(f"/api/library/{d['id']}").status_code == 404


def test_uploads_report_each_file():
    files = [("files", ("a.txt", b"hello there", "text/plain")), ("files", ("b.exe", b"MZ", "application/x"))]
    a, b = client.post("/api/extract", files=files).json()
    assert a["text"] == "hello there" and "error" in b


@pytest.mark.parametrize("kind,first", [("essays", {"08 Tara Nair", "09 Vikram Rao"}), ("code", {"01_anita.py", "02_bharat.py"})])
def test_class(kind, first):
    s = client.get(f"/api/samples/class/{kind}").json()
    r = client.post("/api/class", json=s).json()
    top = r["pairs"][0]
    assert {top["a"], top["b"]} == first and top["score"] >= 95
    assert top["longest"] >= 40
    texts = {f["name"]: f["text"] for f in s["files"]}
    for m in top["matches"]:
        assert texts[top["a"]][m["start"]:m["end"]] and texts[top["b"]][m["s_start"]:m["s_end"]]
    if kind == "essays":
        assert set(r["library"]) == {"05 Rohan Gupta", "06 Sana Qureshi"}


def test_bad_requests():
    post = client.post
    assert post("/api/analyze", json={"text": " ... "}).status_code == 422
    assert post("/api/class", json={"files": [{"name": "a", "text": "x"}]}).status_code == 422
    assert post("/api/class", json={"files": [{"name": "a", "text": "x"}] * 2}).status_code == 422
    assert post("/api/class", json={"files": [{"name": "a", "text": ""}, {"name": "b", "text": ""}]}).json()["pairs"] == []
    assert post("/api/index", json={"title": "x", "text": "!!!"}).status_code == 422
    assert post("/api/lab/search", json={"text": "ab", "pattern": "abc"}).status_code == 422
    assert post("/api/lab/winnow", json={"text": "a b", "k": 5, "t": 2}).status_code == 422
    assert client.get("/api/lab/lsh", params={"bands": 0}).status_code == 422
    assert client.get("/api/find", params={"q": "!!"}).json() == []


def test_lab():
    r = client.post("/api/lab/search", json={"text": "ababcabab", "pattern": "abab"}).json()
    assert r["table"] == [0, 0, 1, 2] and set(r["runs"]) == {"naive", "kmp", "rabin_karp", "horspool"}
    w = client.post("/api/lab/winnow", json={"text": "a rose is a rose is a rose", "k": 2, "t": 4}).json()
    assert w["window"] == 3 and len(w["shingles"]) == len(w["hashes"]) == 7 and w["kept"]
    curve = client.get("/api/lab/lsh").json()
    assert curve[0] == 0 and curve[-1] == 1 and curve == sorted(curve)
    assert client.get("/api/accuracy").json()["essays"]["answers"] == 95


def test_public_library_is_read_only(monkeypatch):
    monkeypatch.setattr("nakal.api.PUBLIC", True)
    assert client.get("/api/info").json()["public"]
    assert client.post("/api/index", json={"title": "Kites", "text": TEXT}).status_code == 403
    assert client.delete("/api/library/solar-energy").status_code == 403
    assert client.post("/api/analyze", json={"text": TEXT}).status_code == 200
