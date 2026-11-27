"""
Phase 2b - Box filling (Dynamic Programming: 0/1 Knapsack).

Problem
-------
A van has an integer weight capacity W (kg). Each parcel i has an integer
weight w_i and a utility value v_i (priority points + urgency bonus). A parcel
is either loaded completely or not at all. Choose the subset that maximises
total value without exceeding W.

Recurrence (items processed in dispatch order 1..n)
---------------------------------------------------
    dp[i][c] = dp[i-1][c]                                   if w_i > c
    dp[i][c] = max(dp[i-1][c], dp[i-1][c - w_i] + v_i)      otherwise
    dp[0][c] = 0

Answer = dp[n][W]. The chosen set is recovered by walking back from (n, W):
if dp[i][c] != dp[i-1][c] item i was taken.

Complexity: O(n * W) time. Space O(n * W) for the full table version, or
O(W) values + n*W bits for the space-optimised version.

Also included
-------------
* greedy_knapsack      - value/weight ratio greedy (approximation, O(n log n));
                          with the "best single item" fix it is a 1/2-approx.
* brute_force_knapsack - O(2^n) exhaustive search; used only to VERIFY the DP.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Callable, List, Sequence, TypeVar

T = TypeVar("T")


@dataclass
class KnapsackResult:
    selected: list
    total_value: int
    total_weight: int
    table: List[List[int]] = field(default_factory=list)   # only for the 2-D variant
    cells: int = 0                                          # number of DP cells filled


def _w(x):
    return x.weight


def _v(x):
    return x.value


# --------------------------------------------------------------------------- #
# 1) Classic 2-D table DP (keeps the table for evidence / screenshots)
# --------------------------------------------------------------------------- #

def knapsack_dp(items: Sequence[T], capacity: int,
                weight: Callable[[T], int] = _w,
                value: Callable[[T], int] = _v,
                keep_table: bool = True) -> KnapsackResult:
    n = len(items)
    W = int(capacity)
    ws = [int(weight(it)) for it in items]
    vs = [int(value(it)) for it in items]

    dp = [[0] * (W + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        wi, vi = ws[i - 1], vs[i - 1]
        prev, cur = dp[i - 1], dp[i]
        for c in range(W + 1):
            best = prev[c]                       # option 1: skip item i
            if wi <= c:
                take = prev[c - wi] + vi         # option 2: take item i
                if take > best:
                    best = take
            cur[c] = best

    # ---- backtrack to recover the chosen items --------------------------- #
    chosen, c = [], W
    for i in range(n, 0, -1):
        if dp[i][c] != dp[i - 1][c]:
            chosen.append(items[i - 1])
            c -= ws[i - 1]
    chosen.reverse()                              # keep dispatch order

    return KnapsackResult(
        selected=chosen,
        total_value=dp[n][W],
        total_weight=sum(weight(x) for x in chosen),
        table=dp if keep_table else [],
        cells=(n + 1) * (W + 1),
    )


# --------------------------------------------------------------------------- #
# 2) Space-optimised DP: 1-D value row + compact "take" bit rows
# --------------------------------------------------------------------------- #

def knapsack_dp_optimized(items: Sequence[T], capacity: int,
                          weight: Callable[[T], int] = _w,
                          value: Callable[[T], int] = _v) -> KnapsackResult:
    """Same optimum as knapsack_dp but stores only one row of integers plus a
    bytearray of decisions per item (1 byte per cell instead of a Python int).
    Iterating capacity from high to low lets one row be reused safely."""
    n, W = len(items), int(capacity)
    ws = [int(weight(it)) for it in items]
    vs = [int(value(it)) for it in items]
    best = [0] * (W + 1)
    keep = [bytearray(W + 1) for _ in range(n)]

    for i in range(n):
        wi, vi, ki = ws[i], vs[i], keep[i]
        for c in range(W, wi - 1, -1):           # reverse => each item used once
            cand = best[c - wi] + vi
            if cand > best[c]:
                best[c] = cand
                ki[c] = 1

    chosen, c = [], W
    for i in range(n - 1, -1, -1):
        if keep[i][c]:
            chosen.append(items[i])
            c -= ws[i]
    chosen.reverse()
    return KnapsackResult(chosen, best[W], sum(weight(x) for x in chosen),
                          cells=n * (W + 1))


# --------------------------------------------------------------------------- #
# 3) Greedy approximation (for comparison)
# --------------------------------------------------------------------------- #

def greedy_knapsack(items: Sequence[T], capacity: int,
                    weight: Callable[[T], int] = _w,
                    value: Callable[[T], int] = _v) -> KnapsackResult:
    """Take items by descending value/weight ratio. Then compare with the single
    most valuable item that fits and keep the better -> guaranteed >= OPT/2."""
    order = sorted(items, key=lambda x: value(x) / max(weight(x), 1e-9), reverse=True)
    chosen, load, total = [], 0, 0
    for it in order:
        if load + weight(it) <= capacity:
            chosen.append(it); load += weight(it); total += value(it)
    fitting = [it for it in items if weight(it) <= capacity]
    if fitting:
        best_single = max(fitting, key=value)
        if value(best_single) > total:
            chosen, load, total = [best_single], weight(best_single), value(best_single)
    return KnapsackResult(chosen, total, load)


# --------------------------------------------------------------------------- #
# 4) Brute force (verification only, n <= ~20)
# --------------------------------------------------------------------------- #

def brute_force_knapsack(items: Sequence[T], capacity: int,
                         weight: Callable[[T], int] = _w,
                         value: Callable[[T], int] = _v) -> KnapsackResult:
    best_v, best_set = 0, ()
    for r in range(len(items) + 1):
        for combo in combinations(items, r):
            wt = sum(weight(x) for x in combo)
            if wt <= capacity:
                v = sum(value(x) for x in combo)
                if v > best_v:
                    best_v, best_set = v, combo
    return KnapsackResult(list(best_set), best_v, sum(weight(x) for x in best_set))
