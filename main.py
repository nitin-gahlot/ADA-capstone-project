#!/usr/bin/env python3
"""
ParcelPilot command-line interface.

    python main.py demo                    # full, step-by-step trace (Phase 2 + 3 evidence)
    python main.py plan --parcels 200 --customers 60 --capacity 150
    python main.py plan --input data/medium.json
    python main.py benchmark               # Phase 4: runtime tests on growing inputs
    python main.py report                  # build the HTML mission-control dashboard
    python main.py generate                # (re)create the sample datasets in data/
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

from parcelpilot import console as ui
from parcelpilot.console import c
from parcelpilot.datagen import generate_dataset, load_dataset, save_dataset
from parcelpilot.knapsack import greedy_knapsack, knapsack_dp
from parcelpilot.models import minutes_to_clock, PlanResult, Dataset
from parcelpilot.planner import CourierPlanner
from parcelpilot.sorting import SORTERS
from parcelpilot.tsp import held_karp, tour_length

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"

SAMPLES = {            # name: (parcels, customers, seed, capacity kg, vans)
    "small": (30, 15, 2026, 60, 2),
    "medium": (150, 40, 2026, 120, 4),
    "large": (600, 120, 2026, 150, 18),
}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def get_dataset(args) -> Dataset:
    if getattr(args, "input", None):
        return load_dataset(args.input)
    return generate_dataset(args.parcels, args.customers, seed=args.seed)


def plan_to_json(plan: PlanResult, ds: Dataset) -> dict:
    """Serialisable plan (used by the HTML report and saved under outputs/)."""
    return {
        "dataset": ds.name,
        "capacity": plan.capacity,
        "vans": max((t.van for t in plan.trips), default=1),
        "locations": [vars(l) for l in ds.locations],
        "roads": [list(r) for r in ds.roads],
        "timings": plan.timings,
        "undelivered": [p.parcel_id for p in plan.undelivered],
        "sorted_queue": [p.parcel_id for p in plan.sorted_parcels],
        "trips": [{
            "trip": t.trip_no,
            "van": t.van,
            "start": round(t.start_time, 1),
            "end": round(t.end_time, 1),
            "nn_length": round(t.nn_length, 2),
            "route_length": round(t.route_length, 2),
            "dp_value": t.dp_value,
            "dp_weight": t.dp_weight,
            "stop_order": t.stop_order,
            "dp_table_preview": t.dp_table_preview,
            "load_order": [dict(p.to_dict(), value=p.value) for p in t.load_order],
            "stops": [{
                "node": s.node_id, "name": s.name, "arrival": round(s.arrival, 1),
                "leg": round(s.leg_distance, 2), "path": s.road_path,
                "parcels": [dict(p.to_dict(), value=p.value, late=s.arrival > p.deadline)
                            for p in s.parcels],
            } for s in t.stops],
        } for t in plan.trips],
    }


def print_day_summary(plan: PlanResult, step: str = "SUMMARY") -> None:
    ui.section("Day plan - all trips (route sequence + route length)", step)
    rows = []
    for t in plan.trips:
        util = t.dp_weight / plan.capacity
        on = f"{t.on_time}/{len(t.selected)}"
        rows.append([f"#{t.trip_no}", f"V{t.van}", len(t.selected), f"{t.dp_weight} kg",
                     ui.meter(util, 1, 12) + f" {util:5.1%}", len(t.stops) - 1,
                     f"{t.nn_length:7.1f}", f"{t.route_length:7.1f}",
                     f"{minutes_to_clock(t.start_time)}-{minutes_to_clock(t.end_time)}",
                     c(on, "green" if t.late == 0 else "yellow")])
    ui.table(["Trip", "Van", "Parcels", "Load", "Van utilisation", "Stops", "NN len", "2-opt len",
              "Window", "On time"], rows, "<<>><>>><<")
    total = len(plan.sorted_parcels)
    print(c("│", "cyan"))
    ui.info("Parcels delivered", f"{plan.delivered}/{total}")
    ui.info("Delivered on time", f"{plan.on_time}/{plan.delivered} "
            f"({plan.on_time / max(plan.delivered, 1):.1%})")
    ui.info("Total route length", f"{plan.total_distance:.1f} units  (~{plan.total_distance / 10:.1f} km)")
    nn_total = sum(t.nn_length for t in plan.trips)
    if nn_total:
        ui.info("2-opt saving vs NN", f"{(nn_total - plan.total_distance) / nn_total:.2%}")
    if plan.undelivered:
        ui.info("Not planned", ", ".join(p.parcel_id for p in plan.undelivered[:10]))


def print_timings(planner: CourierPlanner, plan: PlanResult, step: str = "PERF") -> None:
    ui.section("Runtime of major steps", step)
    total = sum(plan.timings.values()) or 1e-12
    mx = max(plan.timings.values()) or 1e-12
    rows = [[k, f"{v * 1000:9.3f} ms", ui.meter(v, mx, 30, "magenta"), f"{v / total:6.1%}"]
            for k, v in plan.timings.items()]
    ui.table(["Step", "Time", "", "Share"], rows, "<><>")
    ui.note(f"comparisons(sort)={planner.counters['sort_comparisons']}, "
            f"dp_cells={planner.counters['dp_cells']}, dijkstra_runs={planner.counters['dijkstra_runs']}, "
            f"heap_pops={planner.counters['heap_pops']}, 2opt_moves={planner.counters['two_opt_moves']}")


# --------------------------------------------------------------------------- #
# demo: the full annotated trace
# --------------------------------------------------------------------------- #

def cmd_demo(args) -> None:
    ui.banner()
    name = args.sample
    np_, nc, seed, cap, vans = SAMPLES[name]
    path = DATA / f"{name}.json"
    ds = load_dataset(path) if path.exists() else generate_dataset(np_, nc, seed=seed, name=name)
    cap = args.capacity or cap
    vans = args.vans or vans

    # run the real planner once; every phase below explains one part of its work
    planner = CourierPlanner(ds, capacity=cap, vans=vans)
    plan = planner.plan()
    t1 = plan.trips[0]

    # ======================= PHASE 1 =========================================
    ui.phase(1, "Courier Problem Design and Planning")
    ui.section("Problem instance", "1.1")
    ui.info("Dataset", ds.name)
    ui.info("Delivery points", f"{len(ds.locations) - 1} customers + 1 hub")
    ui.info("Road graph", f"{len(ds.roads)} undirected weighted roads (adjacency list)")
    ui.info("Parcels", len(ds.parcels))
    ui.info("Fleet", f"{vans} van(s) x {cap} kg capacity")
    ui.info("Total parcel weight", f"{sum(p.weight for p in ds.parcels)} kg  "
            f"-> at least {math.ceil(sum(p.weight for p in ds.parcels) / cap)} trips needed")
    ui.section("Algorithm plan", "1.2")
    ui.table(["Step", "Algorithm", "Complexity"], [
        ["1  Prioritise parcels", "Merge sort (stable)", "O(n log n)"],
        ["2  Fill each van", "0/1 Knapsack - Dynamic Programming", "O(n * W)"],
        ["3  Road distances", "Dijkstra (binary heap)", "O((V+E) log V)"],
        ["4  Visiting order", "Nearest-Neighbour TSP + 2-opt", "O(k^2)"],
    ], "<<<")

    # ======================= PHASE 2 =========================================
    ui.phase(2, "Package Prioritisation and Box Filling")
    ui.section("Sorting - Merge Sort on (deadline, -priority, weight)", "2.1")
    rows = []
    for name_, fn in SORTERS.items():
        st = {}
        t0 = time.perf_counter()
        out = fn(ds.parcels, key=lambda p: p.sort_key, stats=st)
        dt = time.perf_counter() - t0
        stable = _is_stable(ds.parcels, out)
        rows.append([name_ + (c("  ◀ chosen", "green") if name_ == "merge" else ""),
                     st["comparisons"], f"{dt * 1000:.3f} ms",
                     c("yes", "green") if stable else c("no", "red")])
    ui.table(["Algorithm", "Comparisons", "Time", "Stable on this data"], rows, "<>><")
    print(c("│", "cyan"))
    queue = SORTERS["merge"](ds.parcels, key=lambda p: p.sort_key)
    ui.table(["#", "Parcel", "Service", "Deadline", "Kg", "Value", "Destination"],
             [[i + 1, p.parcel_id, ui.prio(p.priority), minutes_to_clock(p.deadline), p.weight,
               p.value, ds.location(p.destination).name] for i, p in enumerate(queue[:12])],
             "><<>>><")
    ui.note(f"... {len(queue) - 12} more parcels in the dispatch queue")

    ui.section(f"Box filling - 0/1 Knapsack DP for trip #1 (W = {cap} kg)", "2.2")
    ui.note("dp[i][c] = best value using the first i parcels with capacity c")
    ui.note("v = priority points + urgency bonus (+100 'at-risk' if due within 150 min of departure)")
    step = max(1, cap // 10)
    cols = list(range(0, cap + 1, step))
    if cols[-1] != cap:
        cols.append(cap)
    hdr = ["i", "parcel", "w", "v"] + [f"c={x}" for x in cols]
    prows = []
    for i, row in enumerate(t1.dp_table_preview[:11]):
        p = queue[i - 1] if i else None
        prows.append([i, p.parcel_id if p else "-", p.weight if p else "",
                      planner.effective_value(p, 0) if p else ""] +
                     [row[x] for x in cols])
    ui.table(hdr, prows, ">" * len(hdr))
    ui.note(f"(first 10 of {len(queue)} rows shown; answer dp[{len(queue)}][{cap}] = {t1.dp_value})")
    print(c("│", "cyan"))
    greedy = greedy_knapsack(queue, cap, value=lambda p: planner.effective_value(p, 0))
    ui.info("DP optimum value", c(f"{t1.dp_value} pts", "green", "bold") + f"  using {t1.dp_weight}/{cap} kg")
    ui.info("Greedy ratio approx.", f"{greedy.total_value} pts  using {greedy.total_weight}/{cap} kg  "
            f"({greedy.total_value / t1.dp_value:.1%} of optimum)")
    ui.info("Van utilisation", ui.meter(t1.dp_weight, cap, 30) + f" {t1.dp_weight / cap:.1%}")
    ui.table(["Selected parcel", "Service", "Kg", "Value", "Deadline", "Destination"],
             [[p.parcel_id, ui.prio(p.priority), p.weight, planner.effective_value(p, 0),
               minutes_to_clock(p.deadline), ds.location(p.destination).name] for p in t1.selected],
             "<<>>><")

    ui.section("Packing plan - LIFO loading order for trip #1", "2.3")
    ui.note("Loaded first = delivered last (deepest in the van). Heavy at the bottom, fragile on top.")
    ui.note("(the delivery order used here comes from the route built in Phase 3)")
    rows = [[i, p.parcel_id, p.weight, "yes" if p.fragile else "", ds.location(p.destination).name]
            for i, p in enumerate(t1.load_order, 1)]
    ui.table(["Load #", "Parcel", "Kg", "Fragile", "Destination"], rows, "><>^<")

    # ======================= PHASE 3 =========================================
    ui.phase(3, "Route Maker and Graph Processing")
    ui.section("Dijkstra shortest paths from the HUB", "3.1")
    g = planner.graph
    ui.info("Graph", f"|V| = {g.num_nodes}, |E| = {g.num_edges}, connected = {g.is_connected()}")
    hub = ds.location(ds.depot_id)
    rows = []
    for node in t1.stop_order[1:-1]:
        d, path = g.shortest_path(ds.depot_id, node)
        loc = ds.location(node)
        straight = math.hypot(loc.x - hub.x, loc.y - hub.y)
        rows.append([loc.name, f"{d:6.2f}", f"{straight:6.2f}", len(path) - 1,
                     " → ".join(str(x) for x in path)])
    ui.table(["Stop", "Road dist", "Straight", "Hops", "Shortest path (node ids)"], rows, "<>>><")

    ui.section("Nearest-Neighbour TSP + 2-opt route", "3.2")
    nodes = list(dict.fromkeys(t1.stop_order))
    matrix, _ = g.distance_matrix(nodes)
    from parcelpilot.tsp import nearest_neighbour
    nn = nearest_neighbour(matrix, ds.depot_id, nodes[1:])
    ui.info("Nearest neighbour", " → ".join(map(str, nn)) + f"   len = {tour_length(nn, matrix):.2f}")
    ui.info("After 2-opt", " → ".join(map(str, t1.stop_order)) + f"   len = {t1.route_length:.2f}")
    if len(nodes) - 1 <= 12:
        opt, opt_tour = held_karp(matrix, ds.depot_id, nodes[1:])
        ui.info("Held-Karp optimum", " → ".join(map(str, opt_tour)) + f"   len = {opt:.2f}")
        ui.info("Approximation ratio", f"NN = {tour_length(nn, matrix) / opt:.3f},  "
                f"NN+2-opt = {t1.route_length / opt:.3f}  (1.000 = optimal)")

    ui.section(f"Trip #1 itinerary (departs {minutes_to_clock(t1.start_time)})", "3.3")
    rows = []
    cum = 0.0
    for i, s in enumerate(t1.stops, 1):
        cum += s.leg_distance
        if not s.parcels:
            rows.append([i, c(s.name, "cyan"), f"{s.leg_distance:6.2f}", f"{cum:7.2f}",
                         minutes_to_clock(s.arrival), "-", "return to hub"])
            continue
        for j, p in enumerate(s.parcels):
            ok = s.arrival <= p.deadline
            rows.append([i if j == 0 else "", s.name if j == 0 else "",
                         f"{s.leg_distance:6.2f}" if j == 0 else "", f"{cum:7.2f}" if j == 0 else "",
                         minutes_to_clock(s.arrival) if j == 0 else "",
                         f"{p.parcel_id} ({minutes_to_clock(p.deadline)})",
                         c("✔ on time", "green") if ok else c("✘ late", "red")])
    ui.table(["#", "Stop", "Leg", "Cumulative", "ETA", "Parcel (deadline)", "Status"], rows, "><>>><<")

    print_day_summary(plan, "3.4")

    # ======================= PHASE 4 =========================================
    ui.phase(4, "Performance Testing and Optimization")
    print_timings(planner, plan, "4.1")
    ui.section("Design check - effect of each optimisation on this dataset", "4.2")
    rows = []
    for label, kw in [("ParcelPilot (DP + deadline-aware + 2-opt)", {}),
                      ("without deadline-aware values", {"deadline_aware": False}),
                      ("without 2-opt (NN only)", {"improve": False}),
                      ("greedy packing instead of DP", {"packer": "greedy"})]:
        alt = CourierPlanner(ds, capacity=cap, vans=vans, **kw).plan()
        rows.append([label, len(alt.trips), f"{alt.total_distance:8.1f}",
                     f"{alt.on_time}/{alt.delivered}", f"{alt.on_time / max(alt.delivered, 1):6.1%}"])
    ui.table(["Variant", "Trips", "Distance", "On time", "On-time %"], rows, "<>>>>")
    ui.note("Full scaling tests (small -> xx-large): python main.py benchmark")

    # ======================= PHASE 5 =========================================
    ui.phase(5, "Final Report and Demonstration")
    ui.section("Result explanation", "5.1")
    ontime = plan.on_time / max(plan.delivered, 1)
    nn_total = sum(t.nn_length for t in plan.trips)
    ui.info("Parcels planned", f"{plan.delivered}/{len(ds.parcels)} in {len(plan.trips)} trips with {vans} van(s)")
    ui.info("On-time delivery", f"{ontime:.1%}")
    ui.info("Average van fill", f"{sum(t.dp_weight for t in plan.trips) / (len(plan.trips) * cap):.1%}"
            "  (knapsack DP keeps vans nearly full)")
    ui.info("Route saving by 2-opt", f"{(nn_total - plan.total_distance) / max(nn_total, 1e-9):.2%}"
            "  compared with nearest neighbour alone")
    ui.info("Documentation", "README.md, docs/PHASE1_DESIGN.md, docs/FINAL_REPORT.md")
    _save_outputs(plan, ds, f"demo_{args.sample}")


def _is_stable(original, result) -> bool:
    pos = {id(p): i for i, p in enumerate(original)}
    for a, b in zip(result, result[1:]):
        if a.sort_key == b.sort_key and pos[id(a)] > pos[id(b)]:
            return False
    return True


def _save_outputs(plan: PlanResult, ds: Dataset, stem: str) -> None:
    from parcelpilot.report import build_report
    OUT.mkdir(exist_ok=True)
    data = plan_to_json(plan, ds)
    (OUT / f"{stem}_plan.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    bench_file = OUT / "benchmarks.json"
    bench = json.loads(bench_file.read_text(encoding="utf-8")) if bench_file.exists() else None
    html = build_report(data, bench, OUT / f"{stem}_dashboard.html")
    print()
    print(c("  ✔ plan saved      ", "green") + str(OUT / f"{stem}_plan.json"))
    print(c("  ✔ dashboard saved ", "green") + str(html))


# --------------------------------------------------------------------------- #
# other commands
# --------------------------------------------------------------------------- #

def cmd_plan(args) -> None:
    ui.banner()
    ds = get_dataset(args)
    planner = CourierPlanner(ds, capacity=args.capacity, max_trips=args.max_trips, vans=args.vans,
                             packer=args.packer, improve=not args.no_2opt,
                             deadline_aware=not args.no_deadline_aware)
    plan = planner.plan()
    ui.section("Instance", "INPUT")
    ui.info("Dataset", ds.name)
    ui.info("Customers / roads / parcels", f"{len(ds.locations) - 1} / {len(ds.roads)} / {len(ds.parcels)}")
    ui.info("Fleet", f"{args.vans} van(s) x {args.capacity} kg")
    ui.info("Packer / 2-opt / deadline-aware", f"{args.packer} / {not args.no_2opt} / {not args.no_deadline_aware}")
    print_day_summary(plan)
    print_timings(planner, plan)
    _save_outputs(plan, ds, Path(args.input).stem if args.input else ds.name)


def cmd_generate(args) -> None:
    DATA.mkdir(exist_ok=True)
    for name, (np_, nc, seed, _, _) in SAMPLES.items():
        ds = generate_dataset(np_, nc, seed=seed, name=name)
        save_dataset(ds, DATA / f"{name}.json")
        print(c("✔", "green"), f"data/{name}.json  ({np_} parcels, {nc} customers, {len(ds.roads)} roads)")


def cmd_benchmark(args) -> None:
    from parcelpilot.benchmark import run_all
    ui.banner("Phase 4 - Performance testing")
    run_all(OUT, quick=args.quick)


def cmd_report(args) -> None:
    from parcelpilot.report import build_report
    plan_file = OUT / f"demo_{args.sample}_plan.json"
    if not plan_file.exists():
        print("Run `python main.py demo` first."); return
    bench_file = OUT / "benchmarks.json"
    bench = json.loads(bench_file.read_text(encoding="utf-8")) if bench_file.exists() else None
    out = build_report(json.loads(plan_file.read_text(encoding="utf-8")), bench,
                       OUT / f"demo_{args.sample}_dashboard.html")
    print(c("✔ dashboard saved ", "green") + str(out))


def main() -> None:
    ap = argparse.ArgumentParser(description="ParcelPilot - intelligent courier planning")
    sub = ap.add_subparsers(dest="cmd")

    d = sub.add_parser("demo", help="annotated step-by-step trace on a sample dataset")
    d.add_argument("--sample", choices=SAMPLES, default="small")
    d.add_argument("--capacity", type=int, default=0)
    d.add_argument("--vans", type=int, default=0)

    p = sub.add_parser("plan", help="plan a generated or JSON dataset")
    p.add_argument("--input", help="dataset JSON (see data/)")
    p.add_argument("--parcels", type=int, default=120)
    p.add_argument("--customers", type=int, default=40)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--capacity", type=int, default=120)
    p.add_argument("--vans", type=int, default=4)
    p.add_argument("--max-trips", type=int, default=None)
    p.add_argument("--packer", choices=["dp", "greedy"], default="dp")
    p.add_argument("--no-2opt", action="store_true")
    p.add_argument("--no-deadline-aware", action="store_true")

    b = sub.add_parser("benchmark", help="Phase 4 runtime experiments")
    b.add_argument("--quick", action="store_true", help="smaller sizes, runs in a few seconds")

    r = sub.add_parser("report", help="rebuild the HTML dashboard")
    r.add_argument("--sample", choices=SAMPLES, default="small")

    sub.add_parser("generate", help="write sample datasets to data/")

    args = ap.parse_args()
    {"demo": cmd_demo, "plan": cmd_plan, "benchmark": cmd_benchmark,
     "report": cmd_report, "generate": cmd_generate}.get(args.cmd or "demo", cmd_demo)(
        args if args.cmd else ap.parse_args(["demo"]))


if __name__ == "__main__":
    main()
