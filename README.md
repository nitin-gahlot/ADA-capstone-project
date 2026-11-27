# 📦 ParcelPilot — Intelligent Courier Planning System

> **ADA Capstone Project** · Given a list of parcels and delivery points, ParcelPilot produces a
> **prioritised dispatch queue**, an **optimal packing plan** for every van trip and an
> **ordered delivery route** that follows real shortest road paths.

```
  parcels ─▶ MERGE SORT ─▶ 0/1 KNAPSACK DP ─▶ DIJKSTRA ─▶ NEAREST-NEIGHBOUR TSP ─▶ 2-OPT ─▶ plan
             prioritise     fill the van       road paths   visiting order         improve
```

![Mission Control dashboard](docs/screenshots/demo_small_dashboard.png)

## ✨ Highlights

| | |
|---|---|
| 🧮 **Five algorithm families** | Merge sort · 0/1 knapsack DP · Dijkstra · NN-TSP approximation · 2-opt local search, plus a min-heap fleet dispatcher |
| ✅ **Verified** | 20 unit tests compare each algorithm with an independent reference (brute force, Floyd–Warshall, Held–Karp) |
| ⏱️ **Measured** | 6 benchmark experiments on growing inputs (up to 16 000 parcels and 3 200 nodes), with charts and CSV |
| 🚀 **Optimised** | Dijkstra memoisation (5× fewer searches) and a DP candidate window (up to 5.8× faster planning) |
| ⏰ **Deadline-aware** | "At-risk" parcels get boosted knapsack values: **+16 points** on-time rate on the medium dataset |
| 🚚 **Realistic output** | Multi-van fleet, ETAs, on-time check, LIFO + fragile-aware loading order |
| 🖥️ **Beautiful output** | Colour terminal traces and an offline interactive HTML dashboard (light and dark themes) |
| 📦 **Zero required dependencies** | Pure Python 3.10+; matplotlib is optional, for PNG charts |

## 🚀 Quick start

```bash
python main.py demo                     # step-by-step trace of every phase (small dataset)
python main.py demo --sample medium     # 150 parcels, 40 customers, 4 vans
python main.py plan --input data/large.json --capacity 150 --vans 18
python main.py plan --parcels 300 --customers 80 --vans 6 --packer greedy   # try variants
python main.py benchmark                # Phase 4 experiments  (--quick for a fast run)
python main.py report                   # rebuild the dashboard with the latest benchmark
python -m unittest discover -s tests -t . -v
```

Open `outputs/demo_small_dashboard.html` in any browser. It works offline. Optional:
`pip install -r requirements.txt` for the PNG benchmark charts.

## 🗂️ Project structure

```
ADA capstone/
├── main.py                    CLI: demo | plan | benchmark | report | generate
├── parcelpilot/
│   ├── models.py              Parcel, Location, Dataset, TripPlan … (data design)
│   ├── datagen.py             seeded city + parcel generator, JSON load/save
│   ├── sorting.py             merge ★ / quick / heap / insertion sort + comparison counters
│   ├── knapsack.py            0/1 DP (2-D table ★ and 1-D optimised), greedy, brute force
│   ├── graph.py               adjacency-list graph, Dijkstra ★, path rebuild, Floyd–Warshall
│   ├── tsp.py                 nearest neighbour ★, 2-opt ★, Held–Karp exact
│   ├── planner.py             the pipeline: fleet heap, deadline-aware DP, caching, simulation
│   ├── benchmark.py           Phase 4 experiments E1–E6
│   ├── report.py              HTML Mission Control dashboard (inline SVG, no libraries)
│   └── console.py             coloured terminal tables and meters
├── tests/test_algorithms.py   20 correctness tests
├── data/                      small / medium / large datasets (JSON)
├── outputs/                   plans, dashboards, traces, benchmarks.json/csv, charts/
└── docs/
    ├── PHASE1_DESIGN.md       problem, data and graph design, algorithm choice, pipeline
    ├── FINAL_REPORT.md        Phases 2–5 results, runtime tables, optimisation, conclusions
    └── screenshots/           dashboard screenshots and benchmark charts
```

## 🧭 Phase map

| Phase | Deliverable | Where |
|---|---|---|
| 1 · Design | Problem, parcel attributes, graph format, algorithm choice, pipeline diagram | [`docs/PHASE1_DESIGN.md`](docs/PHASE1_DESIGN.md) |
| 2 · Prioritisation and box filling | Merge sort queue, DP table, selected parcels, packing plan | `sorting.py`, `knapsack.py`, demo trace |
| 3 · Route maker | Graph, Dijkstra paths, NN + 2-opt route, route length, itinerary | `graph.py`, `tsp.py`, demo trace, dashboard map |
| 4 · Performance | Tests, runtime tables and charts, step comparison, optimisations | `tests/`, `benchmark.py`, [`FINAL_REPORT.md §4`](docs/FINAL_REPORT.md) |
| 5 · Demonstration | Traces, screenshots, explanation, documentation | `outputs/`, `docs/screenshots/`, this README |

## 📊 Selected results

| | |
|---|---|
| Trip-1 route (small) | NN 389.25 → 2-opt **360.48** = Held–Karp optimum (ratio 1.000) |
| Small day plan | 30/30 parcels **on time**, 2 vans, 95.6 % average van fill |
| Large day plan | 600 parcels, 18 vans, **89.8 % on time**, 99.3 % van fill |
| Bottleneck found | Knapsack DP ≈ 80 % of runtime: O(trips · n · W) |
| Optimisation | x-large planning 4.24 s → **0.73 s** (5.8×) |

| Sorting | Route construction |
|---|---|
| ![](docs/screenshots/e1_sorting.png) | ![](docs/screenshots/e4_tsp.png) |
| **Knapsack** | **Optimisation effect** |
| ![](docs/screenshots/e2_knapsack.png) | ![](docs/screenshots/e6_optimisation.png) |

## 🧠 Complexity summary

| Step | Algorithm | Time | Space |
|---|---|---|---|
| Prioritise | Merge sort | O(n log n) | O(n) |
| Pack | 0/1 knapsack DP | O(n·W) | O(n·W), or O(W) + n·W bits |
| Paths | Dijkstra (binary heap) × k | O(k (V+E) log V) | O(V) |
| Route | Nearest neighbour + 2-opt | O(k²) + O(k²) per pass | O(k²) |
| Fleet | Min-heap dispatch | O(log vans) per trip | O(vans) |
