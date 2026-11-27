"""
Phase 3a - Customer graph & shortest paths (Dijkstra's Algorithm).

Graph format
------------
Undirected, weighted, sparse road network stored as an ADJACENCY LIST:

    adj = { node_id: [(neighbour_id, distance), ...], ... }

Adjacency lists use O(V + E) memory - far better than an O(V^2) matrix for a
road network where each junction touches only a few roads.

Dijkstra (binary heap, lazy deletion)
-------------------------------------
    dist[source] = 0, push (0, source)
    while heap not empty:
        d, u = pop-min
        if d > dist[u]: continue          # stale entry
        for (v, w) in adj[u]:
            if d + w < dist[v]:
                dist[v] = d + w; prev[v] = u; push (dist[v], v)

Time O((V + E) log V). Valid because all road distances are non-negative.

The planner needs distances between every pair of *stops* in a trip (not every
pair of nodes), so it runs Dijkstra once per stop -> k * O((V+E) log V), which
is much cheaper than Floyd-Warshall's O(V^3) when k << V.
"""

from __future__ import annotations

import heapq
import math
from typing import Dict, Iterable, List, Optional, Tuple

INF = math.inf


class Graph:
    """Weighted undirected graph backed by an adjacency list."""

    def __init__(self) -> None:
        self.adj: Dict[int, List[Tuple[int, float]]] = {}

    # ------------------------------------------------------------------ build
    def add_node(self, u: int) -> None:
        self.adj.setdefault(u, [])

    def add_edge(self, u: int, v: int, w: float) -> None:
        if w < 0:
            raise ValueError("Dijkstra requires non-negative edge weights")
        self.add_node(u); self.add_node(v)
        self.adj[u].append((v, w))
        self.adj[v].append((u, w))

    @classmethod
    def from_edges(cls, nodes: Iterable[int], edges: Iterable[Tuple[int, int, float]]) -> "Graph":
        g = cls()
        for n in nodes:
            g.add_node(n)
        for u, v, w in edges:
            g.add_edge(u, v, w)
        return g

    @property
    def num_nodes(self) -> int:
        return len(self.adj)

    @property
    def num_edges(self) -> int:
        return sum(len(n) for n in self.adj.values()) // 2

    # --------------------------------------------------------------- Dijkstra
    def dijkstra(self, source: int, targets: Optional[set] = None,
                 stats: Optional[dict] = None) -> Tuple[Dict[int, float], Dict[int, Optional[int]]]:
        """Single-source shortest paths.

        If `targets` is given the search stops early once all of them have been
        settled (an optimisation - results for settled nodes are exact).
        Returns (dist, prev) dictionaries.
        """
        dist: Dict[int, float] = {source: 0.0}
        prev: Dict[int, Optional[int]] = {source: None}
        settled = set()
        remaining = set(targets) if targets else None
        heap = [(0.0, source)]
        pops = relax = 0
        while heap:
            d, u = heapq.heappop(heap)
            pops += 1
            if u in settled:
                continue                      # stale heap entry (lazy deletion)
            settled.add(u)
            if remaining is not None:
                remaining.discard(u)
                if not remaining:
                    break
            for v, w in self.adj[u]:
                nd = d + w
                if nd < dist.get(v, INF):
                    dist[v] = nd
                    prev[v] = u
                    relax += 1
                    heapq.heappush(heap, (nd, v))
        if stats is not None:
            stats["heap_pops"] = stats.get("heap_pops", 0) + pops
            stats["relaxations"] = stats.get("relaxations", 0) + relax
        return dist, prev

    @staticmethod
    def build_path(prev: Dict[int, Optional[int]], target: int) -> List[int]:
        """Walk the predecessor map back from target to the source."""
        if target not in prev:
            return []
        path, cur = [], target
        while cur is not None:
            path.append(cur)
            cur = prev[cur]
        return path[::-1]

    def shortest_path(self, s: int, t: int) -> Tuple[float, List[int]]:
        dist, prev = self.dijkstra(s, targets={t})
        return dist.get(t, INF), self.build_path(prev, t)

    # ------------------------------------------------- metric closure for TSP
    def distance_matrix(self, nodes: List[int], stats: Optional[dict] = None,
                        cache: Optional[dict] = None):
        """Run Dijkstra from every node in `nodes`.

        If a `cache` dict is supplied, a FULL single-source run is stored per
        source and reused next time (memoisation across trips): a node that
        appears in several trips is searched only once per day.

        Returns
        -------
        matrix : dict[u][v] -> shortest road distance
        paths  : dict[(u, v)] -> list of node ids along the shortest road path
        """
        node_set = set(nodes)
        matrix: Dict[int, Dict[int, float]] = {}
        paths: Dict[Tuple[int, int], List[int]] = {}
        for u in nodes:
            if cache is not None:
                if u not in cache:
                    cache[u] = self.dijkstra(u, stats=stats)
                    if stats is not None:
                        stats["runs"] = stats.get("runs", 0) + 1
                dist, prev = cache[u]
            else:
                dist, prev = self.dijkstra(u, targets=node_set, stats=stats)
                if stats is not None:
                    stats["runs"] = stats.get("runs", 0) + 1
            matrix[u] = {}
            for v in nodes:
                matrix[u][v] = dist.get(v, INF)
                paths[(u, v)] = self.build_path(prev, v)
        return matrix, paths

    def is_connected(self) -> bool:
        if not self.adj:
            return True
        start = next(iter(self.adj))
        seen, stack = {start}, [start]
        while stack:
            u = stack.pop()
            for v, _ in self.adj[u]:
                if v not in seen:
                    seen.add(v); stack.append(v)
        return len(seen) == len(self.adj)


def floyd_warshall(nodes: List[int], edges: List[Tuple[int, int, float]]) -> Dict[int, Dict[int, float]]:
    """O(V^3) all-pairs reference implementation - used only in tests to
    cross-check Dijkstra's answers."""
    d = {u: {v: (0.0 if u == v else INF) for v in nodes} for u in nodes}
    for u, v, w in edges:
        if w < d[u][v]:
            d[u][v] = d[v][u] = w
    for k in nodes:
        dk = d[k]
        for i in nodes:
            dik = d[i][k]
            if dik == INF:
                continue
            di = d[i]
            for j in nodes:
                if dik + dk[j] < di[j]:
                    di[j] = dik + dk[j]
    return d
