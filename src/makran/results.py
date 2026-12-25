"""Typed descriptions of stable dictionary-shaped scientific results.

These types document existing keys; they do not change serialization or the
historical CSV schemas. Event records may contain private information.
"""

from typing import Any, TypedDict


class FrequencyBin(TypedDict):
    """One 0.1-magnitude FMD bin and its observed event counts."""

    magnitude: float
    incremental_count: int
    cumulative_count: int


class EventPartitions(TypedDict):
    """The five disjoint historical Week 2 event partitions."""

    final: list[dict[str, Any]]
    outside: list[dict[str, Any]]
    explosion: list[dict[str, Any]]
    induced: list[dict[str, Any]]
    other: list[dict[str, Any]]


class PartitionCounts(TypedDict):
    """Counts in the Week 2 processing summary."""

    raw: int
    earthquakes: int
    explosions: int
    induced: int
    other: int
    outside: int
    retained: int
