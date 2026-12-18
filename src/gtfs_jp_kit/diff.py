"""Passenger-facing differences between two feed versions (ダイヤ改正).

This is deliberately narrow: it answers "what changes at this stop?" and
"which stops and routes appear or disappear?", the things a 改正のお知らせ
needs. Stops that moved by more than a set distance are included too.
For a full semantic diff of two feeds, see gtfs-semantic-diff.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .calendar import DAY_TYPES
from .feed import Feed
from .timetable import stop_timetable

Key = tuple[int, str, str]  # (seconds, route, headsign)
_EARTH_RADIUS_M = 6_371_000.0


@dataclass
class ColumnDiff:
    column: str
    added: list[Key] = field(default_factory=list)
    removed: list[Key] = field(default_factory=list)
    shifted: list[tuple[Key, Key]] = field(default_factory=list)
    before: int = 0
    after: int = 0

    @property
    def changed(self) -> bool:
        return bool(self.added or self.removed or self.shifted)

    def to_dict(self) -> dict[str, Any]:
        return {
            "column": self.column,
            "added": [_departure(k) for k in self.added],
            "removed": [_departure(k) for k in self.removed],
            "shifted": [{"from": _departure(a), "to": _departure(b)} for a, b in self.shifted],
            "before": self.before,
            "after": self.after,
            "changed": self.changed,
        }


def _hhmm(seconds: int) -> str:
    return f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}"


def _departure(key: Key) -> dict[str, Any]:
    seconds, route, headsign = key
    return {"seconds": seconds, "time": _hhmm(seconds), "route": route, "headsign": headsign}


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS84 points, in metres.

    Uses a mean Earth radius of 6371 km.

    >>> round(haversine_m(0.0, 0.0, 1.0, 0.0))
    111195
    >>> round(haversine_m(36.1, 138.25, 36.1, 138.25), 3)
    0.0
    """
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = p2 - p1
    dlon = math.radians(lon2 - lon1)
    h = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * _EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, h)))


def _lat_lon(row: dict[str, str]) -> tuple[float, float] | None:
    """``(lat, lon)`` or None when either coordinate is missing or invalid."""
    try:
        lat = float(row.get("stop_lat", ""))
        lon = float(row.get("stop_lon", ""))
    except ValueError:
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None
    return lat, lon


def diff_departures(old: list[Key], new: list[Key], column: str, window: int = 600) -> ColumnDiff:
    """Multiset difference, pairing removed/added departures of the same
    route and headsign that moved by at most ``window`` seconds.

    >>> d = diff_departures([(25200, "1", "駅"), (28800, "1", "駅")],
    ...                     [(25500, "1", "駅"), (28800, "1", "駅")], "平日")
    >>> d.shifted
    [((25200, '1', '駅'), (25500, '1', '駅'))]
    """
    a, b = Counter(old), Counter(new)
    removed = sorted((a - b).elements())
    added = sorted((b - a).elements())
    shifted: list[tuple[Key, Key]] = []
    for r in list(removed):
        candidates = [x for x in added if x[1:] == r[1:] and abs(x[0] - r[0]) <= window]
        if candidates:
            best = min(candidates, key=lambda x: abs(x[0] - r[0]))
            shifted.append((r, best))
            removed.remove(r)
            added.remove(best)
    return ColumnDiff(column, added, removed, shifted, before=len(old), after=len(new))


def stop_diff(
    old: Feed, new: Feed, stop: str, day_types: tuple[str, ...] = DAY_TYPES, lang: str = "en"
) -> list[ColumnDiff]:
    out = []
    a = stop_timetable(old, stop, day_types=day_types, lang=lang)
    b = stop_timetable(new, stop, day_types=day_types, lang=lang)
    for col in a.columns:
        ka = [(d.seconds, d.route_name, d.headsign) for d in a.departures[col]]
        kb = [(d.seconds, d.route_name, d.headsign) for d in b.departures.get(col, [])]
        out.append(diff_departures(ka, kb, col))
    return out


@dataclass
class MovedStop:
    """A stop present in both feeds whose coordinates moved."""

    stop_id: str
    stop_name: str
    distance_m: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "stop_id": self.stop_id,
            "stop_name": self.stop_name,
            "distance_m": self.distance_m,
        }


@dataclass
class FeedDiff:
    version: tuple[str, str]
    period: tuple[str, str]
    stops_added: list[str]
    stops_removed: list[str]
    stops_renamed: list[tuple[str, str, str]]
    stops_moved: list[MovedStop]
    routes_added: list[str]
    routes_removed: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": list(self.version),
            "period": list(self.period),
            "stops_added": list(self.stops_added),
            "stops_removed": list(self.stops_removed),
            "stops_renamed": [
                {"stop_id": stop_id, "old_name": old_name, "new_name": new_name}
                for stop_id, old_name, new_name in self.stops_renamed
            ],
            "stops_moved": [stop.to_dict() for stop in self.stops_moved],
            "routes_added": list(self.routes_added),
            "routes_removed": list(self.routes_removed),
        }


