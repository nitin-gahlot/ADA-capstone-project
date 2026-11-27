"""
Reproducible synthetic datasets + JSON persistence.

The generator builds a believable little city:

* Locations are scattered on a 100 x 100 grid, depot near the centre.
* Each location gets a road to its k nearest neighbours. Road length is the
  straight-line distance times a random "traffic / winding" factor 1.0-1.5,
  so the shortest road path is NOT simply the straight line - Dijkstra has
  real work to do.
* Disconnected components are joined by their closest pair of nodes so the
  graph is always connected.
* Parcels get a random customer, weight 1-25 kg, service level and deadline.

Everything is driven by a seeded random.Random, so the same seed always gives
the same dataset (important for repeatable experiments and screenshots).
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import List, Tuple

from .models import Dataset, Location, Parcel, SHIFT_MINUTES

_PREFIX = ["Maple", "Cedar", "Lotus", "Indigo", "Saffron", "Banyan", "Coral", "Amber",
           "Jasmine", "Neem", "Orchid", "Peacock", "Marigold", "Teak", "Willow", "Ruby",
           "Falcon", "Monsoon", "Silver", "Tulsi", "Ashoka", "Comet", "Harbor", "Lavender"]
_SUFFIX = ["Court", "Plaza", "Heights", "Residency", "Market", "Enclave", "Square",
           "Towers", "Gardens", "Park", "Colony", "Arcade", "Villas", "Nagar", "Point"]


def _names(n: int, rng: random.Random) -> List[str]:
    pool = [f"{a} {b}" for a in _PREFIX for b in _SUFFIX]
    rng.shuffle(pool)
    out = []
    for i in range(n):
        base = pool[i % len(pool)]
        out.append(base if i < len(pool) else f"{base} {i // len(pool) + 1}")
    return out


def generate_city(n_customers: int, k: int = 3, seed: int = 7) -> Tuple[List[Location], List[Tuple[int, int, float]]]:
    rng = random.Random(seed)
    names = _names(n_customers, rng)
    locs = [Location(0, "ParcelPilot HUB", 50.0, 50.0, is_depot=True)]
    for i in range(1, n_customers + 1):
        locs.append(Location(i, names[i - 1], round(rng.uniform(2, 98), 1), round(rng.uniform(2, 98), 1)))

    def euclid(a: Location, b: Location) -> float:
        return math.hypot(a.x - b.x, a.y - b.y)

    edges = {}
    for a in locs:
        nearest = sorted((euclid(a, b), b.node_id) for b in locs if b.node_id != a.node_id)[:k]
        for d, bid in nearest:
            key = (min(a.node_id, bid), max(a.node_id, bid))
            if key not in edges:
                edges[key] = round(d * rng.uniform(1.0, 1.5), 2)

    # --- make sure the graph is connected (join closest pair of components) --
    parent = list(range(len(locs)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for u, v in edges:
        parent[find(u)] = find(v)
    while len({find(l.node_id) for l in locs}) > 1:
        root0 = find(0)
        best = None
        for a in locs:
            if find(a.node_id) != root0:
                continue
            for b in locs:
                if find(b.node_id) == root0:
                    continue
                d = euclid(a, b)
                if best is None or d < best[0]:
                    best = (d, a.node_id, b.node_id)
        d, u, v = best
        edges[(min(u, v), max(u, v))] = round(d * 1.1, 2)
        parent[find(u)] = find(v)

    return locs, [(u, v, w) for (u, v), w in sorted(edges.items())]


def generate_parcels(n: int, locations: List[Location], seed: int = 7,
                     max_weight: int = 25) -> List[Parcel]:
    rng = random.Random(seed * 1009 + n)
    customers = [l.node_id for l in locations if not l.is_depot]
    parcels = []
    for i in range(1, n + 1):
        prio = rng.choices(["EXPRESS", "PRIORITY", "STANDARD"], weights=[2, 3, 5])[0]
        # express parcels tend to have earlier deadlines
        lo, hi = {"EXPRESS": (60, 300), "PRIORITY": (120, 480), "STANDARD": (240, SHIFT_MINUTES)}[prio]
        deadline = rng.randrange(lo, hi + 1, 30)          # 30-minute slots -> many ties
        parcels.append(Parcel(
            parcel_id=f"PX-{i:04d}",
            destination=rng.choice(customers),
            weight=rng.randint(1, max_weight),
            priority=prio,
            deadline=deadline,
            fragile=rng.random() < 0.15,
        ))
    return parcels


def generate_dataset(n_parcels: int, n_customers: int, seed: int = 7, name: str = "") -> Dataset:
    locs, roads = generate_city(n_customers, seed=seed)
    parcels = generate_parcels(n_parcels, locs, seed=seed)
    return Dataset(locs, roads, parcels, depot_id=0,
                   name=name or f"synthetic-{n_parcels}p-{n_customers}c-s{seed}")


# --------------------------------------------------------------------------- #
# JSON persistence (so datasets can be hand-edited and re-used)
# --------------------------------------------------------------------------- #

def save_dataset(ds: Dataset, path: str | Path) -> None:
    data = {
        "name": ds.name,
        "depot_id": ds.depot_id,
        "locations": [vars(l) for l in ds.locations],
        "roads": [list(r) for r in ds.roads],
        "parcels": [p.to_dict() for p in ds.parcels],
    }
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_dataset(path: str | Path) -> Dataset:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    locs = [Location(**l) for l in data["locations"]]
    roads = [(int(u), int(v), float(w)) for u, v, w in data["roads"]]
    parcels = [Parcel(**p) for p in data["parcels"]]
    return Dataset(locs, roads, parcels, depot_id=data.get("depot_id", 0),
                   name=data.get("name", Path(path).stem))
