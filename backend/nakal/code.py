"""Compare programs by structure, not by spelling.

A small lexer turns source code into tokens. Names, numbers and strings become
placeholders, and comments and layout disappear, so renaming every variable
changes nothing. The token streams are then compared like sentences: winnowing
finds candidate pairs and greedy string tiling measures the overlap.
"""
import ast
import re
from collections import Counter
from dataclasses import dataclass

from .hashing import text_hash
from .tiling import tile

LANGUAGES = {".py": "python", ".java": "c-like", ".c": "c-like", ".h": "c-like", ".cpp": "c-like", ".cc": "c-like",
             ".cs": "c-like", ".js": "c-like", ".ts": "c-like", ".jsx": "c-like", ".tsx": "c-like", ".go": "c-like"}
KEYWORDS = {
    "python": set("""and as assert async await break class continue def del elif else except finally for from global if
        import in is lambda nonlocal not or pass raise return try while with yield True False None print range len
        input int str float list dict set append""".split()),
    "c-like": set("""abstract boolean bool break byte case catch char class const continue default do double else enum
        extends false final finally float for foreach func function if implements import include instanceof int interface
        let long namespace new null package private protected public return short static string String struct super
        switch template this throw throws true try type typedef typename typeof undefined union unsigned using var void
        volatile while System out print println printf cout cin scanf Scanner nextInt nextDouble nextLine Math""".split()),
}
TOKEN = re.compile(r"""
    (?P<comment>//[^\n]*|/\*.*?(?:\*/|\Z)|\#[^\n]*)
  | (?P<doc>\"\"\".*?(?:\"\"\"|\Z)|'''.*?(?:'''|\Z))
  | (?P<string>"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?|`(?:\\.|[^`\\])*`?)
  | (?P<number>\d[\w.]*)
  | (?P<name>[^\W\d]\w*)
  | (?P<op>[-+*/%=<>!&|^]=|&&|\|\||\+\+|--|<<|>>|=>|->|::|\*\*|//|[^\s\w])
""", re.X | re.S)
# Different spellings of one idea get one symbol. This beats swapping `for` for `while`,
# or `x++` for `x += 1`.
SAME_IDEA = {"for": "LOOP", "while": "LOOP", "foreach": "LOOP", "println": "PRINT", "printf": "PRINT", "print": "PRINT",
             "float": "REAL", "double": "REAL", "int": "INT", "long": "INT", "short": "INT", "byte": "INT",
             "elif": "if", "switch": "if"}
# Punctuation and modifiers say nothing about who wrote the code.
NOISE = set("; { } ( ) , final public private protected static".split())
LEAST = 7            # shortest shared run of tokens


@dataclass
class Program:
    raw: str
    symbols: list[str]
    starts: list[int]
    ends: list[int]
    language: str

    def __len__(self):
        return len(self.symbols)


def language_of(name: str, raw: str = "") -> str:
    for ext, lang in LANGUAGES.items():
        if name.lower().endswith(ext):
            return lang
    return "python" if re.search(r"^\s*(def |import |from |print\()", raw, re.M) and "{" not in raw else "c-like"


def lex(raw: str, name: str = "") -> Program:
    lang = language_of(name, raw)
    p = Program(raw, [], [], [], lang)
    pos = 0
    while m := TOKEN.search(raw, pos):
        kind, text = m.lastgroup, m.group()
        pos = m.end()
        if kind == "comment":
            if lang == "python" and text[0] == "/":      # // is division in Python
                kind, text, pos = "op", "//", m.start() + 2
            elif lang == "c-like" and text[0] == "#":    # #include is not a comment in C
                kind, text, pos = "op", "#", m.start() + 1
            else:
                continue
        if kind == "doc":
            continue
        if kind == "name":
            symbol = SAME_IDEA.get(text, text) if text in KEYWORDS[lang] else "NAME"
        else:
            symbol = {"number": "NUM", "string": "STR"}.get(kind, text)
        if symbol in NOISE:
            continue
        p.symbols.append(symbol)
        p.starts.append(m.start())
        p.ends.append(pos)
    return p


def compare(a: Program, b: Program, starter: Program | None = None) -> tuple[float, list[tuple[int, int, int]]]:
    """Similarity from 0 to 1, and the shared tiles. Tokens that match the starter code are left out."""
    sa, sb = _without_starter(a, starter, "A"), _without_starter(b, starter, "B")
    tiles = tile(sa, sb, LEAST)
    size = sum(not s.startswith("\0") for s in sa) + sum(not s.startswith("\0") for s in sb)
    return (2 * sum(n for _, _, n in tiles) / size if size else 0.0), tiles


def _without_starter(p: Program, starter: Program | None, side: str) -> list[str]:
    symbols = list(p.symbols)
    if starter:
        for i, _, n in tile(p.symbols, starter.symbols, LEAST):
            for x in range(i, i + n):
                symbols[x] = f"\0{side}{x}"    # a symbol that can match nothing
    return symbols


# --- Python only: hash the syntax tree -------------------------------------------------------

def tree_hashes(raw: str, least: int = 8) -> Counter:
    """Hash of every subtree with at least `least` nodes, built from the leaves up (a Merkle tree).

    Names and constants are left out, and the operands of + and * are sorted, so `a + b`
    equals `y + x`. Two functions with one hash have the same shape, wherever they sit.
    """
    hashes = Counter()
    try:
        root = ast.parse(raw)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return hashes

    def visit(node) -> tuple[int, int]:
        size, parts = 1, []
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.expr_context, ast.arguments)) and not list(ast.iter_child_nodes(child)):
                continue
            h, n = visit(child)
            size += n
            parts.append(h)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mult)):
            parts.sort()
        h = text_hash(type(node).__name__ + ":" + ",".join(map(str, parts)))
        if size >= least and not isinstance(node, ast.Module):
            hashes[h] += 1
        return h, size

    try:
        visit(root)
    except RecursionError:
        return Counter()
    return hashes


def tree_similarity(a: str, b: str) -> float | None:
    x, y = tree_hashes(a), tree_hashes(b)
    if not x or not y:
        return None
    return 2 * sum((x & y).values()) / (sum(x.values()) + sum(y.values()))
