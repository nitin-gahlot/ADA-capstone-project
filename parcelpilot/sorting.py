"""
Phase 2a - Package prioritisation (Sorting).

Four classic comparison sorts are implemented from scratch so they can be
compared on the same parcel data. Each function:

    * takes `items` and a `key` function (like Python's sorted()),
    * returns a NEW sorted list (input is never mutated),
    * optionally records the number of key comparisons in `stats`.

Why Merge Sort is chosen for ParcelPilot
----------------------------------------
| Algorithm      | Best       | Average    | Worst      | Stable | Extra space |
|----------------|------------|------------|------------|--------|-------------|
| Insertion sort | O(n)       | O(n^2)     | O(n^2)     | yes    | O(1)        |
| Quick sort     | O(n log n) | O(n log n) | O(n^2)     | no     | O(log n)    |
| Heap sort      | O(n log n) | O(n log n) | O(n log n) | no     | O(1)        |
| Merge sort     | O(n log n) | O(n log n) | O(n log n) | YES    | O(n)        |

Parcels are sorted on a composite key (deadline, -priority, weight). Many
parcels share the same deadline slot, so STABILITY matters: parcels that tie
keep their arrival (booking) order, which is the fair "first booked, first
served" rule. Merge sort is the only O(n log n)-guaranteed stable option above,
which makes it the best fit. The O(n) extra memory is irrelevant at courier
scale (thousands of parcels).
"""

from __future__ import annotations

import random
from typing import Callable, Dict, List, Optional, TypeVar

T = TypeVar("T")
Key = Callable[[T], object]


def _identity(x):
    return x


# --------------------------------------------------------------------------- #
# Merge sort  (CHOSEN ALGORITHM)
# --------------------------------------------------------------------------- #

def merge_sort(items: List[T], key: Key = _identity,
               stats: Optional[Dict[str, int]] = None) -> List[T]:
    """Stable, top-down merge sort. O(n log n) time in every case."""
    counter = stats if stats is not None else {}
    counter.setdefault("comparisons", 0)
    keyed = [(key(x), x) for x in items]          # decorate once: key() is O(1) per item

    def _sort(arr):
        if len(arr) <= 1:
            return arr
        mid = len(arr) // 2
        left, right = _sort(arr[:mid]), _sort(arr[mid:])
        merged, i, j = [], 0, 0
        while i < len(left) and j < len(right):
            counter["comparisons"] += 1
            # '<=' keeps equal keys in original order -> stability
            if left[i][0] <= right[j][0]:
                merged.append(left[i]); i += 1
            else:
                merged.append(right[j]); j += 1
        merged.extend(left[i:]); merged.extend(right[j:])
        return merged

    return [x for _, x in _sort(keyed)]


# --------------------------------------------------------------------------- #
# Quick sort (randomised pivot, 3-way partition)
# --------------------------------------------------------------------------- #

def quick_sort(items: List[T], key: Key = _identity,
               stats: Optional[Dict[str, int]] = None,
               rng: Optional[random.Random] = None) -> List[T]:
    """Randomised 3-way quick sort. Expected O(n log n), NOT stable."""
    counter = stats if stats is not None else {}
    counter.setdefault("comparisons", 0)
    rng = rng or random.Random(42)
    arr = [(key(x), x) for x in items]

    def _sort(lo: int, hi: int):
        while lo < hi:
            pivot = arr[rng.randint(lo, hi)][0]
            lt, i, gt = lo, lo, hi           # Dijkstra's Dutch-national-flag partition
            while i <= gt:
                counter["comparisons"] += 1
                k = arr[i][0]
                if k < pivot:
                    arr[lt], arr[i] = arr[i], arr[lt]; lt += 1; i += 1
                elif k > pivot:
                    arr[gt], arr[i] = arr[i], arr[gt]; gt -= 1
                else:
                    i += 1
            # recurse into the smaller side, loop on the larger (bounded stack)
            if lt - lo < hi - gt:
                _sort(lo, lt - 1); lo = gt + 1
            else:
                _sort(gt + 1, hi); hi = lt - 1

    _sort(0, len(arr) - 1)
    return [x for _, x in arr]


# --------------------------------------------------------------------------- #
# Heap sort
# --------------------------------------------------------------------------- #

def heap_sort(items: List[T], key: Key = _identity,
              stats: Optional[Dict[str, int]] = None) -> List[T]:
    """In-place max-heap sort. O(n log n) worst case, NOT stable."""
    counter = stats if stats is not None else {}
    counter.setdefault("comparisons", 0)
    arr = [(key(x), x) for x in items]
    n = len(arr)

    def sift_down(start: int, end: int):
        root = start
        while 2 * root + 1 <= end:
            child = 2 * root + 1
            if child + 1 <= end:
                counter["comparisons"] += 1
                if arr[child][0] < arr[child + 1][0]:
                    child += 1
            counter["comparisons"] += 1
            if arr[root][0] < arr[child][0]:
                arr[root], arr[child] = arr[child], arr[root]
                root = child
            else:
                return

    for start in range(n // 2 - 1, -1, -1):      # heapify, O(n)
        sift_down(start, n - 1)
    for end in range(n - 1, 0, -1):              # extract max n-1 times
        arr[0], arr[end] = arr[end], arr[0]
        sift_down(0, end - 1)
    return [x for _, x in arr]


# --------------------------------------------------------------------------- #
# Insertion sort (baseline, quadratic)
# --------------------------------------------------------------------------- #

def insertion_sort(items: List[T], key: Key = _identity,
                   stats: Optional[Dict[str, int]] = None) -> List[T]:
    """Simple stable insertion sort. O(n^2) - used only as a baseline."""
    counter = stats if stats is not None else {}
    counter.setdefault("comparisons", 0)
    arr = [(key(x), x) for x in items]
    for i in range(1, len(arr)):
        cur = arr[i]
        j = i - 1
        while j >= 0:
            counter["comparisons"] += 1
            if arr[j][0] > cur[0]:
                arr[j + 1] = arr[j]; j -= 1
            else:
                break
        arr[j + 1] = cur
    return [x for _, x in arr]


#: Registry used by the benchmark & CLI.
SORTERS: Dict[str, Callable] = {
    "merge": merge_sort,
    "quick": quick_sort,
    "heap": heap_sort,
    "insertion": insertion_sort,
}


def prioritise_parcels(parcels, stats: Optional[Dict[str, int]] = None):
    """Return parcels in dispatch order using the chosen algorithm (merge sort)."""
    return merge_sort(parcels, key=lambda p: p.sort_key, stats=stats)
