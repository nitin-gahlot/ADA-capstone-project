"""
Phase 4 - Performance testing.

Five experiments, each on growing input sizes:

  E1 sorting   : merge vs quick vs heap vs insertion vs Python's Timsort
  E2 knapsack  : 2-D DP vs space-optimised DP vs greedy (time + quality)
  E3 dijkstra  : single-source Dijkstra on growing road graphs
  E4 tsp       : NN vs NN+2-opt vs Held-Karp (time + tour quality)
  E5 pipeline  : end-to-end planner, runtime per step, small -> x-large

Results go to outputs/benchmarks.json and outputs/benchmarks.csv. If
matplotlib is installed, PNG charts are also written to outputs/charts/.
Each measurement is the best of `repeat` runs (reduces OS noise).
"""

from __future__ import annotations

import csv
import json
import random
import time
from pathlib import Path
from statistics import mean

from . import console as ui
from .console import c
from .datagen import generate_city, generate_dataset, generate_parcels
from .graph import Graph
from .knapsack import knapsack_dp, knapsack_dp_optimized, greedy_knapsack
from .planner import CourierPlanner
from .sorting import SORTERS
from .tsp import held_karp, nearest_neighbour, tour_length, two_opt


def _best_time(fn, repeat=3):
    best, out = float("inf"), None
    for _ in range(repeat):
        t0 = time.perf_counter()
        out = fn()
        best = min(best, time.perf_counter() - t0)
    return best, out


# --------------------------------------------------------------------------- #
def bench_sorting(sizes):
    rows = []
    for n in sizes:
        locs, _ = generate_city(30, seed=1)
        parcels = generate_parcels(n, locs, seed=n)
        key = lambda p: p.sort_key
        row = {"n": n}
        ref = [p.parcel_id for p in sorted(parcels, key=key)]
        for name, fn in SORTERS.items():
            if name == "insertion" and n > 4000:
                row[name] = None; continue
            t, out = _best_time(lambda: fn(parcels, key=key), 1 if n > 2000 else 3)
            st = {}
            fn(parcels, key=key, stats=st)                      # separate run just to count
            row[name] = t
            row[name + "_cmp"] = st["comparisons"]
            if name in ("merge", "insertion"):            # stable sorts must equal Timsort exactly
                assert [p.parcel_id for p in out] == ref, f"{name} is wrong"
        row["timsort"], _ = _best_time(lambda: sorted(parcels, key=key))
        rows.append(row)
    names = ["merge", "quick", "heap", "insertion", "timsort"]
    ui.table(["n"] + [f"{k} (ms)" for k in names] + ["merge cmp", "quick cmp", "heap cmp"],
             [[r["n"]] + ["-" if r[k] is None else f"{r[k] * 1000:.2f}" for k in names]
              + [r["merge_cmp"], r["quick_cmp"], r["heap_cmp"]] for r in rows], ">" * 9)
    return rows


def bench_knapsack(sizes, capacity=200):
    rows = []
    for n in sizes:
        locs, _ = generate_city(30, seed=2)
        items = generate_parcels(n, locs, seed=n + 3)
        t2d, r2d = _best_time(lambda: knapsack_dp(items, capacity, keep_table=False))
        t1d, r1d = _best_time(lambda: knapsack_dp_optimized(items, capacity))
        tg, rg = _best_time(lambda: greedy_knapsack(items, capacity))
        assert r2d.total_value == r1d.total_value
        rows.append({"n": n, "W": capacity, "cells": (n + 1) * (capacity + 1),
                     "dp_2d": t2d, "dp_1d": t1d, "greedy": tg,
                     "opt_value": r2d.total_value, "greedy_value": rg.total_value,
                     "greedy_ratio": rg.total_value / r2d.total_value})
        print(c("│ ", "cyan") + f"n={n:>5}  cells={(n + 1) * (capacity + 1):>8}  "
              f"DP-2D {t2d * 1000:8.2f} ms   DP-1D {t1d * 1000:8.2f} ms   "
              f"greedy {tg * 1000:6.3f} ms   greedy/opt = {rg.total_value / r2d.total_value:.3f}")
    return rows


