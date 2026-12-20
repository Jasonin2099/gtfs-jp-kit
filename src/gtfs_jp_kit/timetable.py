"""Japanese-style stop timetables (停留所時刻表).

A stop timetable lists the minutes of each departure in one row per hour,
with one column per day type (平日 / 土曜 / 日曜・祝日), the way timetables
are posted at Japanese bus stops. Departures to a less common destination
and trips with ``jp_trip_desc_symbol`` get a mark that is explained in a
legend.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from .calendar import DAY_TYPE_LABELS, DAY_TYPES, ServiceCalendar
from .feed import Feed
from .frequencies import (
    Frequency,
    frequencies_by_trip,
    headway_label,
    instance_id,
    last_start,
    parse_time,
    shift_time,
    stop_offset,
)
from .translate import Translator, translator


@dataclass(frozen=True)
class Departure:
    seconds: int
    trip_id: str
    route_id: str
    route_name: str
    headsign: str
    service_id: str
    stop_id: str
    symbol: str = ""
    desc: str = ""
    #: Headway in seconds for ``exact_times=0``; 0 for a clock-time departure.
    headway_secs: int = 0
    #: Exclusive end of a headway window at this stop; unused when headway_secs is 0.
    end_seconds: int = 0

    @property
    def hour(self) -> int:
        return self.seconds // 3600

    @property
    def minute(self) -> int:
        return self.seconds // 60 % 60

    @property
    def hhmm(self) -> str:
        return f"{self.hour:02d}:{self.minute:02d}"

    @property
    def last_seconds(self) -> int:
        """Last clock time this departure stands for (the run itself, or the last headway run)."""
        if self.headway_secs:
            return last_start(self.seconds, self.end_seconds, self.headway_secs)
        return self.seconds

    def covers_hour(self, hour: int) -> bool:
        if not self.headway_secs:
            return self.hour == hour
        last = max(self.seconds, self.end_seconds - 1)
        return self.seconds // 3600 <= hour <= last // 3600

    def cell_label(self) -> str:
        """Minutes (``05``) or a headway mark (``~10``)."""
        if self.headway_secs:
            return headway_label(self.headway_secs)
        return f"{self.minute:02d}"


def resolve_stops(feed: Feed, query: str) -> list[str]:
    """Stop IDs for a stop_id, a station (with its platforms) or an exact stop_name."""
    stops = feed["stops"]
    by_id = stops.index("stop_id")
    if query in by_id:
        ids = [query]
    else:
        ids = [r["stop_id"] for r in stops if r.get("stop_name") == query]
    out: list[str] = []
    for sid in ids:
        out.append(sid)
        out.extend(r["stop_id"] for r in stops if r.get("parent_station") == sid)
    return list(dict.fromkeys(out))


def route_name(route: dict[str, str], tr: Translator | None = None) -> str:
    """route_short_name, else route_long_name (translated with ``tr``)."""
    rid = route.get("route_id", "")
    fld = "route_short_name" if route.get("route_short_name") else "route_long_name"
    name = route.get(fld, "")
    return tr("routes", fld, name, rid) if tr else name


def _route_names(feed: Feed, tr: Translator | None = None) -> dict[str, str]:
    return {r.get("route_id", ""): route_name(r, tr) for r in feed["routes"]}


def trip_headsign(st: dict[str, str], trip: dict[str, str], tr: Translator | None = None) -> str:
    """stop_headsign of the stop time, else trip_headsign (translated with ``tr``)."""
    if st.get("stop_headsign"):
        value = st["stop_headsign"]
        if not tr:
            return value
        return tr("stop_times", "stop_headsign", value, st["trip_id"], st.get("stop_sequence", ""))
    value = trip.get("trip_headsign", "")
    return tr("trips", "trip_headsign", value, trip.get("trip_id", "")) if tr else value


def departures(
    feed: Feed,
    stop_ids: list[str],
    services: set[str],
    routes: set[str] | None = None,
    tr: Translator | None = None,
) -> list[Departure]:
    """Boardable departures at ``stop_ids`` for trips of ``services``.

    The last stop of a trip and stops with ``pickup_type=1`` are skipped
    because nobody can board there. With ``tr``, route names, headsigns and
    ``jp_trip_desc`` are translated where translations.txt has them.

    Trips in frequencies.txt with ``exact_times=1`` are expanded into one
    departure per run. ``exact_times=0`` (or empty) yields one headway
    departure per window, with ``headway_secs`` set, instead of invented
    minutes.
    """
    wanted = set(stop_ids)
    trips = {
        t["trip_id"]: t
        for t in feed["trips"]
        if t.get("service_id") in services and (routes is None or t.get("route_id") in routes)
    }
    by_trip: dict[str, list[dict[str, str]]] = {}
    for st in feed["stop_times"]:
        if st.get("trip_id") in trips:
            by_trip.setdefault(st["trip_id"], []).append(st)
    names = _route_names(feed, tr)
    windows = frequencies_by_trip(feed)
    out: list[Departure] = []
    for trip_id, sts in by_trip.items():
        sts.sort(key=lambda r: int(r.get("stop_sequence") or 0))
        trip = trips[trip_id]
        freq = windows.get(trip_id)
        if freq:
            for window in freq:
                if window.exact:
                    template = parse_time(
                        sts[0].get("departure_time") or sts[0].get("arrival_time", "")
                    )
                    if template is None:
                        continue
                    for start in window.starts():
                        out.extend(
                            _boardings(
                                sts,
                                trip,
                                trip_id=instance_id(trip_id, start),
                                wanted=wanted,
                                names=names,
                                tr=tr,
                                offset=start - template,
                            )
                        )
                else:
                    out.extend(_headway_boardings(sts, trip, trip_id, window, wanted, names, tr))
            continue
        out.extend(_boardings(sts, trip, trip_id, wanted, names, tr, offset=0))
    out.sort(key=lambda d: (d.seconds, d.route_id, d.trip_id))
    return out


def _desc(trip: dict[str, str], trip_id: str, tr: Translator | None) -> str:
    raw = trip.get("jp_trip_desc", "")
    return tr("trips", "jp_trip_desc", raw, trip_id) if tr else raw


def _boardings(
    sts: list[dict[str, str]],
    trip: dict[str, str],
    trip_id: str,
    wanted: set[str],
    names: dict[str, str],
    tr: Translator | None,
    offset: int,
) -> list[Departure]:
    out: list[Departure] = []
    origin = trip.get("trip_id", trip_id)
    for st in sts[:-1]:
        if st.get("stop_id") not in wanted or st.get("pickup_type") == "1":
            continue
        raw = st.get("departure_time") or st.get("arrival_time", "")
        secs = parse_time(shift_time(raw, offset) if offset else raw)
        if secs is None:
            continue
        out.append(
            Departure(
                seconds=secs,
                trip_id=trip_id,
                route_id=trip.get("route_id", ""),
                route_name=names.get(trip.get("route_id", ""), ""),
                headsign=trip_headsign(st, trip, tr),
                service_id=trip.get("service_id", ""),
                stop_id=st["stop_id"],
                symbol=trip.get("jp_trip_desc_symbol", ""),
                desc=_desc(trip, origin, tr),
            )
        )
    return out


def _headway_boardings(
    sts: list[dict[str, str]],
    trip: dict[str, str],
    trip_id: str,
    window: Frequency,
    wanted: set[str],
    names: dict[str, str],
    tr: Translator | None,
) -> list[Departure]:
    out: list[Departure] = []
    for st in sts[:-1]:
        if st.get("stop_id") not in wanted or st.get("pickup_type") == "1":
            continue
        offset = stop_offset(sts, st)
        start = window.start + offset
        end = window.end + offset
        out.append(
            Departure(
                seconds=start,
                trip_id=trip_id,
                route_id=trip.get("route_id", ""),
                route_name=names.get(trip.get("route_id", ""), ""),
                headsign=trip_headsign(st, trip, tr),
                service_id=trip.get("service_id", ""),
                stop_id=st["stop_id"],
                symbol=trip.get("jp_trip_desc_symbol", ""),
                desc=_desc(trip, trip_id, tr),
                headway_secs=window.headway,
                end_seconds=end,
            )
        )
    return out


@dataclass
class StopTimetable:
    stop_name: str
    columns: list[str]  # labels, e.g. 平日 / 土曜 / 日曜・祝日 or a date
    departures: dict[str, list[Departure]]
    marks: dict[tuple[str, str], str] = field(default_factory=dict)  # (route, headsign) -> mark
    symbols: dict[str, str] = field(default_factory=dict)  # symbol -> description
    wrap_midnight: bool = False  # show 24:30 as 0:30 (the next calendar day)
    mark_ends: bool = False  # list / highlight the first and last departure (始発 / 最終)

    def hour_label(self, hour: int) -> str:
        return str(hour % 24 if self.wrap_midnight else hour)

    def time_label(self, d: Departure) -> str:
        if d.headway_secs:
            start = f"{self.hour_label(d.hour).zfill(2)}:{d.minute:02d}"
            end_h = d.end_seconds // 3600
            end = f"{self.hour_label(end_h).zfill(2)}:{d.end_seconds // 60 % 60:02d}"
            return f"{start}-{end}/{headway_label(d.headway_secs)}"
        return f"{self.hour_label(d.hour).zfill(2)}:{d.minute:02d}"

    @property
    def hours(self) -> list[int]:
        hs: set[int] = set()
        for deps in self.departures.values():
            for d in deps:
                if d.headway_secs:
                    last = max(d.seconds, d.end_seconds - 1)
                    hs.update(range(d.seconds // 3600, last // 3600 + 1))
                else:
                    hs.add(d.hour)
        return list(range(min(hs), max(hs) + 1)) if hs else []

    def cell(self, column: str, hour: int) -> list[str]:
        out = []
        for d in self.departures[column]:
            if d.covers_hour(hour):
                mark = self.marks.get((d.route_name, d.headsign), "") + d.symbol
                out.append(f"{mark}{d.cell_label()}")
        return out

    def ends(self, column: str) -> tuple[int, int] | None:
        """Seconds of the first and last departure (始発 / 最終) in ``column``.

        Departures are ordered on the service day, so a 24:30 trip is the
        last one even when it is shown as 0:30. A headway window counts
        from its first run to its last.
        """
        deps = self.departures[column]
        if not deps:
            return None
        first = min(d.seconds for d in deps)
        last = max(d.last_seconds for d in deps)
        return first, last

    def end_kind(self, column: str, d: Departure) -> str:
        """``"first"``, ``"last"``, ``"first last"`` (only one departure) or ``""``."""
        ends = self.ends(column)
        if ends is None:
            return ""
        kinds = []
        if d.seconds == ends[0]:
            kinds.append("first")
        if d.last_seconds == ends[1]:
            kinds.append("last")
        return " ".join(kinds)

    def ends_lines(self, lang: str = "en") -> list[str]:
        """One line per column with the first and last departure times."""
        lines = []
        for c in self.columns:
            ends = self.ends(c)
            if ends is None:
                continue
            first, last = (self._seconds_label(s) for s in ends)
            if lang == "ja":
                lines.append(f"{c}：始発 {first}・最終 {last}")
            else:
                lines.append(f"{c}: first {first}, last {last}")
        return lines

    def _seconds_label(self, seconds: int) -> str:
        return f"{self.hour_label(seconds // 3600).zfill(2)}:{seconds // 60 % 60:02d}"

    def legend(self, lang: str = "en") -> list[str]:
        lines = self.ends_lines(lang) if self.mark_ends else []
        for (route, headsign), mark in self.marks.items():
            if lang == "ja":
                label = f"{route} {headsign}行き".strip()
                lines.append(f"{mark or '無印'}：{label}")
            else:
                label = f"route {route} to {headsign}" if route else f"to {headsign}"
                lines.append(f"{mark or '(no mark)'}: {label}")
        for sym, desc in self.symbols.items():
            lines.append(f"{sym}: {desc}")
        seen: set[int] = set()
        for deps in self.departures.values():
            for d in deps:
                if d.headway_secs and d.headway_secs not in seen:
                    seen.add(d.headway_secs)
                    label = headway_label(d.headway_secs)
                    if lang == "ja":
                        if d.headway_secs % 60 == 0:
                            lines.append(f"{label}：約{d.headway_secs // 60}分間隔")
                        else:
                            lines.append(f"{label}：約{d.headway_secs}秒間隔")
                    elif d.headway_secs % 60 == 0:
                        n = d.headway_secs // 60
                        lines.append(f"{label}: every {n} min")
                    else:
                        lines.append(f"{label}: every {d.headway_secs} s")
        return lines


def _assign_marks(deps: list[Departure]) -> dict[tuple[str, str], str]:
    counts = Counter((d.route_name, d.headsign) for d in deps)
    if len(counts) <= 1:
        return {k: "" for k in counts}
    ordered = [k for k, _ in counts.most_common()]
    marks = {ordered[0]: ""}
    used: set[str] = set()
    fallback = iter("ABCDEFGHJKLMNPQRSTUVWXYZ")
    for key in ordered[1:]:
        first = key[1][:1] or key[0][:1]
        mark = first if first and first not in used else next(fallback)
        used.add(mark)
        marks[key] = mark
    return marks


def stop_timetable(
    feed: Feed,
    stop: str,
    *,
    on: date | None = None,
    day_types: tuple[str, ...] = DAY_TYPES,
    routes: set[str] | None = None,
    lang: str = "en",
    wrap_midnight: bool = False,
    mark_ends: bool = False,
    translate: str | None = None,
) -> StopTimetable:
    """Build a stop timetable for one date or for the regular day types.

    With ``mark_ends`` the legend starts with the first and last departure
    (始発 / 最終) of each column, and the HTML output highlights them.

    ``translate`` (e.g. ``"en"``) replaces the stop name, route names,
    headsigns and ``jp_trip_desc`` with their translations.txt entries in
    that language where there are any; ``lang`` only sets the labels.

    frequencies.txt is applied automatically: ``exact_times=1`` expands
    into clock-time departures, and ``exact_times=0`` (or empty) is shown
    as a headway mark such as ``~10``.
    """
    stop_ids = resolve_stops(feed, stop)
    if not stop_ids:
        raise KeyError(f"no stop with id or name {stop!r}")
    tr = translator(feed, translate)
    stop_name = feed["stops"].index("stop_id")[stop_ids[0]].get("stop_name", stop)
    if tr:
        stop_name = tr("stops", "stop_name", stop_name, stop_ids[0])
    cal = ServiceCalendar(feed)
    if on is not None:
        groups = {on.isoformat(): cal.active(on)}
    else:
        labels = DAY_TYPE_LABELS.get(lang, DAY_TYPE_LABELS["en"])
        groups = {labels[t]: cal.day_type_services(t) for t in day_types}
    deps = {
        label: departures(feed, stop_ids, services, routes, tr)
        for label, services in groups.items()
    }
    every = [d for ds in deps.values() for d in ds]
    symbols = {d.symbol: d.desc for d in every if d.symbol}
    return StopTimetable(
        stop_name=stop_name,
        columns=list(groups),
        departures=deps,
        marks=_assign_marks(every),
        symbols=dict(sorted(symbols.items())),
        wrap_midnight=wrap_midnight,
        mark_ends=mark_ends,
    )
