"""Cross-file checks for GTFS-JP specific fields and files."""

from __future__ import annotations

from collections.abc import Iterator

from ..feed import Feed
from ..findings import Finding

#: Rough bounding box of Japan, including remote islands (南鳥島, 与那国島, 沖ノ鳥島).
JAPAN_LAT = (20.0, 46.0)
JAPAN_LON = (122.0, 154.0)


def attributions(feed: Feed) -> Iterator[Finding]:
    for line, row in feed["attributions"].with_lines():
        if not any(row.get(c) == "1" for c in ("is_producer", "is_operator", "is_authority")):
            yield Finding(
                "attribution-role",
                "error",
                "one of is_producer, is_operator, is_authority must be 1",
                "is_producer・is_operator・is_authority のいずれかを 1 にします",
                file="attributions.txt",
                line=line,
                spec="参考3",
            )


def stop_coordinates(feed: Feed) -> Iterator[Finding]:
    for line, row in feed["stops"].with_lines():
        try:
            lat, lon = float(row.get("stop_lat", "")), float(row.get("stop_lon", ""))
        except ValueError:
            continue
        in_lat = JAPAN_LAT[0] <= lat <= JAPAN_LAT[1]
        in_lon = JAPAN_LON[0] <= lon <= JAPAN_LON[1]
        if in_lat and in_lon:
            continue
        swapped = JAPAN_LAT[0] <= lon <= JAPAN_LAT[1] and JAPAN_LON[0] <= lat <= JAPAN_LON[1]
        yield Finding(
            "stop-outside-japan",
            "warning",
            f"stop {row.get('stop_id')} ({lat}, {lon}) is outside Japan"
            + ("; stop_lat and stop_lon look swapped" if swapped else ""),
            f"停留所 {row.get('stop_id')}（{lat}, {lon}）が日本の範囲外です"
            + ("。緯度と経度が逆になっている可能性があります" if swapped else ""),
            file="stops.txt",
            line=line,
            field="stop_lat",
        )


def fare_rules(feed: Feed) -> Iterator[Finding]:
    fares = {r.get("fare_id", "") for r in feed["fare_attributes"]}
    routes = {r.get("route_id", "") for r in feed["routes"]}
    zones = {r.get("zone_id", "") for r in feed["stops"]} - {""}
    for line, row in feed["fare_rules"].with_lines():
        problems = []
        if row.get("fare_id", "") not in fares:
            problems.append(("fare_id", row.get("fare_id", ""), "fare_attributes.txt"))
        if row.get("route_id") and row["route_id"] not in routes:
            problems.append(("route_id", row["route_id"], "routes.txt"))
        for col in ("origin_id", "destination_id", "contains_id"):
            if row.get(col) and zones and row[col] not in zones:
                problems.append((col, row[col], "stops.txt zone_id"))
        for col, value, target in problems:
            yield Finding(
                "fare-rule-reference",
                "error",
                f"{col} {value!r} is not defined in {target}",
                f"{col}「{value}」が {target} にありません",
                file="fare_rules.txt",
                line=line,
                field=col,
            )


_NETWORK = (("routes", "network_id"), ("networks", "network_id"))