def bench_dijkstra(sizes):
    rows = []
    for v in sizes:
        locs, roads = generate_city(v, seed=v)
        g = Graph.from_edges([l.node_id for l in locs], roads)
        sources = random.Random(v).sample(range(len(locs)), 5)
        times = []
        for s in sources:
            t, _ = _best_time(lambda: g.dijkstra(s))
            times.append(t)
        rows.append({"V": g.num_nodes, "E": g.num_edges, "dijkstra": mean(times)})
        print(c("│ ", "cyan") + f"|V|={g.num_nodes:>5}  |E|={g.num_edges:>5}  "
              f"single-source Dijkstra {mean(times) * 1000:8.3f} ms")
    return rows


def bench_tsp(sizes, hk_limit=11):
    rows = []
    for k in sizes:
        ratios_nn, ratios_2o, t_nn, t_2o, t_hk, gains = [], [], [], [], [], []
        for trial in range(3):
            locs, roads = generate_city(max(k * 2, 20), seed=1000 + k * 7 + trial)
            g = Graph.from_edges([l.node_id for l in locs], roads)
            stops = random.Random(trial + k).sample(range(1, len(locs)), k)
            M, _ = g.distance_matrix([0] + stops)
            tn, nn = _best_time(lambda: nearest_neighbour(M, 0, stops), 1)
            t2, (imp, _) = _best_time(lambda: two_opt(nn, M), 1)
            ln, l2 = tour_length(nn, M), tour_length(imp, M)
            t_nn.append(tn); t_2o.append(t2); gains.append((ln - l2) / ln if ln else 0)
            if k <= hk_limit:
                th, (opt, _) = _best_time(lambda: held_karp(M, 0, stops), 1)
                t_hk.append(th); ratios_nn.append(ln / opt); ratios_2o.append(l2 / opt)
        row = {"k": k, "nn": mean(t_nn), "two_opt": mean(t_2o), "two_opt_gain": mean(gains),
               "held_karp": mean(t_hk) if t_hk else None,
               "nn_ratio": mean(ratios_nn) if ratios_nn else None,
               "two_opt_ratio": mean(ratios_2o) if ratios_2o else None}
        rows.append(row)
        extra = (f"  HK {row['held_karp'] * 1000:9.2f} ms  ratio NN={row['nn_ratio']:.3f} "
                 f"2opt={row['two_opt_ratio']:.3f}") if row["held_karp"] is not None else ""
        print(c("│ ", "cyan") + f"k={k:>4}  NN {row['nn'] * 1000:8.3f} ms  2-opt {row['two_opt'] * 1000:8.2f} ms"
              f"  2-opt gain {row['two_opt_gain']:6.2%}" + extra)
    return rows


def bench_pipeline(configs):
    rows = []
    for label, n_p, n_c, cap, vans in configs:
        ds = generate_dataset(n_p, n_c, seed=99)
        t0 = time.perf_counter()
        pl = CourierPlanner(ds, capacity=cap, vans=vans)
        plan = pl.plan()
        total = time.perf_counter() - t0
        row = {"label": label, "parcels": n_p, "customers": n_c, "capacity": cap, "vans": vans,
               "trips": len(plan.trips), "distance": plan.total_distance,
               "on_time": plan.on_time / max(plan.delivered, 1), "total": total}
        row.update(plan.timings)
        rows.append(row)
        print(c("│ ", "cyan") + f"{label:<8} {n_p:>5} parcels {n_c:>4} customers  -> {len(plan.trips):>3} trips  "
              f"{total * 1000:9.1f} ms total  "
              + "  ".join(f"{k.split('_')[0]}={v * 1000:.1f}" for k, v in plan.timings.items()))
    return rows


OPT_VARIANTS = [
    ("baseline (no cache, full DP)", {"cache_paths": False}),
    ("+ Dijkstra cache", {"cache_paths": True}),
    ("+ cache + DP window 60", {"cache_paths": True, "dp_window": 60}),
]


