"""Parse the nine origin fields and ordered magnitude triples."""
from __future__ import annotations

import csv
import io
import re

RAW_HEADER = ("EVENTID", "TYPE", "AUTHOR", "DATE", "TIME", "LAT", "LON", "DEPTH", "DEPFIX", "AUTHOR", "TYPE", "MAG")
EVENT_FIELDS = ("event_id", "event_type", "origin_author", "origin_date", "origin_time", "latitude", "longitude", "depth_km", "depfix")


def split_record(row: list[str]) -> tuple[list[str], list[tuple[str, str, str]], bool]:
    """Split one physical record while retaining empty magnitude slots."""
    if len(row) < 9:
        raise ValueError("Fewer than nine origin fields")
    tail = row[9:]
    trailing = len(tail) % 3 == 1 and tail[-1] == ""
    if len(tail) % 3 and not trailing:
        raise ValueError("Magnitude fields do not form complete triples")
    if trailing:
        tail = tail[:-1]
    slots = [tuple(value.strip() for value in tail[index:index + 3]) for index in range(0, len(tail), 3)]
    return [value.strip() for value in row[:9]], slots, trailing


def audit_catalogue(payload: bytes) -> tuple[list[dict], list[dict]]:
    """Parse physical records and retain malformed lines for audit."""
    source = io.StringIO(payload.decode("utf-8-sig"), newline="")
    header = next(csv.reader([source.readline()], strict=True), [])
    if tuple(value.strip() for value in header) != RAW_HEADER:
        raise ValueError("Unexpected raw catalogue header")
    events = []
    identifiers = set()
    rejected = []
    for line, text in enumerate(source, 2):
        try:
            fields, slots, trailing = split_record(next(csv.reader([text], strict=True)))
        except (csv.Error, ValueError) as error:
            rejected.append({'source_line': line, 'reason': str(error), 'raw_record': text.rstrip('\r\n')})
            continue
        event = dict(zip(EVENT_FIELDS, fields))
        identifier = event["event_id"]
        if not re.fullmatch(r'[0-9]+', identifier) or identifier in identifiers:
            raise ValueError(f"Invalid or duplicate event ID at line {line}: {identifier}")
        identifiers.add(identifier)
        event.update(source_line=line, slots=slots, trailing_empty_field=trailing)
        events.append(event)
    if not events:
        raise ValueError("Raw catalogue is empty")
    return events, rejected


def parse_catalogue(payload: bytes) -> list[dict]:
    """Parse a catalogue, refusing to process quarantined records silently."""
    events, rejected = audit_catalogue(payload)
    if rejected:
        raise ValueError(f"{len(rejected)} malformed records quarantined; first line {rejected[0]['source_line']}")
    return events


def reconcile_sidecars(events: list[dict], event_csv: bytes, report_csv: bytes) -> None:
    """Check exact normalized rows and report slots against parsed raw events."""
    event_header = ('source_line', *EVENT_FIELDS, 'magnitude_slots', 'trailing_empty_field')
    report_header = ('source_line', 'event_id', 'report_index', 'magnitude_author', 'magnitude_type', 'magnitude')
    def read(payload: bytes, header: tuple, label: str) -> list[tuple]:
        reader = csv.reader(io.StringIO(payload.decode('utf-8-sig'), newline=''), strict=True)
        if tuple(next(reader, [])) != header:
            raise ValueError(f'Unexpected {label} header')
        return [tuple(row) for row in reader]
    expected_events = [(str(event['source_line']), *(event[field] for field in EVENT_FIELDS), str(len(event['slots'])), str(int(event['trailing_empty_field']))) for event in events]
    expected_reports = [(str(event['source_line']), event['event_id'], str(index), *slot)
                        for event in events for index, slot in enumerate(event['slots'], 1) if any(slot)]
    if read(event_csv, event_header, 'event') != expected_events:
        raise ValueError('Normalized event sidecar differs from raw records')
    if read(report_csv, report_header, 'report') != expected_reports:
        raise ValueError('Normalized report sidecar differs from raw magnitude slots')
