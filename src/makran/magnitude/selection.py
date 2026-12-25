"""Reimplementation of the Week 2 Version A magnitude selection policy."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re

DIRECT = {"mw", "mww", "mwc", "mwb", "mwr"}
AGENCIES = {"GCMT": 0, "HRVD": 0, "NEIC": 1, "NIED": 2, "JMA": 3, "IDC": 4}
METHODS = {"mww": 0, "mwc": 1, "mwb": 2}


def select_magnitude(origin_author: str, slots: list[tuple[str, str, str]]) -> dict:
    """Select a numeric slot; preserve case and report the source-slot index."""
    reports = []
    for index, (author, kind, value) in enumerate(slots, 1):
        if not value:
            continue
        if not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?', value):
            continue
        try:
            number = Decimal(value)
        except InvalidOperation as error:
            raise ValueError(f"Invalid magnitude at slot {index}: {value}") from error
        if not number.is_finite():
            raise ValueError(f"Non-finite magnitude at slot {index}")
        reports.append((index, author, kind, value, number))
    direct = [report for report in reports if report[2].lower() in DIRECT]
    if not reports:
        return {"selected_magnitude": "", "selected_magnitude_type": "", "selected_magnitude_author": "", "selected_report_index": "", "magnitude_candidate_count": 0, "direct_mw_candidate_count": 0, 'magnitude_selection_rule': 'no_numeric_magnitude', 'magnitude_selection_review_flag': True, 'magnitude_selection_note': 'no_numeric_magnitude'}
    pool = direct or reports
    candidates = pool[:]
    def choose(candidates: list[tuple], author: str) -> tuple:
        matching = [report for report in candidates if author and report[1] == author]
        reason_set = set()
        if matching:
            pool = matching
            rule = 'prime_author_proxy'
        else:
            def rank(report: tuple) -> int:
                return 99 if report[1] == 'IDC' and report[2] != 'mb' else AGENCIES.get(report[1], 99)
            best = min(map(rank, candidates))
            pool = [report for report in candidates if rank(report) == best] if best < 99 else candidates[:]
            rule = 'ISC_preferred_agency' if best < 99 else 'no_preferred_agency'
        if direct:
            methods = [report for report in pool if report[1] == 'NEIC' and report[2].lower() in METHODS]
            if len({report[2].lower() for report in methods}) > 1:
                best = min(METHODS[report[2].lower()] for report in methods)
                pool = [report for report in pool if report not in methods or METHODS[report[2].lower()] == best]
                rule += '+USGS_NEIC_teleseismic_method_order'
            if len({report[2].lower() for report in pool}) > 1 and len({(report[1], report[2], report[4]) for report in pool}) > 1:
                reason_set.add('Mw_method_priority_not_documented_for_remaining_pool')
        else:
            def priority(report: tuple) -> int:
                kind = report[2]
                key = kind if kind.lower() == 'mb' else kind.lower()
                return {'mb': 0, 'ms': 1, 'ml': 2}.get(key, 3)
            best = min(map(priority, pool))
            pool = [report for report in pool if priority(report) == best]
            rule += '+ISC_type_mb_ms_ml' if best < 3 else '+unranked_alternative_type'
            if best == 3 and len({report[2] for report in pool}) > 1:
                reason_set.add('multiple_unranked_magnitude_types')
        greatest = max(report[4] for report in pool)
        top = [report for report in pool if report[4] == greatest]
        rule += '+largest_reported_value'
        if len(top) > 1:
            rule += '+first_source_slot_for_equal_value'
            reason_set.add('equal_value_multiple_reports')
        return min(top, key=lambda report: report[0]), rule, reason_set
    selected, rule, reasons = choose(candidates, origin_author)
    if rule.startswith('prime_author_proxy') and len(candidates) > 1:
        alternative, _, _ = choose(candidates, '')
        if (selected[1], selected[2], selected[4]) != (alternative[1], alternative[2], alternative[4]):
            reasons.add('choice_changes_without_prime_author_proxy')
    if len(candidates) > 1 and any(re.search(r'[;,/]', report[1]) for report in candidates):
        reasons.add('compound_author_not_resolved')
    if not direct and any(report[2].lower() in {'mw(mb)', 'mw(mb', 'mwmwp'} for report in reports):
        reasons.add('ambiguous_composite_Mw_label')
    if not selected[1] or not selected[2]:
        reasons.add('selected_report_metadata_incomplete')
    prefix = 'supervisor_direct_Mw_first' if direct else 'no_direct_Mw'
    return {'selected_magnitude': selected[3], 'selected_magnitude_type': selected[2], 'selected_magnitude_author': selected[1],
            'selected_report_index': selected[0], 'magnitude_candidate_count': len(reports), 'direct_mw_candidate_count': len(direct),
            'magnitude_selection_rule': prefix + '+' + rule, 'magnitude_selection_review_flag': bool(reasons),
            'magnitude_selection_note': ';'.join(sorted(reasons))}
