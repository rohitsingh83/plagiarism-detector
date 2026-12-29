"""Disjoint sets, and Kruskal's algorithm on top of them."""
from collections.abc import Iterable


class UnionFind:
    def __init__(self, items: Iterable):
        self.parent = {x: x for x in items}
        self.size = dict.fromkeys(self.parent, 1)

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]   # path halving
            x = self.parent[x]
        return x

    def union(self, a, b) -> bool:
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        if self.size[a] < self.size[b]:
            a, b = b, a
        self.parent[b] = a
        self.size[a] += self.size[b]
        return True

    def groups(self) -> list[list]:
        out = {}
        for x in self.parent:
            out.setdefault(self.find(x), []).append(x)
        return list(out.values())


def strongest_links(items: Iterable, edges: Iterable[tuple]) -> tuple[list[tuple], list[list]]:
    """Maximum spanning forest of (a, b, similarity) edges, and the groups it joins."""
    uf = UnionFind(items)
    tree = [e for e in sorted(edges, key=lambda e: -e[2]) if uf.union(e[0], e[1])]
    return tree, uf.groups()
