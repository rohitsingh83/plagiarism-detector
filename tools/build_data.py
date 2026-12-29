"""Build data/library and data/synonyms.txt from public sources.

    python tools/build_data.py SQUAD_DIR XQUAD_DIR WORDNET_DICT_DIR

SQUAD_DIR        a clone of github.com/rajpurkar/SQuAD-explorer
XQUAD_DIR        a clone of github.com/google-deepmind/xquad
WORDNET_DICT_DIR the dict folder of the npm package wordnet-db
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
ENGLISH = """Computer Database Unicode ASCII USB Software_testing Data_compression Computer_security
Web_browser Transistor Packet_switching Computational_complexity_theory Prime_number Group_(mathematics)
John_von_Neumann Alexander_Graham_Bell Nikola_Tesla Richard_Feynman Internet_service_provider
Intellectual_property Copyright_infringement Solar_energy Renewable_energy_commercialization Energy Force
Electric_motor Capacitor Light-emitting_diode Steam_engine Oxygen Hydrogen Uranium Copper Glass Biodiversity
Amazon_rainforest Chloroplast Genome Gene Brain Bacteria Immune_system Antibiotics Tuberculosis Asthma Memory
Bird_migration Digestion Nutrition Education University Teacher Economic_inequality Child_labour Rule_of_law
Civil_disobedience Federalism Imperialism British_Empire East_India_Company Age_of_Enlightenment
On_the_Origin_of_Species History_of_India New_Delhi Rajasthan Himachal_Pradesh Hyderabad Sanskrit Buddhism
Hindu_philosophy Time Paper Architecture Communication Railway_electrification_system Space_Race Apollo_program
Intergovernmental_Panel_on_Climate_Change Geology Kathmandu Black_Death""".split()
HINDI = ["Nikola_Tesla", "Amazon_rainforest", "Oxygen", "Steam_engine", "Immune_system", "Prime_number"]


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def library(squad, xquad):
    out = ROOT / "data" / "library"
    out.mkdir(parents=True, exist_ok=True)
    articles = {}
    for part in ("train", "dev"):
        for a in json.loads((squad / f"dataset/{part}-v1.1.json").read_text())["data"]:
            articles[unquote(a["title"])] = [p["context"].strip() for p in a["paragraphs"]]
    index = []

    def save(name, title, paragraphs, lang, source):
        (out / f"{name}.txt").write_text("\n\n".join(paragraphs) + "\n", encoding="utf-8")
        index.append({"id": name, "title": title, "lang": lang, "source": source})

    for t in ENGLISH:
        save(slug(t), t.replace("_", " "), articles[t], "en", f"https://en.wikipedia.org/wiki/{t}")
    hindi = {a["title"]: a for a in json.loads((xquad / "xquad.hi.json").read_text())["data"]}
    for t in HINDI:
        save("hi-" + slug(t), t.replace("_", " ") + " (Hindi)", [p["context"].strip() for p in hindi[t]["paragraphs"]],
             "hi", "https://github.com/google-deepmind/xquad")
    (out / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(len(index), "documents")


def synonyms(wn):
    """Keep a pair only when the shared meaning is one of the first two of both words."""
    senses, lines = {}, set()
    for pos in ("noun", "verb", "adj", "adv"):
        rank = {}
        for line in (wn / f"index.{pos}").read_text().splitlines():
            if line.startswith(" "):
                continue
            f = line.split()
            count, pointers = int(f[2]), int(f[3])
            rank[f[0]] = f[6 + pointers:][:2]
            assert len(f) == 6 + pointers + count
        for line in (wn / f"data.{pos}").read_text().splitlines():
            if line.startswith(" "):
                continue
            f = line.split()
            words = {re.sub(r"\(.*", "", f[4 + 2 * i]).lower() for i in range(int(f[3], 16))}
            words = sorted(w for w in words if re.fullmatch(r"[a-z]{3,}", w) and f[0] in rank.get(w, ()))
            if len(words) > 1:
                lines.add(" ".join(words))
    (ROOT / "data" / "synonyms.txt").write_text("\n".join(sorted(lines)) + "\n")
    print(len(lines), "synonym groups")


if __name__ == "__main__":
    a, b, c = map(Path, sys.argv[1:4])
    library(a, b)
    synonyms(c)
