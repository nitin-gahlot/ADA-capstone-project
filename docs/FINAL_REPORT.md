# ParcelPilot — Final Report

**ADA Capstone · Intelligent Courier Planning System**
Sorting · Dynamic Programming · Graph Algorithms · Approximation

> All numbers in this report come from real runs on Python 3.12 / Windows 11. The full traces are in
> `outputs/*_trace.txt` and the raw benchmark data is in `outputs/benchmarks.json` / `.csv`.
> Timings change slightly from run to run.

---

## 1. What the system does

Input: a road network of delivery points, a list of parcels (weight, service level, deadline) and a van
fleet. Output, for every trip: **which parcels** to load (packing plan with loading order),
**which van** runs it, **the visiting order**, **the real road path** for every leg, an **ETA per stop**
and an **on-time / late** verdict per parcel. Results are printed as a colour terminal trace and as an
interactive HTML dashboard.

The design (data model, graph format, algorithm choice and pipeline) is in
[`PHASE1_DESIGN.md`](PHASE1_DESIGN.md).

---

## 2. Phase 2 — Package prioritisation and box filling

### 2.1 Sorting

Parcels are sorted by `(deadline, −priority, weight)` with **merge sort**. Merge sort is guaranteed
O(n log n) and **stable**, so parcels with the same deadline slot and level keep their booking order.

Evidence (`python main.py demo`, small dataset, 30 parcels):

```
Algorithm        Comparisons      Time  Stable on this data
merge  ◀ chosen          110  0.079 ms  yes
quick                    174  0.097 ms  yes
heap                     202  0.077 ms  yes
insertion                197  0.043 ms  yes

 #  Parcel   Service   Deadline  Kg  Value  Destination
 1  PX-0011  EXPRESS      09:00   4     68  Maple Heights
 2  PX-0006  EXPRESS      09:30  16     68  Teak Towers
 3  PX-0009  EXPRESS      09:30  19     68  Teak Towers
 4  PX-0026  EXPRESS      10:30  24     66  Maple Heights
 5  PX-0007  PRIORITY     11:30  17     44  Silver Plaza
 ...
```

Merge sort uses the fewest comparisons. Quick and heap sort happen to keep order on this small input,
but `test_quick_and_heap_are_not_guaranteed_stable` shows they reorder ties on a larger one. Only merge
sort is both guaranteed O(n log n) and stable.

### 2.2 Box filling — 0/1 knapsack DP

`dp[i][c] = max(dp[i−1][c], dp[i−1][c−wᵢ] + vᵢ)`, with the answer at `dp[n][W]` and the chosen set
recovered by backtracking. DP table for trip 1 (W = 60 kg); `v` includes the +100 at-risk bonus:

```
 i   parcel   w    v  c=0  c=6  c=12  c=18  c=24  c=30  c=36  c=42  c=48  c=54  c=60
 0        -             0    0     0     0     0     0     0     0     0     0     0
 1  PX-0011   4  168    0  168   168   168   168   168   168   168   168   168   168
 2  PX-0006  16  168    0  168   168   168   336   336   336   336   336   336   336
 3  PX-0009  19  168    0  168   168   168   336   336   336   504   504   504   504
 ...
 answer dp[30][60] = 636
```

**Selected parcels (trip 1):** PX-0011, PX-0006, PX-0009, PX-0001, PX-0010, PX-0020, PX-0003, which is
60 / 60 kg (**100 % utilisation**, 636 points).

**Packing plan (LIFO):** loaded first → last: PX-0009, PX-0006 (Teak Towers, last stop), PX-0010,
PX-0003, PX-0001, PX-0020, PX-0011 (fragile, first stop, nearest the door).

---

## 3. Phase 3 — Route maker and graph processing

### 3.1 Graph

Small dataset: |V| = 16, |E| = 30, stored as an adjacency list and connected. Dijkstra from the hub
(road distance vs straight line):

```
Stop            Road dist  Straight  Hops  Shortest path (node ids)
Maple Heights       62.66     52.61     2  0 → 1 → 6
Orchid Market       99.22     46.82     2  0 → 1 → 5
Maple Park          70.40     54.56     3  0 → 4 → 8 → 15
Marigold Plaza      26.78     21.08     1  0 → 4
```

### 3.2 Route: nearest neighbour, then 2-opt, checked against the exact optimum

```
Nearest neighbour   0 → 4 → 8 → 15 → 5 → 6 → 7 → 0   len = 389.25
After 2-opt         0 → 6 → 5 → 15 → 8 → 4 → 7 → 0   len = 360.48
Held-Karp optimum   0 → 7 → 4 → 8 → 15 → 5 → 6 → 0   len = 360.48
Approximation ratio NN = 1.080,  NN+2-opt = 1.000
```