def bench_optimisations(configs):
    """E6 - measured effect of the two Phase 4 optimisations."""
    rows = []
    for label, n_p, n_c, cap, vans in configs:
        ds = generate_dataset(n_p, n_c, seed=99)
        for vname, kw in OPT_VARIANTS:
            t0 = time.perf_counter()
            pl = CourierPlanner(ds, capacity=cap, vans=vans, **kw)
            plan = pl.plan()
            total = time.perf_counter() - t0
            rows.append({"label": label, "parcels": n_p, "variant": vname, "total": total,
                         "knapsack_dp": plan.timings["knapsack_dp"], "dijkstra": plan.timings["dijkstra"],
                         "dijkstra_runs": pl.counters["dijkstra_runs"], "trips": len(plan.trips),
                         "distance": plan.total_distance,
                         "on_time": plan.on_time / max(plan.delivered, 1)})
            print(c("│ ", "cyan") + f"{label:<8} {vname:<30} {total * 1000:9.1f} ms  "
                  f"dijkstra runs {pl.counters['dijkstra_runs']:>5}  trips {len(plan.trips):>3}  "
                  f"dist {plan.total_distance:9.1f}  on-time {plan.on_time / max(plan.delivered, 1):6.1%}")
    return rows


# --------------------------------------------------------------------------- #
def run_all(out_dir: Path, quick: bool = False) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    if quick:
        s_sizes, k_sizes, d_sizes = [100, 500, 1000, 2000], [25, 50, 100, 200], [50, 100, 200, 400]
        t_sizes = [5, 7, 9, 15, 30, 60]
        p_cfg = [("small", 30, 15, 60, 2), ("medium", 150, 40, 120, 4), ("large", 400, 100, 150, 12)]
    else:
        s_sizes = [100, 500, 1000, 2000, 4000, 8000, 16000]
        k_sizes = [25, 50, 100, 200, 400, 800, 1600]
        d_sizes = [50, 100, 200, 400, 800, 1600, 3200]
        t_sizes = [5, 7, 9, 11, 20, 40, 80, 160]
        p_cfg = [("small", 30, 15, 60, 2), ("medium", 150, 40, 120, 4), ("large", 600, 120, 150, 18),
                 ("x-large", 1500, 300, 200, 32), ("xx-large", 3000, 500, 250, 50)]

    res = {}
    ui.section("E1  Sorting algorithms on parcel records", "PHASE 4"); res["sorting"] = bench_sorting(s_sizes)
    ui.section("E2  Knapsack: exact DP vs approximation (W = 200 kg)", "PHASE 4"); res["knapsack"] = bench_knapsack(k_sizes)
    ui.section("E3  Dijkstra on growing road networks", "PHASE 4"); res["dijkstra"] = bench_dijkstra(d_sizes)
    ui.section("E4  TSP: NN vs 2-opt vs Held-Karp exact", "PHASE 4"); res["tsp"] = bench_tsp(t_sizes)
    ui.section("E5  End-to-end pipeline", "PHASE 4"); res["pipeline"] = bench_pipeline(p_cfg)
    ui.section("E6  Optimisation effect (before vs after)", "PHASE 4")
    res["optimisation"] = bench_optimisations(p_cfg[1:4] if not quick else p_cfg[1:])

    (out_dir / "benchmarks.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    with open(out_dir / "benchmarks.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        for exp, rows in res.items():
            w.writerow([f"# {exp}"])
            keys = list(rows[0].keys())
            w.writerow(keys)
            for r in rows:
                w.writerow([r.get(k) for k in keys])
            w.writerow([])
    print()
    print(c("  ✔ ", "green") + str(out_dir / "benchmarks.json"))
    print(c("  ✔ ", "green") + str(out_dir / "benchmarks.csv"))
    _charts(res, out_dir / "charts")
    return res


def _charts(res: dict, folder: Path) -> None:
    """Optional matplotlib PNGs (the HTML dashboard does not need them)."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print(c("  i matplotlib not installed - skipping PNG charts (HTML dashboard still has them)", "grey"))
        return
    folder.mkdir(parents=True, exist_ok=True)
    pal = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.alpha": .25, "font.size": 10})

    def line(ax, xs, series, title, xl, yl):
        for i, (name, ys) in enumerate(series.items()):
            pts = [(x, y * 1000) for x, y in zip(xs, ys) if y is not None]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", lw=2, ms=5,
                    color=pal[i], label=name)
        ax.set_title(title, loc="left", fontweight="bold"); ax.set_xlabel(xl); ax.set_ylabel(yl)
        ax.legend(frameon=False)

    s = res["sorting"]; xs = [r["n"] for r in s]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    line(ax, xs, {k: [r[k] for r in s] for k in ["merge", "quick", "heap", "insertion", "timsort"]},
         "E1 · Sorting time vs number of parcels", "parcels (n)", "time (ms)")
    ax.set_yscale("log"); fig.tight_layout(); fig.savefig(folder / "e1_sorting.png", dpi=150); plt.close(fig)

    k = res["knapsack"]; xs = [r["n"] for r in k]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    line(ax, xs, {"DP 2-D table": [r["dp_2d"] for r in k], "DP 1-D optimised": [r["dp_1d"] for r in k],
                  "Greedy approx.": [r["greedy"] for r in k]},
         "E2 · Knapsack time vs parcels (W = 200)", "parcels (n)", "time (ms)")
    fig.tight_layout(); fig.savefig(folder / "e2_knapsack.png", dpi=150); plt.close(fig)

    d = res["dijkstra"]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    line(ax, [r["V"] for r in d], {"Dijkstra (binary heap)": [r["dijkstra"] for r in d]},
         "E3 · Single-source Dijkstra vs graph size", "nodes |V|", "time (ms)")
    fig.tight_layout(); fig.savefig(folder / "e3_dijkstra.png", dpi=150); plt.close(fig)

    t = res["tsp"]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    line(ax, [r["k"] for r in t], {"Nearest neighbour": [r["nn"] for r in t], "2-opt": [r["two_opt"] for r in t],
                                    "Held-Karp (exact)": [r["held_karp"] for r in t]},
         "E4 · Route construction time vs stops", "stops (k)", "time (ms)")
    ax.set_yscale("log"); fig.tight_layout(); fig.savefig(folder / "e4_tsp.png", dpi=150); plt.close(fig)

    p = res["pipeline"]
    steps = ["sorting", "graph_build", "knapsack_dp", "dijkstra", "tsp_nearest_neighbour", "two_opt", "simulation"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    left = [0] * len(p)
    for i, st in enumerate(steps):
        vals = [r[st] * 1000 for r in p]
        ax.barh([r["label"] for r in p], vals, left=left, color=(pal + ["#6250d6"])[i % 7],
                label=st, edgecolor="white", linewidth=1.5)
        left = [a + b for a, b in zip(left, vals)]
    ax.set_title("E5 · Pipeline runtime by step", loc="left", fontweight="bold")
    ax.set_xlabel("time (ms)"); ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout(); fig.savefig(folder / "e5_pipeline.png", dpi=150); plt.close(fig)

    o = res["optimisation"]
    labels = list(dict.fromkeys(r["label"] for r in o))
    variants = list(dict.fromkeys(r["variant"] for r in o))
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    bw = 0.8 / len(variants)
    for i, v in enumerate(variants):
        vals = [next(r["total"] * 1000 for r in o if r["label"] == l and r["variant"] == v) for l in labels]
        ax.bar([j + i * bw for j in range(len(labels))], vals, width=bw - 0.02, color=pal[i], label=v)
    ax.set_xticks([j + bw * (len(variants) - 1) / 2 for j in range(len(labels))], labels)
    ax.set_yscale("log"); ax.set_ylabel("total planning time (ms, log)")
    ax.set_title("E6 · Effect of the optimisations", loc="left", fontweight="bold")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(folder / "e6_optimisation.png", dpi=150); plt.close(fig)
    print(c("  ✔ ", "green") + f"PNG charts in {folder}")
