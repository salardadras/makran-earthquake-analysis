"""Version A operational filtering of earthquake records."""
from __future__ import annotations

from datetime import date, time
from decimal import Decimal, InvalidOperation
import re
from makran.magnitude.selection import select_magnitude
from makran.results import EventPartitions, PartitionCounts

EARTHQUAKES = {"ke", "se", "fe", "de"}
EXPLOSIONS = {"km", "sm", "kn", "sn", "kh", "sh", "kx", "sx"}
INDUCED = {"ki", "si"}


def process_partitions(events: list[dict]) -> EventPartitions:
    """Apply historical event disposition, selection and rectangle partition."""
    partitions: EventPartitions = {
        'final': [], 'outside': [], 'explosion': [], 'induced': [], 'other': []
    }
    for event in events:
        try:
            latitude, longitude, depth = (Decimal(event[field]) for field in ("latitude", "longitude", "depth_km"))
            if not all(value.is_finite() for value in (latitude, longitude, depth)):
                raise ValueError("non-finite coordinate or depth")
            if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', event['origin_date']) or not re.fullmatch(r'[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?', event['origin_time']):
                raise ValueError('invalid date/time format')
            date.fromisoformat(event["origin_date"])
            time.fromisoformat(event["origin_time"])
        except (KeyError, InvalidOperation, ValueError) as error:
            raise ValueError(f"Invalid origin for event {event.get('event_id')}: {error}") from error
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180 and depth >= 0):
            raise ValueError(f"Invalid coordinates or depth for event {event['event_id']}")
        if event["depfix"] not in ("TRUE", "FALSE", ""):
            raise ValueError(f"Invalid DEPFIX for event {event['event_id']}")
        kind = event["event_type"]
        inside = 23 <= latitude <= 29 and 56 <= longitude <= 66
        record = {**event, 'magnitude_slots': len(event['slots']),
                  'inside_study_rectangle': inside, 'suspected_earthquake_flag': kind == 'se',
                  'depth_10km_flag': depth == 10, 'depth_33km_flag': depth == 33, 'depth_fixed_isc_flag': event['depfix'] == 'TRUE'}
        if kind not in EARTHQUAKES:
            partitions['explosion' if kind in EXPLOSIONS else 'induced' if kind in INDUCED else 'other'].append(record)
            continue
        record.update(select_magnitude(event['origin_author'], event['slots']))
        partitions['final' if inside else 'outside'].append(record)
    return partitions


def process_events(events: list[dict]) -> tuple[list[dict], PartitionCounts]:
    """Return retained records and counts, with all partitions accounted for."""
    partitions = process_partitions(events)
    return partitions['final'], partition_counts(partitions)


def partition_counts(partitions: EventPartitions) -> PartitionCounts:
    """Summarize a previously validated set of event partitions."""
    counts: PartitionCounts = {'raw': sum(len(records) for records in partitions.values()),
              'earthquakes': len(partitions['final']) + len(partitions['outside']),
              'explosions': len(partitions['explosion']), 'induced': len(partitions['induced']),
              'other': len(partitions['other']), 'outside': len(partitions['outside']), 'retained': len(partitions['final'])}
    return counts
