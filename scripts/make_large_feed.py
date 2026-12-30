#!/usr/bin/env python3
"""Write a deterministic synthetic GTFS-JP feed with many stop_times.

Stdlib only. The same ``--seed`` and size flags always produce the same files.
Everything is fictional (見本市 / Mihon City). Default size is at least
100_000 stop_times, for benchmarks; tests pass a smaller ``--stop-times``.

    python scripts/make_large_feed.py --out /tmp/large-feed
    python scripts/make_large_feed.py --out /tmp/small --stop-times 200 --seed 1
"""

from __future__ import annotations

import argparse
import csv
import random
from collections.abc import Iterable, Sequence
from pathlib import Path

# Made-up 13-digit id with a valid 法人番号 check digit (same family as the test fixture).
AGENCY_ID = "5000020999990"
FEED_START = "20261001"
FEED_END = "20270331"
# Weekday national holidays in the feed period, including the 2027-03-22 振替休日.
WEEKDAY_HOLIDAYS = (
    "20261012",
    "20261103",
    "20261123",
    "20270101",
    "20270111",
    "20270211",
    "20270223",
    "20270322",
)
DEFAULT_STOP_TIMES = 100_000
DEFAULT_SEED = 1
# Grid origin inside Japan's bounding box.
ORIGIN_LAT = 36.1000
ORIGIN_LON = 138.2500

_KANA_DIGITS = ("ぜろ", "いち", "に", "さん", "よん", "ご", "ろく", "なな", "はち", "きゅう")


def kana_int(n: int, width: int) -> str:
    """Spell a non-negative integer in hiragana digits, zero-padded to ``width``."""
    digits = f"{n:0{width}d}"
    return "".join(_KANA_DIGITS[int(c)] for c in digits)