2-opt found the optimal tour: the same cycle as Held–Karp, driven in the opposite direction.

### 3.3 Itinerary and route length

```
#  Stop               Leg  Cumulative    ETA  Parcel (deadline)  Status
1  Maple Heights    62.66       62.66  08:13  PX-0011 (09:00)    ✔ on time
...
6  Teak Towers      84.90      273.59  09:15  PX-0006 (09:30)    ✔ on time
7  ParcelPilot HUB  86.89      360.48  09:36  -                  return to hub
```

### 3.4 Whole-day results

| Dataset | Parcels | Customers | Vans × kg | Trips | On time | Route | Avg. utilisation | 2-opt saving |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| small | 30 | 15 | 2 × 60 | 8 | **100 %** | 224.8 km | 95.6 % | 4.3 % |
| medium | 150 | 40 | 4 × 120 | 17 | **87.3 %** | 773.7 km | 97.3 % | 2.7 % |
| large | 600 | 120 | 18 × 150 | 52 | **89.8 %** | 2 769.9 km | 99.3 % | 6.6 % |

---

## 4. Phase 4 — Performance testing and optimisation

### 4.1 Correctness (20 unit tests, all passing)

`python -m unittest discover -s tests -t . -v`

| Algorithm | Checked against | Result |
|---|---|---|
| 4 sorting algorithms | `sorted()` on random, sorted, reversed and duplicate data | ✔ |
| Merge sort stability | Timsort (stable) on 300 parcels | ✔ identical |
| Knapsack DP (2-D and 1-D) | brute force on 150 random instances | ✔ same optimum |
| Greedy knapsack | ½-approximation bound on 200 instances, plus a counter-example | ✔ |
| Dijkstra | Floyd–Warshall on 12 random cities; path length = reported distance | ✔ |
| Held–Karp | brute-force permutations | ✔ |
| 2-opt | never worse than NN, never better than optimum | ✔ |
| Planner | capacity, no duplicates, closed tours, monotone ETAs, determinism | ✔ |

### 4.2 Runtime experiments (`python main.py benchmark`)

**E1 — Sorting** (ms)

| n | merge | quick | heap | insertion | Python Timsort |
|---:|---:|---:|---:|---:|---:|
| 100 | 0.21 | 0.23 | 0.27 | 0.42 | 0.03 |
| 1 000 | 3.06 | 3.45 | 4.41 | 46.24 | 0.44 |
| 4 000 | 14.55 | 11.23 | 20.79 | 646.50 | 1.76 |
| 16 000 | 179.5 | 146.5 | 347.1 | — | 22.6 |

Insertion sort grows as n², about 44× slower than merge sort at n = 4 000. The three O(n log n) sorts
stay within about 2× of each other. Timsort is fastest because it is written in C, not because it is a
better algorithm.

**E2 — Knapsack** (W = 200 kg)

| n | DP cells | DP 2-D | DP 1-D | Greedy | Greedy ÷ optimum |
|---:|---:|---:|---:|---:|---:|
| 100 | 20 301 | 2.01 ms | 1.45 ms | 0.13 ms | 0.999 |
| 400 | 80 601 | 7.15 ms | 5.18 ms | 0.47 ms | 1.000 |
| 1 600 | 321 801 | 32.6 ms | 18.1 ms | 1.70 ms | 1.000 |

Both DP versions grow linearly in n·W, as expected. The 1-D version is about 1.8× faster and stores
1 byte instead of a Python int per cell. Greedy is close to optimal on this data, but it is not
guaranteed: the textbook counter-example in the tests gives 160 against 220.

**E3 — Dijkstra:** 0.05 ms at |V| = 51 rising to 10.7 ms at |V| = 3 201 (E ≈ 1.9 V). This is close to
the expected O((V + E) log V) growth.

**E4 — TSP**

| k stops | NN | 2-opt | Held–Karp | NN ÷ opt | 2-opt ÷ opt | 2-opt gain over NN |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 0.03 ms | 0.02 ms | 0.21 ms | 1.042 | 1.000 | 3.7 % |
| 9 | 0.04 ms | 0.04 ms | 7.75 ms | 1.038 | 1.013 | 2.4 % |
| 11 | 0.05 ms | 0.08 ms | 50.6 ms | 1.040 | 1.000 | 3.8 % |
| 40 | 0.41 ms | 1.29 ms | — | — | — | 17.3 % |
| 160 | 8.9 ms | 39.6 ms | — | — | — | 18.3 % |

Held–Karp time grows about 7× per two extra stops (2ᵏ), so it is unusable beyond about 13 stops.
NN + 2-opt stays within 1.3 % of the optimum and takes under a millisecond.

**E5 — End-to-end pipeline (ms per step)**