#: Fares V2 foreign keys (GTFS Schedule reference, which GTFS-JP v4 adopts for its
#: 任意 Fares V2 files): ``(file, field, targets)`` where each target is ``(file, field)``
#: and a value must exist in at least one of them.
FARES_V2_REFERENCES: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    ("fare_products", "rider_category_id", (("rider_categories", "rider_category_id"),)),
    ("fare_products", "fare_media_id", (("fare_media", "fare_media_id"),)),
    ("fare_leg_rules", "fare_product_id", (("fare_products", "fare_product_id"),)),
    ("fare_leg_rules", "network_id", _NETWORK),
    ("fare_leg_rules", "from_area_id", (("areas", "area_id"),)),
    ("fare_leg_rules", "to_area_id", (("areas", "area_id"),)),
    ("fare_leg_rules", "from_timeframe_group_id", (("timeframes", "timeframe_group_id"),)),
    ("fare_leg_rules", "to_timeframe_group_id", (("timeframes", "timeframe_group_id"),)),
    ("fare_leg_join_rules", "from_network_id", _NETWORK),
    ("fare_leg_join_rules", "to_network_id", _NETWORK),
    ("fare_leg_join_rules", "from_stop_id", (("stops", "stop_id"),)),
    ("fare_leg_join_rules", "to_stop_id", (("stops", "stop_id"),)),
    ("fare_transfer_rules", "from_leg_group_id", (("fare_leg_rules", "leg_group_id"),)),
    ("fare_transfer_rules", "to_leg_group_id", (("fare_leg_rules", "leg_group_id"),)),
    ("fare_transfer_rules", "fare_product_id", (("fare_products", "fare_product_id"),)),
    ("timeframes", "service_id", (("calendar", "service_id"), ("calendar_dates", "service_id"))),
    ("stop_areas", "area_id", (("areas", "area_id"),)),
    ("stop_areas", "stop_id", (("stops", "stop_id"),)),
    ("route_networks", "network_id", (("networks", "network_id"),)),
    ("route_networks", "route_id", (("routes", "route_id"),)),
)


def fares_v2(feed: Feed) -> Iterator[Finding]:
    """Minimal Fares V2 referential checks: every ID points at a row that exists.

    Only runs on the Fares V2 files that are present, and does not check how the
    rules match legs (use the MobilityData validator for that).
    """
    known: dict[tuple[str, str], set[str]] = {}

    def values_of(name: str, field: str) -> set[str]:
        if (name, field) not in known:
            known[name, field] = {r.get(field, "") for r in feed[name]} - {""}
        return known[name, field]

    for name, field, targets in FARES_V2_REFERENCES:
        if not feed.has(name):
            continue
        where = " or ".join(f"{t}.txt {f}" for t, f in targets)
        if len(targets) == 1:
            where_ja = f"{targets[0][0]}.txt の {targets[0][1]} に"
        else:
            where_ja = " ".join(f"{t}.txt の {f} にも" for t, f in targets)
        for line, row in feed[name].with_lines():
            value = row.get(field, "")
            if not value or any(value in values_of(t, f) for t, f in targets):
                continue
            yield Finding(
                "fares-v2-reference",
                "error",
                f"{field} {value!r} is not defined in {where}",
                f"{field}「{value}」が {where_ja}ありません",
                file=f"{name}.txt",
                line=line,
                field=field,
                spec="Fares V2",
            )


def frequencies(feed: Feed) -> Iterator[Finding]:
    """frequencies.trip_id must exist in trips.txt (only when the file is present)."""
    if not feed.has("frequencies"):
        return
    trips = {r.get("trip_id", "") for r in feed["trips"]} - {""}
    for line, row in feed["frequencies"].with_lines():
        trip_id = row.get("trip_id", "")
        if trip_id and trip_id in trips:
            continue
        yield Finding(
            "frequency-unknown-trip",
            "error",
            f"trip_id {trip_id!r} is not defined in trips.txt",
            f"trip_id「{trip_id}」が trips.txt にありません",
            file="frequencies.txt",
            line=line,
            field="trip_id",
        )


def trip_symbols(feed: Feed) -> Iterator[Finding]:
    seen: set[str] = set()
    for line, row in feed["trips"].with_lines():
        sym = row.get("jp_trip_desc_symbol", "")
        if sym and not row.get("jp_trip_desc") and sym not in seen:
            seen.add(sym)
            yield Finding(
                "trip-symbol-without-desc",
                "warning",
                f"jp_trip_desc_symbol {sym!r} has no jp_trip_desc to explain it",
                f"jp_trip_desc_symbol「{sym}」の説明（jp_trip_desc）がありません",
                file="trips.txt",
                line=line,
                field="jp_trip_desc",
                spec="trips.txt",
            )
