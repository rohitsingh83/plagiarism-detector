"""Read .txt, .md, .docx, .pdf and source files into plain text."""
import io
import re
import zipfile
from pathlib import PurePath
from xml.etree import ElementTree

from .code import LANGUAGES

MAX_BYTES = 8_000_000
MAX_UNPACKED = 40_000_000
MAX_CHARS = 200_000
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class CannotRead(ValueError):
    """The message is written for the person who uploaded the file."""


def extract(name: str, data: bytes) -> tuple[str, list[str]]:
    """Text of a file, and anything suspicious or lossy worth telling the reader."""
    if len(data) > MAX_BYTES:
        raise CannotRead(f"{name} is larger than 8 MB.")
    ext = PurePath(name).suffix.lower()
    if ext == ".docx":
        text, notes = _docx(name, data)
    elif ext == ".pdf":
        text, notes = _pdf(name, data)
    elif ext in {".txt", ".md", ""} or ext in LANGUAGES:
        text, notes = _plain(data), []
    else:
        raise CannotRead(f"{name}: use a .txt, .md, .docx, .pdf or source code file.")
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\0", "")
    if not text.strip():
        raise CannotRead(f"No text found in {name}. A scanned PDF needs text recognition first.")
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS]
        notes.append("The file is very long, so only the first 200,000 characters were read.")
    return text, notes


def _plain(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _docx(name, data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > MAX_UNPACKED:
                raise CannotRead(f"{name} is too large once unpacked.")
            xml = z.read(info)
        if b"<!DOCTYPE" in xml[:2000]:
            raise CannotRead(f"{name} is not a normal Word file.")
        root = ElementTree.fromstring(xml)
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, NotImplementedError, RuntimeError) as e:
        raise CannotRead(f"{name} is not a Word file we can open.") from e
    paragraphs, hidden = [], 0
    for p in root.iter(W + "p"):
        line = []
        for run in p.iter(W + "r"):
            text = "".join(t.text or "" if t.tag == W + "t" else " " for t in run if t.tag in (W + "t", W + "tab", W + "br"))
            if _is_hidden(run):
                hidden += len(text.split())
            else:
                line.append(text)
        paragraphs.append("".join(line))
    notes = [f"{hidden} words were hidden in the file (white or hidden text). They were left out."] if hidden else []
    return "\n\n".join(x for x in paragraphs if x.strip()), notes


def _is_hidden(run) -> bool:
    style = run.find(W + "rPr")
    if style is None:
        return False
    vanish, color = style.find(W + "vanish"), style.find(W + "color")
    if vanish is not None and vanish.get(W + "val", "1") not in ("0", "false"):
        return True
    return color is not None and color.get(W + "val", "").upper() == "FFFFFF" and style.find(W + "shd") is None \
        and style.find(W + "highlight") is None


def _pdf(name, data):
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages[:200]]
    except Exception as e:   # pypdf raises many kinds of error on damaged files
        raise CannotRead(f"{name} is not a PDF we can open. It may be damaged or locked.") from e
    text = "\n\n".join(pages)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)          # join words split at a line end
    return re.sub(r"(?<![.!?:\n])\n(?!\n)", " ", text), []
