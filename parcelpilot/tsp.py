"""
Phase 3b - Route maker (Travelling Salesman approximation).

Once Dijkstra has produced the shortest road distance between every pair of
stops (the "metric closure"), ordering the stops is a TSP instance - NP-hard,
so an exact answer is infeasible beyond ~15 stops. ParcelPilot therefore uses:

1. Nearest-Neighbour (NN) construction  - O(k^2)
       start at the depot; repeatedly drive to the closest unvisited stop;
       finally return to the depot. On metric instances NN is an
       O(log k)-approximation and in practice is ~25% above optimal.

2. 2-opt local improvement               - O(k^2) per pass
       repeatedly reverse a segment of the tour when that removes two crossing
       edges and shortens the tour. Never makes the tour worse.

3. Held-Karp exact DP                    - O(k^2 * 2^k)
       only for k <= 12 stops; used to MEASURE the approximation ratio of
       NN and NN+2-opt in the tests and benchmarks.
"""

from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

Matrix = Dict[int, Dict[int, float]]


def tour_length(tour: Sequence[int], matrix: Matrix) -> float:
    """Sum of consecutive leg distances of a closed tour [depot, ..., depot]."""
    return sum(matrix[tour[i]][tour[i + 1]] for i in range(len(tour) - 1))


def nearest_neighbour(matrix: Matrix, start: int, stops: Sequence[int]) -> List[int]:
    """Greedy NN tour. Returns [start, s_a, s_b, ..., start].
    Ties are broken by node id so the result is deterministic."""
    unvisited = set(s for s in stops if s != start)
    tour, cur = [start], start
    while unvisited:
        nxt = min(unvisited, key=lambda s: (matrix[cur][s], s))
        tour.append(nxt)
        unvisited.remove(nxt)
        cur = nxt
    tour.append(start)
    return tour


def two_opt(tour: List[int], matrix: Matrix, max_passes: int = 50) -> Tuple[List[int], int]:
    """First-improvement 2-opt. Endpoints (the depot) stay fixed.

    For edges (a,b) and (c,d) the move replaces them with (a,c) and (b,d) by
    reversing the segment b..c. Returns (improved_tour, number_of_moves)."""
    best = tour[:]
    n = len(best)
    moves = 0
    eps = 1e-9
    for _ in range(max_passes):
        improved = False
        for i in range(1, n - 2):
            a, b = best[i - 1], best[i]
            for j in range(i + 1, n - 1):
                c, d = best[j], best[j + 1]
                delta = (matrix[a][c] + matrix[b][d]) - (matrix[a][b] + matrix[c][d])
                if delta < -eps:
                    best[i:j + 1] = reversed(best[i:j + 1])
                    moves += 1
                    improved = True
                    b = best[i]                  # edge (a,b) changed after reversal
        if not improved:
            break
    return best, moves


def held_karp(matrix: Matrix, start: int, stops: Sequence[int]) -> Tuple[float, List[int]]:
    """Exact TSP by bitmask DP. dp[mask][j] = shortest path that starts at the
    depot, visits exactly the stops in `mask` and ends at stop j."""
    nodes = [s for s in dict.fromkeys(stops) if s != start]
    k = len(nodes)
    if k == 0:
        return 0.0, [start, start]
    if k > 13:
        raise ValueError("Held-Karp is exponential; use k <= 13")
    INF = float("inf")
    FULL = 1 << k
    dp = [[INF] * k for _ in range(FULL)]
    parent = [[-1] * k for _ in range(FULL)]
    for j in range(k):
        dp[1 << j][j] = matrix[start][nodes[j]]
    for mask in range(FULL):
        for j in range(k):
            cur = dp[mask][j]
            if cur == INF or not (mask >> j) & 1:
                continue
            for nxt in range(k):
                if (mask >> nxt) & 1:
                    continue
                nm = mask | (1 << nxt)
                cand = cur + matrix[nodes[j]][nodes[nxt]]
                if cand < dp[nm][nxt]:
                    dp[nm][nxt] = cand
                    parent[nm][nxt] = j
    best, last = INF, -1
    for j in range(k):
        cand = dp[FULL - 1][j] + matrix[nodes[j]][start]
        if cand < best:
            best, last = cand, j
    # rebuild
    order, mask = [], FULL - 1
    while last != -1:
        order.append(nodes[last])
        prev = parent[mask][last]
        mask ^= 1 << last
        last = prev
    return best, [start] + order[::-1] + [start]
