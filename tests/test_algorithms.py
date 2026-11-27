"""
Correctness evidence for every algorithm (Phase 4).

Each algorithm is checked against an independent, simpler (often slower)
reference implementation on many random inputs:

    sorting   -> Python's built-in sorted() (Timsort, stable)
    knapsack  -> brute-force enumeration of all 2^n subsets
    dijkstra  -> Floyd-Warshall all-pairs shortest paths
    tsp       -> Held-Karp exact optimum (NN/2-opt must be >= optimum,
                 2-opt must never be worse than NN)
    planner   -> invariants: capacity respected, every parcel delivered once,
                 route starts/ends at the hub, ETAs consistent

Run:  python -m unittest discover -s tests -v
"""

import random
import unittest
from itertools import permutations

from parcelpilot.datagen import generate_city, generate_dataset, generate_parcels
from parcelpilot.graph import Graph, floyd_warshall
from parcelpilot.knapsack import (brute_force_knapsack, greedy_knapsack, knapsack_dp,
                                  knapsack_dp_optimized)
from parcelpilot.models import Parcel
from parcelpilot.planner import CourierPlanner
from parcelpilot.sorting import SORTERS, merge_sort
from parcelpilot.tsp import held_karp, nearest_neighbour, tour_length, two_opt


class Item:
    def __init__(self, w, v):
        self.weight, self.value = w, v

    def __repr__(self):
        return f"Item(w={self.weight}, v={self.value})"


class TestSorting(unittest.TestCase):
    def test_all_sorters_match_builtin_on_random_ints(self):
        rng = random.Random(1)
        for n in [0, 1, 2, 3, 10, 57, 200]:
            data = [rng.randint(-50, 50) for _ in range(n)]
            for name, fn in SORTERS.items():
                with self.subTest(algo=name, n=n):
                    self.assertEqual(fn(data), sorted(data))

    def test_sorters_handle_sorted_reversed_and_duplicates(self):
        cases = [list(range(100)), list(range(100, 0, -1)), [5] * 50, [2, 1] * 30]
        for data in cases:
            for name, fn in SORTERS.items():
                with self.subTest(algo=name):
                    self.assertEqual(fn(data), sorted(data))

    def test_input_not_mutated(self):
        data = [3, 1, 2]
        for fn in SORTERS.values():
            fn(data)
        self.assertEqual(data, [3, 1, 2])

    def test_merge_sort_is_stable_on_parcels(self):
        locs, _ = generate_city(10, seed=3)
        parcels = generate_parcels(300, locs, seed=3)
        out = merge_sort(parcels, key=lambda p: p.sort_key)
        ref = sorted(parcels, key=lambda p: p.sort_key)        # Timsort is stable
        self.assertEqual([p.parcel_id for p in out], [p.parcel_id for p in ref])

    def test_quick_and_heap_are_not_guaranteed_stable(self):
        # (key, original position) pairs with many equal keys
        data = [(k, i) for i, k in enumerate([1, 0] * 40)]
        stable = sorted(data, key=lambda x: x[0])
        unstable_seen = any(SORTERS[a](data, key=lambda x: x[0]) != stable for a in ("quick", "heap"))
        self.assertTrue(unstable_seen, "expected at least one unstable result - shows why merge sort was chosen")

    def test_dispatch_order_rules(self):
        a = Parcel("A", 1, 10, "STANDARD", 120)
        b = Parcel("B", 1, 10, "EXPRESS", 120)
        c = Parcel("C", 1, 2, "EXPRESS", 120)
        d = Parcel("D", 1, 1, "EXPRESS", 60)
        out = merge_sort([a, b, c, d], key=lambda p: p.sort_key)
        self.assertEqual([p.parcel_id for p in out], ["D", "C", "B", "A"])


class TestKnapsack(unittest.TestCase):
    def test_dp_matches_brute_force(self):
        rng = random.Random(7)
        for trial in range(150):
            items = [Item(rng.randint(1, 15), rng.randint(1, 40)) for _ in range(rng.randint(0, 12))]
            W = rng.randint(0, 40)
            bf = brute_force_knapsack(items, W)
            for fn in (knapsack_dp, knapsack_dp_optimized):
                res = fn(items, W)
                with self.subTest(trial=trial, fn=fn.__name__):
                    self.assertEqual(res.total_value, bf.total_value)
                    self.assertLessEqual(res.total_weight, W)
                    self.assertEqual(sum(i.value for i in res.selected), res.total_value)
                    self.assertEqual(len(set(map(id, res.selected))), len(res.selected))

    def test_textbook_example(self):
        items = [Item(1, 1), Item(3, 4), Item(4, 5), Item(5, 7)]
        res = knapsack_dp(items, 7)
        self.assertEqual(res.total_value, 9)            # items (3,4) + (4,5)
        self.assertEqual(res.table[4][7], 9)

    def test_greedy_is_half_approximation(self):
        rng = random.Random(11)
        for _ in range(200):
            items = [Item(rng.randint(1, 30), rng.randint(1, 60)) for _ in range(rng.randint(1, 10))]
            W = rng.randint(1, 50)
            opt = knapsack_dp(items, W, keep_table=False).total_value
            g = greedy_knapsack(items, W)
            self.assertLessEqual(g.total_weight, W)
            self.assertLessEqual(g.total_value, opt)
            self.assertGreaterEqual(2 * g.total_value, opt)

    def test_greedy_can_be_suboptimal(self):
        items = [Item(10, 60), Item(20, 100), Item(30, 120)]     # classic counter-example
        self.assertEqual(knapsack_dp(items, 50).total_value, 220)
        self.assertLess(greedy_knapsack(items, 50).total_value, 220)


