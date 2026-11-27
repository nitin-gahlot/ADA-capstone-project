"""
Data model for the courier-planning problem (Phase 1 - data design).

Every algorithm in the project works on these small, explicit structures so the
data flow between phases is easy to follow:

    Dataset(locations, roads, parcels)
        -> sorted parcels          (sorting.py)
        -> selected parcels / trip (knapsack.py)
        -> distance matrix         (graph.py  - Dijkstra)
        -> ordered route           (tsp.py    - NN + 2-opt)
        -> TripPlan / PlanResult   (planner.py)
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Tuple

# --------------------------------------------------------------------------- #
# Constants that define the business rules
# --------------------------------------------------------------------------- #

#: Service levels, from most to least important. The rank is used by sorting.
PRIORITY_RANK: Dict[str, int] = {"EXPRESS": 3, "PRIORITY": 2, "STANDARD": 1}

#: Base utility points a parcel is worth when delivered (used as DP "value").
PRIORITY_POINTS: Dict[str, int] = {"EXPRESS": 50, "PRIORITY": 30, "STANDARD": 15}

#: Maximum extra points for urgency (an early deadline is worth more).
URGENCY_BONUS_MAX = 20

#: Length of a courier shift in minutes (08:00 -> 20:00).
SHIFT_MINUTES = 12 * 60

#: Van speed in distance-units per minute (1 unit ~ 100 m => 30 km/h average).
VAN_SPEED = 5.0

#: Minutes spent at each stop (parking + hand-over).
SERVICE_MINUTES = 4


def minutes_to_clock(minutes: float, start_hour: int = 8) -> str:
    """Convert minutes-after-shift-start into an HH:MM clock string."""
    total = int(round(minutes)) + start_hour * 60
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


# --------------------------------------------------------------------------- #
# Core entities
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Location:
    """A node of the road graph: the depot or a customer delivery point."""

    node_id: int
    name: str
    x: float
    y: float
    is_depot: bool = False


@dataclass
class Parcel:
    """A parcel that must be delivered to one Location.

    Attributes
    ----------
    parcel_id   : human readable id, e.g. "PX-0007"
    destination : node_id of the customer Location
    weight      : integer kilograms (integer so the DP table can index by it)
    priority    : "EXPRESS" | "PRIORITY" | "STANDARD"
    deadline    : latest delivery time, minutes after the shift starts
    fragile     : fragile parcels are loaded on top in the packing plan
    """

    parcel_id: str
    destination: int
    weight: int
    priority: str
    deadline: int
    fragile: bool = False

    # ---- derived attributes -------------------------------------------------
    @property
    def priority_rank(self) -> int:
        return PRIORITY_RANK[self.priority]

    @property
    def value(self) -> int:
        """Utility points used as the knapsack 'value'.

        value = base points for the service level
              + an urgency bonus that grows linearly as the deadline gets earlier.
        """
        urgency = 1.0 - min(self.deadline, SHIFT_MINUTES) / SHIFT_MINUTES
        return PRIORITY_POINTS[self.priority] + round(URGENCY_BONUS_MAX * urgency)

    @property
    def sort_key(self) -> Tuple[int, int, int]:
        """Dispatch order: earliest deadline first, then higher priority,
        then lighter parcel (so small urgent parcels float to the top)."""
        return (self.deadline, -self.priority_rank, self.weight)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Dataset:
    """Everything the planner needs: the map, the roads and the parcels."""

    locations: List[Location]
    roads: List[Tuple[int, int, float]]  # (u, v, distance) undirected
    parcels: List[Parcel]
    depot_id: int = 0
    name: str = "dataset"

    def location(self, node_id: int) -> Location:
        return self._index()[node_id]

    def _index(self) -> Dict[int, Location]:
        if not hasattr(self, "_loc_cache"):
            object.__setattr__(self, "_loc_cache", {l.node_id: l for l in self.locations})
        return self._loc_cache  # type: ignore[attr-defined]


# --------------------------------------------------------------------------- #
# Planner outputs
# --------------------------------------------------------------------------- #

@dataclass
class StopVisit:
    """One stop of a trip with its arrival time and the parcels dropped there."""

    node_id: int
    name: str
    arrival: float               # minutes after shift start
    parcels: List[Parcel]
    road_path: List[int]         # full Dijkstra path from previous stop
    leg_distance: float

    @property
    def late_parcels(self) -> List[Parcel]:
        return [p for p in self.parcels if self.arrival > p.deadline]


@dataclass
class TripPlan:
    """The result of planning a single van trip."""

    trip_no: int
    start_time: float
    selected: List[Parcel]                 # chosen by the knapsack DP
    load_order: List[Parcel]               # packing plan (first in -> deepest)
    stop_order: List[int]                  # depot, s1, s2, ..., depot
    nn_length: float                       # route length after Nearest Neighbour
    route_length: float                    # route length after 2-opt
    stops: List[StopVisit] = field(default_factory=list)
    end_time: float = 0.0
    dp_value: int = 0
    dp_weight: int = 0
    dp_table_preview: List[List[int]] = field(default_factory=list)
    van: int = 1                           # which van of the fleet runs this trip

    @property
    def on_time(self) -> int:
        return sum(len(s.parcels) - len(s.late_parcels) for s in self.stops)

    @property
    def late(self) -> int:
        return sum(len(s.late_parcels) for s in self.stops)


@dataclass
class PlanResult:
    """Whole-day plan: several trips plus timing information for Phase 4."""

    dataset_name: str
    capacity: int
    sorted_parcels: List[Parcel]
    trips: List[TripPlan]
    undelivered: List[Parcel]
    timings: Dict[str, float]              # step name -> seconds

    @property
    def total_distance(self) -> float:
        return sum(t.route_length for t in self.trips)

    @property
    def delivered(self) -> int:
        return sum(len(t.selected) for t in self.trips)

    @property
    def on_time(self) -> int:
        return sum(t.on_time for t in self.trips)
