# Phase 1 — Courier Problem Design and Planning

## 1. Problem statement

A courier company starts each day with a **list of parcels** and a **road network** of delivery points.
It has a fleet of vans with a fixed weight capacity. The system must decide:

1. **In what order** parcels should be considered (priority / deadline): *prioritisation*.
2. **Which parcels** go into each van trip without overloading it: *box filling*.
3. **The shortest road path** between any two stops: *path finding*.
4. **The order** in which a van visits its stops and returns to the hub: *route planning*.

Goal: deliver as many parcels as possible **on time**, with **full vans** and **short routes**.

## 2. Data design

### 2.1 Parcel

| Attribute | Type | Example | Meaning |
|---|---|---|---|
| `parcel_id` | str | `PX-0011` | unique id |
| `destination` | int | `6` | node id of the customer |
| `weight` | int (kg) | `4` | integer, so it can index the DP table |
| `priority` | enum | `EXPRESS` / `PRIORITY` / `STANDARD` | service level |
| `deadline` | int (min) | `60` (= 09:00) | latest delivery, minutes after 08:00 |
| `fragile` | bool | `true` | packed on top |
| `value` *(derived)* | int | `68` | knapsack utility (see 2.4) |
| `sort_key` *(derived)* | tuple | `(60, -3, 4)` | `(deadline, -priority, weight)` |

### 2.2 Delivery point (graph node)

| Attribute | Type | Meaning |
|---|---|---|
| `node_id` | int | 0 = depot (“ParcelPilot HUB”), 1..n customers |
| `name` | str | e.g. “Maple Heights” |
| `x, y` | float | position on a 100 × 100 map (1 unit ≈ 100 m) |

### 2.3 Graph format

* **Undirected, weighted, sparse** road network, stored as an **adjacency list**
  `adj[u] = [(v, distance), …]`, which takes O(V + E) memory.
* Each node is linked to its 3 nearest neighbours. Road length = straight-line distance × a random
  “winding/traffic” factor between 1.0 and 1.5, so the shortest *road* path differs from the straight line.
* The generator joins components until the graph is **connected**, so every customer is reachable.
* Datasets are saved as JSON (`data/*.json`) with `locations`, `roads: [u, v, w]` and `parcels`.

### 2.4 Business rules

| Rule | Value |
|---|---|
| Shift | 08:00 – 20:00 (720 min) |
| Van speed | 5 units/min (≈ 30 km/h) |
| Service time per stop | 4 min |
| Reload at hub between trips | 15 min |
| Parcel value | `50 / 30 / 15` points for EXPRESS / PRIORITY / STANDARD + up to 20 urgency points |
| At-risk bonus | +100 points if the deadline falls within 150 min of the van's departure |

## 3. Algorithm selection

| Sub-problem | Chosen algorithm | Complexity | Why it is suitable | Alternatives considered |
|---|---|---|---|---|
| Prioritise parcels | **Merge sort** on `(deadline, −priority, weight)` | O(n log n) in every case, stable | Many parcels share a 30-minute deadline slot. Stability keeps booking order for ties, and there is no O(n²) worst case | Quick sort (unstable, O(n²) worst case), heap sort (unstable), insertion sort (O(n²)) |
| Fill one van | **0/1 knapsack DP** | O(n·W) | Parcels cannot be split and kg are integers, so the DP gives the **exact** best set | Greedy by value/weight is only a ½-approximation; brute force is O(2ⁿ) |
| Road distance | **Dijkstra** (binary heap) | O((V+E) log V) per source | Distances are non-negative, the graph is sparse, and only k ≪ V sources are needed | Floyd–Warshall O(V³) (used only in tests), BFS ignores weights |
| Visit order | **Nearest-neighbour TSP** + **2-opt** | O(k²) + O(k²)/pass | TSP is NP-hard. NN builds a route instantly and 2-opt removes crossing edges | Held–Karp O(k²·2ᵏ) is exact but only usable for k ≤ 12 (used to measure quality) |
| Fleet dispatch | **Min-heap** of van free times | O(log vans) per trip | Each trip goes to the van that is free first | Round-robin ignores trip lengths |

## 4. How the algorithms work together

```
               ┌──────────────────────────┐
  parcels ───▶ │ 1  MERGE SORT            │  dispatch queue (most urgent first)
               └────────────┬─────────────┘
                            ▼
        ┌──── for each trip (van = earliest free, min-heap) ────┐
        │   ┌──────────────────────────┐                          │
        │   │ 2  0/1 KNAPSACK DP       │ best parcel set ≤ W kg   │
        │   └────────────┬─────────────┘ (deadline-aware values)  │
        │                ▼                                          │
road ──▶│   ┌──────────────────────────┐                          │
graph   │   │ 3  DIJKSTRA × k (cached) │ stop-to-stop distances    │
        │   └────────────┬─────────────┘ + real road paths        │
        │                ▼                                          │
        │   ┌──────────────────────────┐                          │
        │   │ 4  NEAREST NEIGHBOUR     │ first route              │
        │   │ 5  2-OPT                 │ shorter route            │
        │   └────────────┬─────────────┘                          │
        │                ▼                                          │
        │   ┌──────────────────────────┐                          │
        │   │ 6  SIMULATE + PACK       │ ETAs, on-time check,     │
        │   └──────────────────────────┘ LIFO loading plan        │
        └────────── remove delivered parcels, repeat ─────────────┘
```

**Route-planning logic in words**

1. Sorting produces the *dispatch queue*. The DP processes parcels in this order, so ties are broken in
   favour of urgent parcels, and the optional DP window takes the first M parcels of this queue.
2. For each trip, the van that is free first (min-heap) departs. Parcel values are boosted when the
   parcel would be **at risk** of missing its deadline on a later trip, then the knapsack DP fills the van.
3. The distinct destinations of the chosen parcels, plus the hub, form the stop set. Dijkstra runs from
   each stop, giving a k × k distance matrix and the real road path for every leg.
4. Nearest neighbour builds a closed tour HUB → … → HUB. 2-opt reverses segments while that shortens it.
5. The trip is simulated: arrival time = previous time + leg / speed (+ 4 min service). Each parcel is
   marked on time or late.
6. The **packing plan** loads parcels in reverse visiting order (LIFO), so the first drop is nearest the
   door. Heavy parcels go at the bottom and fragile ones on top.
7. Delivered parcels are removed and the loop continues until the queue is empty.

## 5. Evidence that the design is correct

The design is verified by `tests/test_algorithms.py` (20 tests). Each algorithm is checked against an
independent reference: Timsort, brute-force knapsack, Floyd–Warshall and Held–Karp/brute-force TSP.