class TestDijkstra(unittest.TestCase):
    def test_matches_floyd_warshall_on_random_graphs(self):
        for seed in range(12):
            locs, roads = generate_city(25, seed=seed)
            nodes = [l.node_id for l in locs]
            g = Graph.from_edges(nodes, roads)
            fw = floyd_warshall(nodes, roads)
            for s in nodes[:6]:
                dist, prev = g.dijkstra(s)
                for t in nodes:
                    self.assertAlmostEqual(dist[t], fw[s][t], places=6)
                    path = Graph.build_path(prev, t)
                    self.assertEqual(path[0], s); self.assertEqual(path[-1], t)
                    # the path's length must equal the reported distance
                    w = {(u, v): d for u, v, d in roads}
                    w.update({(v, u): d for u, v, d in roads})
                    self.assertAlmostEqual(sum(w[(a, b)] for a, b in zip(path, path[1:])), dist[t], places=6)

    def test_small_known_graph(self):
        g = Graph.from_edges(range(5), [(0, 1, 4), (0, 2, 1), (2, 1, 2), (1, 3, 1), (2, 3, 5), (3, 4, 3)])
        d, path = g.shortest_path(0, 4)
        self.assertEqual(d, 7)
        self.assertEqual(path, [0, 2, 1, 3, 4])

    def test_negative_weight_rejected(self):
        with self.assertRaises(ValueError):
            Graph().add_edge(0, 1, -1)

    def test_generated_city_is_connected(self):
        for n in [5, 30, 120]:
            locs, roads = generate_city(n, seed=n)
            self.assertTrue(Graph.from_edges([l.node_id for l in locs], roads).is_connected())


class TestTSP(unittest.TestCase):
    def _instance(self, k, seed):
        locs, roads = generate_city(k * 2 + 5, seed=seed)
        g = Graph.from_edges([l.node_id for l in locs], roads)
        stops = random.Random(seed).sample(range(1, len(locs)), k)
        M, _ = g.distance_matrix([0] + stops)
        return M, stops

    def test_nn_visits_every_stop_once(self):
        M, stops = self._instance(10, 1)
        tour = nearest_neighbour(M, 0, stops)
        self.assertEqual(tour[0], 0); self.assertEqual(tour[-1], 0)
        self.assertEqual(sorted(tour[1:-1]), sorted(stops))

    def test_held_karp_equals_brute_force(self):
        for seed in range(5):
            M, stops = self._instance(6, seed)
            best = min(tour_length([0, *p, 0], M) for p in permutations(stops))
            self.assertAlmostEqual(held_karp(M, 0, stops)[0], best, places=6)

    def test_two_opt_never_worse_and_bounded_by_optimum(self):
        for seed in range(15):
            M, stops = self._instance(8, seed)
            nn = nearest_neighbour(M, 0, stops)
            imp, _ = two_opt(nn, M)
            opt, _ = held_karp(M, 0, stops)
            self.assertEqual(sorted(imp[1:-1]), sorted(stops))
            self.assertLessEqual(tour_length(imp, M), tour_length(nn, M) + 1e-9)
            self.assertGreaterEqual(tour_length(imp, M), opt - 1e-9)


class TestPlanner(unittest.TestCase):
    def test_end_to_end_invariants(self):
        for vans in (1, 3):
            ds = generate_dataset(120, 30, seed=5)
            plan = CourierPlanner(ds, capacity=100, vans=vans).plan()
            delivered = [p.parcel_id for t in plan.trips for p in t.selected]
            self.assertEqual(len(delivered), len(set(delivered)), "parcel delivered twice")
            self.assertEqual(len(delivered) + len(plan.undelivered), len(ds.parcels))
            for t in plan.trips:
                self.assertLessEqual(t.dp_weight, 100)
                self.assertEqual(t.stop_order[0], 0); self.assertEqual(t.stop_order[-1], 0)
                self.assertEqual(sorted(p.parcel_id for p in t.load_order), sorted(p.parcel_id for p in t.selected))
                arrivals = [s.arrival for s in t.stops]
                self.assertEqual(arrivals, sorted(arrivals))
                self.assertLessEqual(t.route_length, t.nn_length + 1e-9)
                for s in t.stops:                       # each leg follows real roads
                    self.assertEqual(s.road_path[-1], s.node_id)

    def test_oversize_parcels_reported(self):
        ds = generate_dataset(40, 10, seed=2)
        plan = CourierPlanner(ds, capacity=10).plan()
        heavy = {p.parcel_id for p in ds.parcels if p.weight > 10}
        self.assertTrue(heavy.issubset({p.parcel_id for p in plan.undelivered}))

    def test_deterministic(self):
        ds = generate_dataset(60, 20, seed=9)
        a = CourierPlanner(ds, capacity=80, vans=2).plan()
        b = CourierPlanner(ds, capacity=80, vans=2).plan()
        self.assertEqual([t.stop_order for t in a.trips], [t.stop_order for t in b.trips])


if __name__ == "__main__":
    unittest.main()
