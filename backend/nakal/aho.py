"""Aho-Corasick: find many phrases in one pass over the text.

It is a trie with KMP's idea added: when a word does not fit, follow the fail
link to the longest ending that is still the start of some phrase. Used to
skip the question paper and other text every student is allowed to repeat.
"""
from collections import deque
from collections.abc import Iterable, Sequence


class AhoCorasick:
    def __init__(self, patterns: Iterable[Sequence]):
        self.next: list[dict] = [{}]
        self.fail = [0]
        self.out: list[list[int]] = [[]]   # lengths of the patterns that end at each node
        for p in patterns:
            if p:
                self._add(p)
        self._link()

    def _add(self, p):
        node = 0
        for c in p:
            if c not in self.next[node]:
                self.next[node][c] = len(self.next)
                self.next.append({})
                self.fail.append(0)
                self.out.append([])
            node = self.next[node][c]
        if len(p) not in self.out[node]:
            self.out[node].append(len(p))

    def _step(self, node, c):
        while node and c not in self.next[node]:
            node = self.fail[node]
        return self.next[node].get(c, 0)

    def _link(self):
        """Breadth first, so every fail link points to a node that is already finished."""
        queue = deque(self.next[0].values())
        while queue:
            node = queue.popleft()
            for c, child in self.next[node].items():
                self.fail[child] = self._step(self.fail[node], c)
                self.out[child] = self.out[child] + self.out[self.fail[child]]
                queue.append(child)

    def find(self, t: Sequence) -> list[tuple[int, int]]:
        """(start, end) of every phrase in t."""
        node, found = 0, []
        for i, c in enumerate(t):
            node = self._step(node, c)
            found += [(i + 1 - n, i + 1) for n in self.out[node]]
        return found