def _moved_stops(
    old: dict[str, dict[str, str]], new: dict[str, dict[str, str]], threshold_m: float
) -> list[MovedStop]:
    found: list[MovedStop] = []
    for stop_id in sorted(set(old) & set(new)):
        a, b = _lat_lon(old[stop_id]), _lat_lon(new[stop_id])
        if a is None or b is None:
            continue
        # Round before comparing so the listed distance is the one that
        # exceeded the threshold (50.04 m is 50.0 m, and is not flagged).
        metres = round(haversine_m(a[0], a[1], b[0], b[1]), 1)
        if metres > threshold_m:
            name = new[stop_id].get("stop_name") or old[stop_id].get("stop_name", "")
            found.append(MovedStop(stop_id, name, metres))
    return found


def feed_diff(old: Feed, new: Feed, moved_threshold_m: float = 50.0) -> FeedDiff:
    """Stops, routes and versions that differ between two feeds.

    A stop present in both feeds is listed in ``stops_moved`` when both
    coordinates are valid and the haversine distance, rounded to 0.1 m, is
    greater than ``moved_threshold_m`` (default 50). Missing or non-numeric
    coordinates, and latitudes or longitudes outside their valid ranges,
    are skipped.
    """

    def info(f: Feed) -> dict[str, str]:
        return f["feed_info"].rows[0] if len(f["feed_info"]) else {}

    ia, ib = info(old), info(new)
    sa, sb = old["stops"].index("stop_id"), new["stops"].index("stop_id")
    ra, rb = old["routes"].index("route_id"), new["routes"].index("route_id")

    def rname(r: dict[str, str]) -> str:
        return " ".join(x for x in (r.get("route_short_name"), r.get("route_long_name")) if x)

    return FeedDiff(
        version=(ia.get("feed_version", ""), ib.get("feed_version", "")),
        period=(
            f"{ia.get('feed_start_date', '')}-{ia.get('feed_end_date', '')}",
            f"{ib.get('feed_start_date', '')}-{ib.get('feed_end_date', '')}",
        ),
        stops_added=sorted(f"{sb[k].get('stop_name', '')} ({k})" for k in set(sb) - set(sa)),
        stops_removed=sorted(f"{sa[k].get('stop_name', '')} ({k})" for k in set(sa) - set(sb)),
        stops_renamed=sorted(
            (k, sa[k].get("stop_name", ""), sb[k].get("stop_name", ""))
            for k in set(sa) & set(sb)
            if sa[k].get("stop_name") != sb[k].get("stop_name")
        ),
        stops_moved=_moved_stops(sa, sb, moved_threshold_m),
        routes_added=sorted(f"{rname(rb[k])} ({k})" for k in set(rb) - set(ra)),
        routes_removed=sorted(f"{rname(ra[k])} ({k})" for k in set(ra) - set(rb)),
    )


def diff_to_dict(feed: FeedDiff, stops: list[tuple[str, list[ColumnDiff]]]) -> dict[str, Any]:
    """One JSON document for a feed diff plus any per-stop timetable diffs."""
    return {
        "feed": feed.to_dict(),
        "stops": [
            {"stop": stop, "columns": [column.to_dict() for column in columns]}
            for stop, columns in stops
        ],
    }


def render_stop_diff(stop: str, diffs: list[ColumnDiff], lang: str = "en") -> str:
    ja = lang == "ja"
    lines = [f"## {stop}"]
    for d in diffs:
        count = f"{d.before} → {d.after}" + (" 本" if ja else " departures")
        lines.append(f"\n### {d.column} ({count})")
        if not d.changed:
            lines.append("変更なし" if ja else "no change")
            continue
        for r, a in d.shifted:
            lines.append(f"- {_hhmm(r[0])} → {_hhmm(a[0])}  {r[1]} {r[2]}")
        for k in d.added:
            lines.append(f"- {'新設' if ja else 'new'} {_hhmm(k[0])}  {k[1]} {k[2]}")
        for k in d.removed:
            lines.append(f"- {'廃止' if ja else 'removed'} {_hhmm(k[0])}  {k[1]} {k[2]}")
    return "\n".join(lines) + "\n"


def render_feed_diff(d: FeedDiff, lang: str = "en") -> str:
    ja = lang == "ja"
    lines = [
        f"{'版' if ja else 'Version'}: {d.version[0]} → {d.version[1]}",
        f"{'有効期間' if ja else 'Valid'}: {d.period[0]} → {d.period[1]}",
    ]
    renamed = [f"{a} → {b} ({k})" for k, a, b in d.stops_renamed]
    moved: list[str] = []
    for m in d.stops_moved:
        who = f"{m.stop_name} ({m.stop_id})" if m.stop_name else m.stop_id
        moved.append(f"{who}: {m.distance_m:.1f} m")
    groups = [
        ("新設停留所" if ja else "Stops added", d.stops_added),
        ("廃止停留所" if ja else "Stops removed", d.stops_removed),
        ("名称変更" if ja else "Stops renamed", renamed),
        ("移動した停留所" if ja else "Stops moved", moved),
        ("新設路線" if ja else "Routes added", d.routes_added),
        ("廃止路線" if ja else "Routes removed", d.routes_removed),
    ]
    for title, items in groups:
        if items:
            lines.append(f"{title}:")
            lines.extend(f"  - {x}" for x in items)
    return "\n".join(lines) + "\n"
