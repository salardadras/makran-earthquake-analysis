#!/usr/bin/env python3
"""Audit the local ISC-style CSV without choosing a preferred magnitude.

Usage: python scripts/audit_catalog.py [--workspace PATH]
Uses only the Python standard library. Does not overwrite inputs or outputs.
"""

import argparse
import csv
import hashlib
import re
import sys
from collections import Counter
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path

RAW_HEADER = (
    "EVENTID", "TYPE", "AUTHOR", "DATE", "TIME", "LAT", "LON", "DEPTH",
    "DEPFIX", "AUTHOR", "TYPE", "MAG",
)
EVENT_FIELDS = (
    "event_id", "event_type", "origin_author", "origin_date", "origin_time",
    "latitude", "longitude", "depth_km", "depfix",
)
REPORT_FIELDS = ("magnitude_author", "magnitude_type", "magnitude")
EVENT_HEADER = ("source_line", *EVENT_FIELDS, "magnitude_slots", "trailing_empty_field")
REPORT_HEADER = ("source_line", "event_id", "report_index", *REPORT_FIELDS)
UNPARSED_HEADER = ("source_line", "reason", "raw_record")
INPUT = Path("input/Makran_Earthquakes.csv")
EVENT_OUTPUT = Path("outputs/events_normalized.csv")
MAGNITUDE_OUTPUT = Path("outputs/magnitude_reports.csv")
UNPARSED_OUTPUT = Path("outputs/unparsed_rows.csv")
AUDIT_OUTPUT = Path("reports/catalog_audit.md")
NUMBER_PATTERN = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?")
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
TIME_PATTERN = re.compile(r"[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?")


def fingerprint(path):
    """Return the exact input size and SHA-256, without changing the file."""
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def split_record(row):
    if len(row) < len(EVENT_FIELDS):
        raise ValueError("fewer than 9 event fields")
    event = tuple(value.strip() for value in row[:len(EVENT_FIELDS)])
    tail = row[len(EVENT_FIELDS):]
    remainder = len(tail) % len(REPORT_FIELDS)
    trailing_empty = remainder == 1 and tail[-1] == ""
    if remainder and not trailing_empty:
        raise ValueError("magnitude fields do not form complete triples")
    if trailing_empty:
        tail = tail[:-1]
    groups = [tuple(value.strip() for value in tail[i:i + 3]) for i in range(0, len(tail), 3)]
    return event, groups, trailing_empty


def read_catalog(path):
    # This export is one record per physical line. Independent reads quarantine a
    # syntax error without letting it swallow the following records.
    with path.open(encoding="utf-8-sig", newline="") as source:
        header = next(csv.reader([source.readline()], strict=True), [])
        if tuple(field.strip() for field in header) != RAW_HEADER:
            raise ValueError(f"unexpected CSV header: {header!r}; no outputs written")
        events, reports, unparsed = [], [], []
        widths, report_counts = Counter(), Counter()
        missing_slots = Counter()
        empty_slots = partial_slots = trailing_empty_lines = 0
        for number, raw in enumerate(source, start=2):
            try:
                record = next(csv.reader([raw], strict=True))
                widths[len(record)] += 1
                event, slots, trailing_empty = split_record(record)
            except (csv.Error, ValueError) as error:
                unparsed.append((number, str(error), raw))
                continue
            events.append((number, *event, len(slots), int(trailing_empty)))
            trailing_empty_lines += trailing_empty
            count = 0
            for index, group in enumerate(slots, start=1):
                missing_slots.update(field for field, value in zip(REPORT_FIELDS, group) if not value)
                if not any(group):
                    empty_slots += 1
                    continue
                partial_slots += not all(group)
                reports.append((number, event[0], index, *group))
                count += 1
            report_counts[count] += 1
    return events, reports, unparsed, widths, report_counts, missing_slots, empty_slots, partial_slots, trailing_empty_lines


def number_or_none(value):
    return Decimal(value) if NUMBER_PATTERN.fullmatch(value) else None


def date_or_none(value):
    if DATE_PATTERN.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    return None