| Dataset | Parcels | Trips | sort | knapsack | dijkstra | NN | 2-opt | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| small | 30 | 7 | 0.1 | 1.3 | 1.1 | 0.2 | 0.2 | 3.5 |
| medium | 150 | 16 | 0.7 | 28.0 | 8.2 | 0.7 | 1.1 | 41.7 |
| large | 600 | 53 | 3.9 | 438.3 | 77.6 | 5.7 | 6.1 | 555.4 |
| x-large | 1 500 | 97 | 12.4 | 2 696 | 493.5 | 18.5 | 30.3 | 3 377 |
| xx-large | 3 000 | 158 | 32.5 | 8 874 | 1 292 | 39.8 | 90.3 | 10 653 |

**Main finding:** the **knapsack DP takes about 80 % of planning time**. It runs once per trip over all
remaining parcels, so the total cost is O(trips × n × W), which is roughly quadratic in the number of
parcels.

### 4.3 Optimisations implemented and measured (E6)

| Dataset | Variant | Time | Speed-up | Dijkstra runs | On time |
|---|---|---:|---:|---:|---:|
| large | baseline (no cache, full DP) | 696.5 ms | 1.00× | 619 | 87.3 % |
| large | + Dijkstra cache | 570.0 ms | 1.22× | 121 | 87.3 % |
| large | + cache + DP window 60 | 181.4 ms | **3.84×** | 121 | 92.3 % |
| x-large | baseline | 4 244 ms | 1.00× | 1 554 | 62.5 % |
| x-large | + cache + DP window 60 | 733 ms | **5.79×** | 301 | 68.3 % |

1. **Memoised Dijkstra** (on by default). Each source is searched once per day, which cuts runs 5×
   with identical results.
2. **DP candidate window** (optional `dp_window`). The DP considers only the 60 most urgent parcels of
   the sorted queue, so the per-trip cost drops from O(n·W) to O(60·W). This is a heuristic: on the
   medium set on-time fell from 82.0 % to 77.3 %. Use it for large instances only.

### 4.4 Design check (what each idea contributes)

| Variant (medium dataset, 4 vans) | Trips | Distance | On time |
|---|---:|---:|---:|
| **ParcelPilot** (DP + deadline-aware + 2-opt) | 17 | 7 737 | **87.3 %** |
| without deadline-aware values | 17 | 7 758 | 71.3 % |
| without 2-opt | 17 | 8 060 | 88.7 % |
| greedy packing instead of DP | 17 | 7 824 | 85.3 % |

Deadline-aware values add **16 points** of on-time rate. 2-opt shortens routes by **4 %**. Removing
2-opt gave 1.4 points *higher* on-time here: a shorter total route is not always better for deadlines,
which motivates a deadline-aware route objective (see 4.5).

### 4.5 Future improvements

* **Faster DP:** bound the DP with the window size, or use a branch-and-bound knapsack; reuse DP rows
  between trips, since only removed parcels change.
* **Better routes:** Or-opt / 3-opt moves, or a time-window-aware insertion heuristic so that route
  order also respects deadlines, not only distance.
* **Graph:** A* with a straight-line heuristic, or contraction hierarchies, for city-scale maps.
* **Fleet:** split parcels across vans jointly (vehicle routing) instead of trip by trip, and plan
  vans in parallel with multiprocessing.
* **Real data:** OpenStreetMap roads and real traffic-time edge weights.

---

## 5. Phase 5 — Demonstration

| Command | Shows |
|---|---|
| `python main.py demo` | full annotated trace: every phase on the small dataset |
| `python main.py demo --sample medium` | same trace on 150 parcels |
| `python main.py plan --input data/large.json --capacity 150 --vans 18` | large run |
| `python main.py benchmark` | Phase 4 experiments, CSV/JSON and PNG charts |
| `python -m unittest discover -s tests -t . -v` | correctness tests |

Screenshots are in [`docs/screenshots/`](screenshots/): the interactive dashboards
(`demo_small_dashboard.png`, `demo_medium_dashboard.png`) and the benchmark charts
(`e1_sorting.png` … `e6_optimisation.png`).

### Explaining the result

On the small dataset the 459 kg of parcels need at least 8 van-loads of 60 kg. The DP fills every van to
88–100 %. The deadline-aware values put the 09:00–10:30 EXPRESS parcels on the first trip of each van,
and two vans working in parallel finish by 13:43 with **all 30 parcels on time**. Each route is the
nearest-neighbour tour improved by 2-opt. On trip 1 this equals the proven optimum from Held–Karp.

### Originality

The following features go beyond the brief:

* deadline-aware ("at-risk") knapsack values
* fleet dispatch with a min-heap
* LIFO + fragile-aware loading plan
* Dijkstra memoisation across trips
* a DP candidate window
* an approximation-ratio study against the exact Held–Karp optimum
* a dependency-free interactive dashboard with light and dark themes
