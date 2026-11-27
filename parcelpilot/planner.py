"""
The ParcelPilot pipeline - where every algorithm works together.

             +-------------------+
 parcels --> | 1. MERGE SORT     |  dispatch queue (deadline, -priority, weight)
             +---------+---------+
                       v
             +-------------------+   repeat per trip while parcels remain
             | 2. 0/1 KNAPSACK DP|  optimal subset for van capacity W
             +---------+---------+
                       v
 road graph  +-------------------+
 ----------> | 3. DIJKSTRA x k   |  shortest road distance + path between stops
             +---------+---------+
                       v
             +-------------------+
             | 4. NEAREST NBR TSP|  initial visiting order (approximation)
             | 5. 2-OPT          |  local improvement of that order
             +---------+---------+
                       v
             +-------------------+
             | 6. SIMULATE + PACK|  ETAs, on-time check, LIFO loading plan
             +-------------------+

Each step is timed with time.perf_counter() so Phase 4 can compare them.
"""

from __future__ import annotations

import heapq
import time
from collections import OrderedDict, defaultdict
from typing import Dict, List, Optional

from .graph import Graph
from .knapsack import knapsack_dp, knapsack_dp_optimized, greedy_knapsack
from .models import (Dataset, Parcel, PlanResult, StopVisit, TripPlan,
                     SERVICE_MINUTES, VAN_SPEED)
from .sorting import prioritise_parcels
from .tsp import nearest_neighbour, two_opt, tour_length

RELOAD_MINUTES = 15          # time at the hub between two trips
DP_TABLE_CELL_LIMIT = 400_000  # above this the space-optimised DP is used

# Deadline-aware packing: a parcel whose deadline falls inside the next
# AT_RISK_HORIZON minutes would probably be late if it waited for a later trip,
# so its knapsack value is boosted by AT_RISK_BONUS points for this trip.
AT_RISK_HORIZON = 150
AT_RISK_BONUS = 100