def valid_time(value):
    if TIME_PATTERN.fullmatch(value):
        try:
            time.fromisoformat(value)
            return True
        except ValueError:
            pass
    return False


def summarize(events, reports):
    ids, missing_events, invalid, event_types, origin_authors = (Counter() for _ in range(5))
    depth_flags, depth_values, outside_sides = Counter(), Counter(), Counter()
    dates, latitudes, longitudes, depths = [], [], [], []
    outside = unknown_location = 0
    outside_examples = []
    for line, *fields, _slots, _extra in events:
        event_id, kind, agency, day, clock, lat_text, lon_text, depth_text, depfix = fields
        missing_events.update(field for field, value in zip(EVENT_FIELDS, fields) if not value)
        if event_id:
            ids[event_id] += 1
        event_types[kind] += 1
        origin_authors[agency] += 1
        parsed_day = date_or_none(day)
        if parsed_day is not None:
            dates.append(parsed_day)
        elif day:
            invalid["origin_date"] += 1
        if clock and not valid_time(clock):
            invalid["origin_time"] += 1
        latitude, longitude, depth = map(number_or_none, (lat_text, lon_text, depth_text))
        for name, raw, value, values in (
            ("latitude", lat_text, latitude, latitudes),
            ("longitude", lon_text, longitude, longitudes),
            ("depth_km", depth_text, depth, depths),
        ):
            if value is not None:
                values.append(value)
            elif raw:
                invalid[name] += 1
        valid_latitude = latitude is not None and -90 <= latitude <= 90
        valid_longitude = longitude is not None and -180 <= longitude <= 180
        invalid["latitude_outside_physical_range"] += latitude is not None and not valid_latitude
        invalid["longitude_outside_physical_range"] += longitude is not None and not valid_longitude
        invalid["negative_depth"] += depth is not None and depth < 0
        if valid_latitude and valid_longitude:
            sides = []
            if latitude < 23:
                sides.append("latitude < 23")
            if latitude > 29:
                sides.append("latitude > 29")
            if longitude < 56:
                sides.append("longitude < 56")
            if longitude > 66:
                sides.append("longitude > 66")
            if sides:
                outside += 1
                outside_sides.update(sides)
                if len(outside_examples) < 5:
                    outside_examples.append((line, event_id, lat_text, lon_text))
        else:
            unknown_location += 1
        depth_class = "missing" if not depth_text else "invalid" if depth is None else "zero" if depth == 0 else "nonzero"
        depth_flags[(depfix, depth_class)] += 1
        if depth is not None:
            depth_values[depth] += 1
    missing_reports, magnitude_types, magnitude_authors = Counter(), Counter(), Counter()
    for _line, _id, _index, author, kind, value in reports:
        missing_reports.update(field for field, entry in zip(REPORT_FIELDS, (author, kind, value)) if not entry)
        magnitude_types[kind] += 1
        magnitude_authors[author] += 1
        if value and number_or_none(value) is None:
            invalid["magnitude"] += 1
    return {
        "ids": ids, "missing_events": missing_events, "missing_reports": missing_reports,
        "invalid": invalid, "event_types": event_types, "origin_authors": origin_authors,
        "depth_flags": depth_flags, "depth_values": depth_values, "outside_sides": outside_sides,
        "outside": outside, "location_unknown": unknown_location, "outside_examples": outside_examples,
        "dates": dates, "latitudes": latitudes, "longitudes": longitudes, "depths": depths,
        "magnitude_types": magnitude_types, "magnitude_authors": magnitude_authors,
    }


def table(lines, header, rows):
    def cells(values):
        return "| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in values) + " |"

    lines.append(cells(header))
    lines.append(cells(["---"] * len(header)))
    lines.extend(cells(row) for row in rows)
    lines.append("")


def label(value):
    return f"`{value}`" if value else "(خالی)"


def counts_table(lines, counter, key_name):
    table(lines, (key_name, "تعداد"), ((label(key), n) for key, n in sorted(counter.items(), key=lambda x: (-x[1], x[0]))))


def bounds(values):
    return (min(values), max(values)) if values else ("—", "—")