def plan_size(stop_times: int) -> tuple[int, int, int, int]:
    """``(n_stops, n_routes, stops_per_trip, n_trips)`` that yields at least ``stop_times`` rows."""
    if stop_times < 1:
        raise ValueError("stop_times must be at least 1")
    stops_per_trip = 20 if stop_times >= 1_000 else 5
    n_trips = (stop_times + stops_per_trip - 1) // stops_per_trip
    n_routes = max(2, min(40, max(2, n_trips // 10)))
    n_stops = max(stops_per_trip, min(400, max(stops_per_trip, n_trips)))
    return n_stops, n_routes, stops_per_trip, n_trips


def _write_csv(path: Path, header: Sequence[str], rows: Iterable[Sequence[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def _hhmmss(total_minutes: int) -> str:
    return f"{total_minutes // 60:02d}:{total_minutes % 60:02d}:00"


def write_feed(
    out: Path,
    *,
    seed: int = DEFAULT_SEED,
    stop_times: int = DEFAULT_STOP_TIMES,
) -> dict[str, int]:
    """Write a GTFS-JP directory feed to ``out``. Returns row counts."""
    n_stops, n_routes, stops_per_trip, n_trips = plan_size(stop_times)
    rng = random.Random(seed)
    out.mkdir(parents=True, exist_ok=True)

    _write_csv(
        out / "feed_info.txt",
        [
            "feed_publisher_name",
            "feed_publisher_url",
            "feed_lang",
            "feed_start_date",
            "feed_end_date",
            "feed_version",
            "feed_contact_email",
            "feed_contact_url",
        ],
        [
            [
                "見本市",
                "https://example.jp/mihon/bus",
                "ja",
                FEED_START,
                FEED_END,
                "20261001_0001",
                "bus@example.jp",
                "https://example.jp/mihon/bus",
            ]
        ],
    )
    _write_csv(
        out / "agency.txt",
        [
            "agency_id",
            "agency_name",
            "agency_url",
            "agency_timezone",
            "agency_lang",
            "agency_phone",
            "agency_fare_url",
            "agency_email",
        ],
        [
            [
                AGENCY_ID,
                "見本市コミュニティバス",
                "https://example.jp/mihon/bus",
                "Asia/Tokyo",
                "ja",
                "000-000-0000",
                "https://example.jp/mihon/bus/fare",
                "bus@example.jp",
            ]
        ],
    )
    _write_csv(
        out / "attributions.txt",
        [
            "attribution_id",
            "organization_name",
            "is_producer",
            "is_operator",
            "is_authority",
            "attribution_url",
            "attribution_email",
            "attribution_phone",
        ],
        [
            [
                "A1",
                "見本市",
                "1",
                "1",
                "1",
                "https://example.jp/mihon/bus",
                "bus@example.jp",
                "000-000-0000",
            ]
        ],
    )

    stops: list[list[str]] = []
    stop_ids: list[str] = []
    stop_names: list[str] = []
    name_width = max(4, len(str(n_stops)))
    cols = max(1, int(n_stops**0.5))
    for i in range(n_stops):
        sid = f"S{i + 1:04d}"
        name = f"停留所{i + 1:0{name_width}d}"
        lat = ORIGIN_LAT + (i // cols) * 0.002 + rng.random() * 0.0003
        lon = ORIGIN_LON + (i % cols) * 0.002 + rng.random() * 0.0003
        stops.append([sid, name, f"{lat:.6f}", f"{lon:.6f}", "0"])
        stop_ids.append(sid)
        stop_names.append(name)
    _write_csv(
        out / "stops.txt",
        ["stop_id", "stop_name", "stop_lat", "stop_lon", "location_type"],
        stops,
    )

    routes: list[list[str]] = []
    route_long_names: list[str] = []
    for r in range(n_routes):
        rid = f"R{r + 1:02d}"
        long_name = f"系統{r + 1:02d}"
        routes.append([rid, AGENCY_ID, str(r + 1), long_name, "3", "1E6FB8", "FFFFFF"])
        route_long_names.append(long_name)
    _write_csv(
        out / "routes.txt",
        [
            "route_id",
            "agency_id",
            "route_short_name",
            "route_long_name",
            "route_type",
            "route_color",
            "route_text_color",
        ],
        routes,
    )

    _write_csv(
        out / "calendar.txt",
        [
            "service_id",
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
            "start_date",
            "end_date",
        ],
        [
            ["WD", "1", "1", "1", "1", "1", "0", "0", FEED_START, FEED_END],
            ["SA", "0", "0", "0", "0", "0", "1", "0", FEED_START, FEED_END],
            ["SU", "0", "0", "0", "0", "0", "0", "1", FEED_START, FEED_END],
        ],
    )
    holiday_rows = [row for d in WEEKDAY_HOLIDAYS for row in (["WD", d, "2"], ["SU", d, "1"])]
    _write_csv(
        out / "calendar_dates.txt",
        ["service_id", "date", "exception_type"],
        holiday_rows,
    )

    # Split trips across weekday / Saturday / Sunday so a stop timetable has three columns.
    n_wd = max(1, int(n_trips * 0.70))
    n_sa = max(1, int(n_trips * 0.20)) if n_trips >= 3 else 0
    n_su = n_trips - n_wd - n_sa
    if n_su < 0:
        n_wd += n_su
        n_su = 0
    service_plan = [("WD", n_wd), ("SA", n_sa), ("SU", n_su)]

    trips: list[list[str]] = []
    headsigns: list[str] = []
    trip_meta: list[tuple[str, list[str], int]] = []  # trip_id, stop ids, start minute
    trip_n = 0
    for service_id, count in service_plan:
        for j in range(count):
            trip_n += 1
            route_i = (trip_n - 1) % n_routes
            direction = (trip_n - 1) // n_routes % 2
            rid = f"R{route_i + 1:02d}"
            start_idx = (route_i * 7 + direction * 3) % n_stops
            step = 1 if direction == 0 else -1
            pattern = [stop_ids[(start_idx + step * k) % n_stops] for k in range(stops_per_trip)]
            headsign = stop_names[(start_idx + step * (stops_per_trip - 1)) % n_stops]
            trip_id = f"T{trip_n:06d}"
            # Spread departures from 06:00; keep the last arrival on the service day.
            start_minute = 6 * 60 + (j % 180)
            trips.append(
                [
                    rid,
                    service_id,
                    trip_id,
                    headsign,
                    str(direction),
                    f"P_{rid}_{direction}",
                ]
            )
            headsigns.append(headsign)
            trip_meta.append((trip_id, pattern, start_minute))

    _write_csv(
        out / "trips.txt",
        [
            "route_id",
            "service_id",
            "trip_id",
            "trip_headsign",
            "direction_id",
            "jp_pattern_id",
        ],
        trips,
    )

    n_stop_times = 0
    with (out / "stop_times.txt").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "trip_id",
                "arrival_time",
                "departure_time",
                "stop_id",
                "stop_sequence",
                "stop_headsign",
                "timepoint",
            ]
        )
        for trip_id, pattern, start_minute in trip_meta:
            headsign = stop_names[stop_ids.index(pattern[-1])]
            for seq, sid in enumerate(pattern, start=1):
                t = _hhmmss(start_minute + (seq - 1) * 2)
                w.writerow([trip_id, t, t, sid, str(seq), headsign, "1"])
                n_stop_times += 1

    _write_csv(
        out / "fare_attributes.txt",
        ["fare_id", "price", "currency_type", "payment_method", "transfers", "agency_id"],
        [["F200", "200", "JPY", "0", "0", AGENCY_ID]],
    )
    _write_csv(
        out / "fare_rules.txt",
        ["fare_id", "route_id"],
        [["F200", f"R{r + 1:02d}"] for r in range(n_routes)],
    )
    _write_csv(
        out / "transfers.txt",
        ["from_stop_id", "to_stop_id", "transfer_type", "min_transfer_time"],
        [],
    )
    stop_coord = {row[0]: (row[2], row[3]) for row in stops}
    shape_rows: list[list[str]] = []
    seen_shapes: set[str] = set()
    for _trip_id, pattern, _start in trip_meta:
        # One shape per distinct stop sequence is enough for the recommended file.
        shape_id = "SH_" + "_".join(pattern[:2] + pattern[-1:])
        if shape_id in seen_shapes:
            continue
        seen_shapes.add(shape_id)
        for seq, sid in enumerate(pattern, start=1):
            lat, lon = stop_coord[sid]
            shape_rows.append([shape_id, lat, lon, str(seq)])
    _write_csv(
        out / "shapes.txt",
        ["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"],
        shape_rows,
    )

    translations: list[list[str]] = [
        [
            "agency",
            "agency_name",
            "ja-Hrkt",
            "みほんしこみゅにてぃばす",
            AGENCY_ID,
            "",
            "",
        ],
        [
            "agency",
            "agency_name",
            "en",
            "Mihon City Community Bus",
            AGENCY_ID,
            "",
            "",
        ],
    ]
    for i, name in enumerate(stop_names, start=1):
        reading = "ていりゅうじょ" + kana_int(i, name_width)
        translations.append(["stops", "stop_name", "ja-Hrkt", reading, "", "", name])
        translations.append(["stops", "stop_name", "en", f"Stop {i:0{name_width}d}", "", "", name])
    for i, _long_name in enumerate(route_long_names, start=1):
        reading = "けいとう" + kana_int(i, 2)
        translations.append(["routes", "route_long_name", "ja-Hrkt", reading, f"R{i:02d}", "", ""])
        translations.append(
            ["routes", "route_short_name", "ja-Hrkt", kana_int(i, 2), f"R{i:02d}", "", ""]
        )
        translations.append(
            ["routes", "route_long_name", "en", f"Route {i:02d}", f"R{i:02d}", "", ""]
        )
    seen_headsigns: set[str] = set()
    for headsign in headsigns:
        if headsign in seen_headsigns:
            continue
        seen_headsigns.add(headsign)
        idx = stop_names.index(headsign) + 1
        reading = "ていりゅうじょ" + kana_int(idx, name_width)
        en = f"Stop {idx:0{name_width}d}"
        translations.append(["trips", "trip_headsign", "ja-Hrkt", reading, "", "", headsign])
        translations.append(["trips", "trip_headsign", "en", en, "", "", headsign])
        translations.append(["stop_times", "stop_headsign", "ja-Hrkt", reading, "", "", headsign])
        translations.append(["stop_times", "stop_headsign", "en", en, "", "", headsign])
    _write_csv(
        out / "translations.txt",
        [
            "table_name",
            "field_name",
            "language",
            "translation",
            "record_id",
            "record_sub_id",
            "field_value",
        ],
        translations,
    )

    return {
        "stops": n_stops,
        "routes": n_routes,
        "trips": len(trips),
        "stop_times": n_stop_times,
        "translations": len(translations),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    p.add_argument("--out", required=True, type=Path, help="output directory")
    p.add_argument("--seed", type=int, default=DEFAULT_SEED, help="RNG seed (default: 1)")
    p.add_argument(
        "--stop-times",
        type=int,
        default=DEFAULT_STOP_TIMES,
        help=f"minimum stop_times rows (default: {DEFAULT_STOP_TIMES})",
    )
    args = p.parse_args(argv)
    counts = write_feed(args.out, seed=args.seed, stop_times=args.stop_times)
    print(
        f"wrote {args.out}: {counts['stop_times']} stop_times, "
        f"{counts['trips']} trips, {counts['stops']} stops, {counts['routes']} routes"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
