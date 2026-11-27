"""
ParcelPilot - An Intelligent Courier Planning System
=====================================================

ADA Capstone Project. Given a list of parcels and delivery points, ParcelPilot
produces:

  1. a prioritised dispatch queue          (Sorting - Merge Sort)
  2. an optimal van packing plan per trip  (Dynamic Programming - 0/1 Knapsack)
  3. shortest road paths between stops     (Graph Algorithm - Dijkstra)
  4. an ordered delivery route             (Approximation - Nearest-Neighbour TSP
                                             + 2-opt local improvement)

Modules
-------
models      : data classes (Location, Parcel, Dataset, TripPlan, PlanResult)
datagen     : reproducible synthetic city + parcel generator, JSON load/save
sorting     : merge / quick / heap / insertion sort with comparison counters
knapsack    : 0/1 knapsack DP (2-D table + space-optimised), greedy approx,
              brute force verifier
graph       : weighted undirected road graph + Dijkstra + path reconstruction
tsp         : nearest-neighbour heuristic, 2-opt, Held-Karp exact (small n)
planner     : the end-to-end pipeline that glues every algorithm together
console     : pretty, colourful terminal output helpers
report      : self-contained HTML "mission control" dashboard (inline SVG)
"""

__version__ = "1.0.0"
__all__ = ["models", "datagen", "sorting", "knapsack", "graph", "tsp", "planner"]