def build_report(size, digest, data, stats):
    events, reports, unparsed, widths, report_counts, missing_slots, empty_slots, partial_slots, trailing_lines = data
    rows = len(events) + len(unparsed)
    repeated = [n for n in stats["ids"].values() if n > 1]
    multiple = sum(n for count, n in report_counts.items() if count > 1)
    lines = [
        "# ممیزی کاتالوگ خام مکران",
        "",
        f"- ورودی: `{INPUT.as_posix()}` ({size:,} بایت).",
        f"- SHA-256 پیش و پس از خواندن و محاسبه: `{digest}` (یکسان).",
        f"- زمان ثبت ممیزی (UTC): `{datetime.now(timezone.utc).isoformat(timespec='seconds')}`؛ Python `{sys.version.split()[0]}`؛ فقط کتابخانهٔ استاندارد.",
        "- سند پروژه ISC Bulletin را منبع پیشنهادی معرفی می‌کند. تاریخ دریافت، پارامترهای پرس‌وجو، وضعیت بازبینی نسخه و منطقهٔ زمانی داده از ورودی‌ها احراز نشده است. داده‌ای دانلود نشد.",
        "",
        "## شمارش و تطبیق",
        "",
    ]
    table(lines, ("شاخص", "تعداد"), (
        ("کل خطوط فیزیکی (با سرستون)", rows + 1), ("سطرهای داده (بدون سرستون)", rows),
        ("رخدادهای استخراج‌شده (یک سطر برای هر رکورد قابل‌پردازش)", len(events)),
        ("سطرهای غیرقابل‌پردازش از نظر ساختاری", len(unparsed)),
        ("شناسه‌های متمایز غیرخالی (شامل موارد تکرارشده)", len(stats["ids"])),
        ("شناسه‌هایی که دقیقاً یک بار آمده‌اند", sum(n == 1 for n in stats["ids"].values())),
        ("شناسه‌هایی که بیش از یک بار آمده‌اند", len(repeated)),
        ("همهٔ سطرهای مربوط به شناسه‌های تکرارشده", sum(repeated)),
        ("تکرار اضافه پس از اولین وقوع شناسه", sum(n - 1 for n in repeated)),
        ("گزارش‌های بزرگای استخراج‌شده", len(reports)),
        ("رخدادهای بدون گزارش بزرگا", report_counts[0]),
        ("رخدادهای دارای دقیقاً یک گزارش بزرگا", report_counts[1]),
        ("رخدادهای دارای بیش از یک گزارش بزرگا", multiple),
        ("رخدادهای دارای دست‌کم یک گزارش بزرگا", report_counts[1] + multiple),
        ("بیشترین تعداد گزارش در یک رخداد", max(report_counts.keys(), default=0)),
        ("سه‌تایی‌های کاملاً خالی (نبود گزارش)", empty_slots),
        ("سه‌تایی‌های نیمه‌پر که به‌عنوان گزارش حفظ شده‌اند", partial_slots),
        ("سطرهای پذیرفته‌شده با یک فیلد خالیِ انتهایی", trailing_lines),
    ))
    lines.extend([
        "**روش تفسیر CSV:** `csv.reader(..., strict=True)`، `UTF-8` و یک رکورد در هر خط فیزیکی. ۹ فیلد ثابت رخداد دنبال‌شده با سه‌تایی‌های (گزارشگر، نوع، مقدار)؛ یک فیلد اضافی فقط در صورت خالی‌بودن در انتهای سطر پذیرفته می‌شود. فاصله‌های حاشیه‌ای فیلدها زدوده شده‌اند، اما مقدار، املای نوع بزرگا، ترتیب و حتی گزارش ناقص حفظ می‌شود. سه‌تایی کاملاً خالی گزارش نیست.",
        "",
        "`source_line` (شمارهٔ خط اولیه از ۱ با احتساب سرستون) کلید سطر رخداد و رابط هر گزارش با آن است؛ `report_index` شمارهٔ جایگاه سه‌تایی از ۱ در همان سطر است. در جدول رخداد `magnitude_slots` تعداد همهٔ سه‌تایی‌ها (با احتساب خالی) و `trailing_empty_field` پرچم جداکنندهٔ انتهایی است. اگر دادهٔ یک سطر از نظر ساختار قابل تفسیر نباشد، متن کامل آن در خروجی مشروط `unparsed_rows.csv` حفظ می‌شود. ایرادهای محتواییِ رکوردهای قابل‌پردازش حذف نشده‌اند.",
        "",
        "### فراوانی عرض رکورد خام",
        "",
    ])
    table(lines, ("تعداد فیلد در سطر خام", "تعداد سطر"), sorted(widths.items()))
    if unparsed:
        lines.extend(["### دلیل سطرهای غیرقابل‌پردازش", ""])
        counts_table(lines, Counter(reason for _, reason, _ in unparsed), "دلیل")
    lines.extend(["## مقادیر گمشده و کنترل محتوایی", "", "خالی یعنی رشتهٔ تهی پس از حذف فاصله‌های حاشیه‌ای. `DEPFIX` خالی به `FALSE` تبدیل نشده است و عمق صفر گمشده محسوب نشده است.", ""])
    table(lines, ("فیلد رخداد", f"گمشده از {len(events)} رخداد"), ((f"`{name}`", stats["missing_events"][name]) for name in EVENT_FIELDS))
    table(lines, ("فیلد بزرگا", f"گمشده از {len(reports)} گزارش", f"گمشده در کل {len(reports) + empty_slots} سه‌تایی خام"), (
        (f"`{name}`", stats["missing_reports"][name], missing_slots[name]) for name in REPORT_FIELDS
    ))
    checks = ("origin_date", "origin_time", "latitude", "longitude", "depth_km", "magnitude", "latitude_outside_physical_range", "longitude_outside_physical_range", "negative_depth")
    table(lines, ("کنترل (خالی‌ها جدا شمرده شده‌اند)", "تعداد نامعتبر یا پرچم‌خورده"), ((f"`{name}`", stats["invalid"][name]) for name in checks))
    lines.extend(["کنترل عددی فقط خوانایی مقدار را می‌سنجد؛ عمق منفی، خارج بودن مختصات از دامنهٔ فیزیکی، یا برچسب بزرگای غیرمعمول نشانهٔ بررسی‌اند، نه معیار حذف.", "", "## دامنهٔ زمانی و مکانی و وضعیت عمق", ""])
    table(lines, ("متغیر", "کمینه", "بیشینه"), (
        ("تاریخ معتبر در کل کاتالوگ", *bounds(stats["dates"])),
        ("عرض جغرافیایی (درجه شمالی)", *bounds(stats["latitudes"])),
        ("طول جغرافیایی (درجه شرقی)", *bounds(stats["longitudes"])),
        ("عمق (کیلومتر)", *bounds(stats["depths"])),
    ))
    inside = len(events) - stats["outside"] - stats["location_unknown"]
    table(lines, ("مستطیل `23 ≤ LAT ≤ 29` و `56 ≤ LON ≤ 66`", "تعداد رخداد"), (
        ("داخل (شامل مرزها)", inside), ("خارج (هر رکورد یک‌بار)", stats["outside"]),
        ("نامشخص (مختصات خالی یا نامعتبر)", stats["location_unknown"]),
        *((f"`{side}` (ممکن است با ردیف دیگر هم‌پوشانی داشته باشد)", stats["outside_sides"][side]) for side in ("latitude < 23", "latitude > 29", "longitude < 56", "longitude > 66")),
    ))
    if stats["outside_examples"]:
        lines.extend(["نمونه‌های خارج از مستطیل (به ترتیب سطر):", ""])
        table(lines, ("خط CSV", "شناسه", "عرض", "طول"), stats["outside_examples"])
    flags = sorted({flag for flag, _ in stats["depth_flags"]})
    depth_classes = ("zero", "nonzero", "missing", "invalid")
    by_flag = [(label(flag), *(stats["depth_flags"][flag, key] for key in depth_classes), sum(stats["depth_flags"][flag, key] for key in depth_classes)) for flag in flags]
    depth_totals = [sum(stats["depth_flags"][flag, key] for flag in flags) for key in depth_classes]
    table(lines, ("DEPFIX خام", "عمق صفر", "عمق غیرصفر", "عمق خالی", "عمق نامعتبر", "جمع"), (*by_flag, ("جمع", *depth_totals, sum(depth_totals))))
    lines.extend(["ده عمق عددی پرتکرار (کیلومتر):", ""])
    table(lines, ("عمق", "تعداد"), sorted(stats["depth_values"].items(), key=lambda x: (-x[1], x[0]))[:10])
    lines.extend(["## توزیع گزارش‌ها و رخدادها", "", "بزرگاها و کدهای خام ادغام یا اصلاح نشده‌اند؛ مثلاً `ML` و `ml` جدا می‌مانند. وجود برچسبی مانند `Mw(mB` در منبع به‌عنوان گزارش ناقص از نظر ساختار CSV تفسیر نشده است؛ معنای برچسب باید از منبع بررسی شود.", "", "### تعداد گزارش به‌ازای رخداد", ""])
    table(lines, ("گزارش در هر رخداد", "تعداد رخداد"), sorted(report_counts.items()))
    for title, key, column in (
        ("نوع بزرگا", "magnitude_types", "نوع خام"),
        ("گزارشگر بزرگا", "magnitude_authors", "گزارشگر"),
        ("نوع رخداد (بدون تفسیر کدها)", "event_types", "کد خام"),
        ("گزارشگر اطلاعات اصلی رخداد", "origin_authors", "گزارشگر رخداد"),
    ):
        lines.extend([f"### {title}", ""])
        counts_table(lines, stats[key], column)
    lines.extend([
        "## نتیجهٔ ممیزی",
        "",
        "این خروجی‌ها نسخهٔ تفکیک‌شدهٔ داده‌اند، نه کاتالوگ همگن یا پالایش‌شده. هیچ بزرگی نماینده‌ای انتخاب نشده، هیچ رخدادی بر اساس موقعیت، نوع، فقدان بزرگا یا وضعیت عمق کنار گذاشته نشده و هیچ تحلیل کامل‌بودن، گوتنبرگ–ریشتر یا خوشه‌بندی انجام نشده است.",
        "",
    ])
    return "\n".join(lines)


