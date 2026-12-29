"""Suffix automaton: the longest run two documents share, in O(n + m).

The automaton is the smallest machine that accepts every substring of a
sequence. It has fewer than 2n states although there can be n(n+1)/2 substrings.
"""
from collections.abc import Sequence


class SuffixAutomaton:
    def __init__(self, s: Sequence = ()):
        self.next: list[dict] = [{}]
        self.link = [-1]
        self.length = [0]
        self.end = [0]        # one position just after an occurrence of this state's strings
        self.last = 0
        for c in s:
            self.add(c)

    def _state(self, length, link, edges, end):
        self.next.append(edges)
        self.link.append(link)
        self.length.append(length)
        self.end.append(end)
        return len(self.next) - 1

    def add(self, c):
        n = self.length[self.last] + 1
        cur, p = self._state(n, 0, {}, n), self.last
        while p != -1 and c not in self.next[p]:
            self.next[p][c] = cur
            p = self.link[p]
        if p != -1:
            q = self.next[p][c]
            if self.length[q] == self.length[p] + 1:
                self.link[cur] = q
            else:   # q also stands for longer strings, so split it
                clone = self._state(self.length[p] + 1, self.link[q], dict(self.next[q]), self.end[q])
                while p != -1 and self.next[p].get(c) == q:
                    self.next[p][c] = clone
                    p = self.link[p]
                self.link[q] = self.link[cur] = clone
        self.last = cur

    def longest_common(self, t: Sequence) -> tuple[int, int, int]:
        """(start in s, start in t, length) of the longest shared run."""
        best, state, n = (0, 0, 0), 0, 0
        for i, c in enumerate(t):
            while state and c not in self.next[state]:
                state = self.link[state]
                n = self.length[state]
            if c in self.next[state]:
                state = self.next[state][c]
                n += 1
            if n > best[2]:
                best = (self.end[state] - n, i + 1 - n, n)
        return best