class CourierPlanner:
    """Plans a full day of deliveries for one van.

    Parameters
    ----------
    dataset     : the Dataset to plan
    capacity    : van capacity in kg (integer)
    max_trips   : stop after this many trips (None = until everything is out)
    packer      : "dp" (exact, default) or "greedy" (approximation, for comparison)
    improve     : apply 2-opt after nearest neighbour
    """

    def __init__(self, dataset: Dataset, capacity: int = 120,
                 max_trips: Optional[int] = None, packer: str = "dp",
                 improve: bool = True, deadline_aware: bool = True,
                 vans: int = 1, cache_paths: bool = True,
                 dp_window: Optional[int] = None) -> None:
        self.ds = dataset
        self.vans = max(1, int(vans))
        # Optimisation 1: memoise Dijkstra results across trips (exact, no quality loss)
        self.cache_paths = cache_paths
        self._sp_cache: Optional[dict] = {} if cache_paths else None
        # Optimisation 2: let the DP consider only the first `dp_window` parcels of
        # the sorted queue (the most urgent ones). Cuts O(n*W) to O(window*W).
        self.dp_window = dp_window
        self.deadline_aware = deadline_aware
        self.capacity = int(capacity)
        self.max_trips = max_trips
        self.packer = packer
        self.improve = improve
        self.timings: Dict[str, float] = OrderedDict(
            (k, 0.0) for k in ["sorting", "graph_build", "knapsack_dp",
                               "dijkstra", "tsp_nearest_neighbour", "two_opt", "simulation"])
        self.counters: Dict[str, int] = defaultdict(int)

    # ------------------------------------------------------------------ utils
    def _tick(self, name: str, t0: float) -> float:
        now = time.perf_counter()
        self.timings[name] += now - t0
        return now

    def effective_value(self, p: Parcel, clock: float) -> int:
        """Knapsack value of parcel p for a trip departing at `clock`."""
        if self.deadline_aware and p.deadline <= clock + AT_RISK_HORIZON:
            return p.value + AT_RISK_BONUS
        return p.value

    # ------------------------------------------------------------------- main
    def plan(self) -> PlanResult:
        ds = self.ds

        # 1) SORT ------------------------------------------------------------
        t0 = time.perf_counter()
        sort_stats: Dict[str, int] = {}
        queue = prioritise_parcels(ds.parcels, stats=sort_stats)
        self.counters["sort_comparisons"] = sort_stats["comparisons"]
        t0 = self._tick("sorting", t0)

        # 2) GRAPH -----------------------------------------------------------
        graph = Graph.from_edges([l.node_id for l in ds.locations], ds.roads)
        self.graph = graph
        t0 = self._tick("graph_build", t0)

        # Parcels that can never fit in the van are reported, not planned.
        oversize = [p for p in queue if p.weight > self.capacity]
        remaining: List[Parcel] = [p for p in queue if p.weight <= self.capacity]

        # Fleet dispatch: a min-heap of (time the van is free, van number).
        # The next trip always goes to the van that becomes free first.
        trips: List[TripPlan] = []
        fleet = [(0.0, v) for v in range(1, self.vans + 1)]
        heapq.heapify(fleet)
        while remaining and (self.max_trips is None or len(trips) < self.max_trips):
            clock, van = heapq.heappop(fleet)
            trip = self._plan_trip(len(trips) + 1, remaining, clock, graph)
            if not trip.selected:
                break
            trip.van = van
            chosen_ids = {p.parcel_id for p in trip.selected}
            remaining = [p for p in remaining if p.parcel_id not in chosen_ids]
            trips.append(trip)
            heapq.heappush(fleet, (trip.end_time + RELOAD_MINUTES, van))

        return PlanResult(ds.name, self.capacity, queue, trips,
                          undelivered=oversize + remaining, timings=dict(self.timings))

    # ------------------------------------------------------------- one trip
    def _plan_trip(self, trip_no: int, queue: List[Parcel], start: float, graph: Graph) -> TripPlan:
        depot = self.ds.depot_id

        # 2) KNAPSACK --------------------------------------------------------
        t0 = time.perf_counter()
        preview: List[List[int]] = []
        val = lambda p: self.effective_value(p, start)
        cands = queue[:self.dp_window] if self.dp_window else queue
        if self.packer == "greedy":
            res = greedy_knapsack(cands, self.capacity, value=val)
        elif (len(cands) + 1) * (self.capacity + 1) <= DP_TABLE_CELL_LIMIT:
            res = knapsack_dp(cands, self.capacity, value=val, keep_table=True)
            preview = [row[:] for row in res.table[:13]]          # evidence for the report
        else:
            res = knapsack_dp_optimized(cands, self.capacity, value=val)
        self.counters["dp_cells"] += res.cells
        t0 = self._tick("knapsack_dp", t0)

        selected = res.selected
        by_stop: Dict[int, List[Parcel]] = defaultdict(list)
        for p in selected:
            by_stop[p.destination].append(p)
        stops = list(by_stop.keys())

        # 3) DIJKSTRA (metric closure between depot + stops) ----------------
        nodes = [depot] + [s for s in stops if s != depot]
        dj_stats: Dict[str, int] = {}
        matrix, paths = graph.distance_matrix(nodes, stats=dj_stats, cache=self._sp_cache)
        self.counters["dijkstra_runs"] += dj_stats.get("runs", 0)
        self.counters["heap_pops"] += dj_stats.get("heap_pops", 0)
        t0 = self._tick("dijkstra", t0)

        # 4) NEAREST NEIGHBOUR ----------------------------------------------
        tour = nearest_neighbour(matrix, depot, stops)
        nn_len = tour_length(tour, matrix)
        t0 = self._tick("tsp_nearest_neighbour", t0)

        # 5) 2-OPT -----------------------------------------------------------
        if self.improve and len(tour) > 4:
            tour, moves = two_opt(tour, matrix)
            self.counters["two_opt_moves"] += moves
        route_len = tour_length(tour, matrix)
        t0 = self._tick("two_opt", t0)

        # 6) SIMULATE + PACKING PLAN ---------------------------------------
        visits: List[StopVisit] = []
        t = start
        for a, b in zip(tour, tour[1:]):
            leg = matrix[a][b]
            t += leg / VAN_SPEED
            if b == depot:
                visits.append(StopVisit(b, self.ds.location(b).name, t, [], paths[(a, b)], leg))
            else:
                # deliver urgent parcels first at this stop (already in dispatch order)
                visits.append(StopVisit(b, self.ds.location(b).name, t, by_stop[b], paths[(a, b)], leg))
                t += SERVICE_MINUTES
        end = t

        # LIFO packing: parcels for the LAST stop go in first (deepest), heavy
        # items at the bottom, fragile items last (on top).
        stop_rank = {node: i for i, node in enumerate(tour[1:-1])}
        load_order = sorted(selected, key=lambda p: (-stop_rank[p.destination], p.fragile, -p.weight))
        self._tick("simulation", t0)

        return TripPlan(
            trip_no=trip_no, start_time=start, selected=selected, load_order=load_order,
            stop_order=tour, nn_length=nn_len, route_length=route_len,
            stops=visits, end_time=end, dp_value=res.total_value, dp_weight=res.total_weight,
            dp_table_preview=preview,
        )