def write_csv(path, header, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parents[1])
    root = parser.parse_args().workspace.resolve()
    planned = (EVENT_OUTPUT, MAGNITUDE_OUTPUT, UNPARSED_OUTPUT, AUDIT_OUTPUT)
    existing = [item.as_posix() for item in planned if (root / item).exists()]
    if existing:
        parser.error("refusing to overwrite existing output(s): " + ", ".join(existing))
    source = root / INPUT
    size, digest = fingerprint(source)
    data = read_catalog(source)
    events, reports, unparsed, _widths, counts, _missing_slots, empty_slots, _partial, _trailing = data
    stats = summarize(events, reports)
    if (sum(counts.values()) != len(events)
            or sum(number * frequency for number, frequency in counts.items()) != len(reports)
            or sum(row[-2] for row in events) != len(reports) + empty_slots):
        raise RuntimeError("reconciliation totals do not match; no outputs written")
    if fingerprint(source) != (size, digest):
        raise RuntimeError("source changed during audit; no outputs written")
    report_text = build_report(size, digest, data, stats)
    for directory in ("outputs", "reports"):
        (root / directory).mkdir(parents=True, exist_ok=True)
    write_csv(root / EVENT_OUTPUT, EVENT_HEADER, events)
    write_csv(root / MAGNITUDE_OUTPUT, REPORT_HEADER, reports)
    if unparsed:
        write_csv(root / UNPARSED_OUTPUT, UNPARSED_HEADER, unparsed)
    with (root / AUDIT_OUTPUT).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(report_text)
    print(f"data_rows={len(events) + len(unparsed)} events={len(events)} "
          f"distinct_nonblank_ids={len(stats['ids'])} reports={len(reports)} "
          f"unparsed={len(unparsed)} out_of_rectangle={stats['outside']}")
    print(f"date_range={bounds(stats['dates'])} input_sha256={digest}")


if __name__ == "__main__":
    main()
