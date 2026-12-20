"""Route timetables: stops down, trips across (路線時刻表)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .calendar import DAY_TYPE_LABELS, ServiceCalendar
from .feed import Feed
from .frequencies import (
    format_hm,
    frequencies_by_trip,
    headway_label,
    instance_id,
    parse_time,
    shift_time,
    stop_offset,
)
from .timetable import route_name
from .translate import translator

PASS = "レ"  # the trip passes this stop without stopping (通過)
NOT_VIA = "‖"  # the trip runs another way and does not pass this stop (経由しない)
MARK_LEGEND = {
    "en": {PASS: "passes without stopping", NOT_VIA: "does not run via this stop"},
    "ja": {PASS: "通過", NOT_VIA: "この停留所を経由しない"},
}


@dataclass
class RouteTimetable:
    route_name: str
    title: str
    stops: list[tuple[str, str]]  # (stop_id, stop_name)
    trips: list[dict[str, str]]  # trip rows, in departure order
    times: dict[str, dict[str, str]]  # trip_id -> stop_id -> "HH:MM"

    def row(self, stop_id: str) -> list[str]:
        return [self.times[t["trip_id"]].get(stop_id, "") for t in self.trips]

    def legend(self, lang: str = "en") -> list[str]:
        """``"レ: passes without stopping"`` etc., only for marks that appear."""
        used = {c for tid in self.times for c in self.times[tid].values()}
        names = MARK_LEGEND.get(lang, MARK_LEGEND["en"])
        sep = "：" if lang == "ja" else ": "
        lines = [f"{m}{sep}{names[m]}" for m in (PASS, NOT_VIA) if m in used]
        seen: set[str] = set()
        for t in self.trips:
            label = t.get("_headway", "")
            if not label or label in seen:
                continue
            seen.add(label)
            if label.endswith("s") and label[1:-1].isdigit():
                n = label[1:-1]
                lines.append(
                    f"{label}{sep}{'約' + n + '秒間隔' if lang == 'ja' else f'every {n} s'}"
                )
            elif label.startswith("~") and label[1:].isdigit():
                n = label[1:]
                lines.append(
                    f"{label}{sep}{'約' + n + '分間隔' if lang == 'ja' else f'every {n} min'}"
                )
        return lines

    def pages(self, size: int) -> list[RouteTimetable]:
        """Split into pages of at most ``size`` trips (all stops on every page).

        The title gets " 1/3" etc. when there is more than one page.

        >>> rt = RouteTimetable("1", "Weekdays", [], [{"trip_id": str(i)} for i in range(5)],
        ...                     {str(i): {} for i in range(5)})
        >>> [(p.title, len(p.trips)) for p in rt.pages(2)]
        [('Weekdays 1/3', 2), ('Weekdays 2/3', 2), ('Weekdays 3/3', 1)]
        """
        if size < 1:
            raise ValueError("page size must be at least 1")
        chunks = [self.trips[i : i + size] for i in range(0, len(self.trips), size)]
        if len(chunks) <= 1:
            return [self]
        return [
            RouteTimetable(
                route_name=self.route_name,
                title=f"{self.title} {n}/{len(chunks)}",
                stops=self.stops,
                trips=chunk,
                times={t["trip_id"]: self.times[t["trip_id"]] for t in chunk},
            )
            for n, chunk in enumerate(chunks, 1)
        ]


def merge_stop_orders(sequences: list[list[str]]) -> list[str]:
    """Merge stop sequences of several trips into one top-to-bottom order.

    Stops missing from the longest pattern are inserted just before the next
    stop of their own trip that is already placed (or at the end).

    >>> merge_stop_orders([["A", "B", "D"], ["A", "C", "D"]])
    ['A', 'B', 'C', 'D']
    """
    order: list[str] = []
    for seq in sorted(sequences, key=len, reverse=True):
        for i, sid in enumerate(seq):
            if sid in order:
                continue
            nxt = next((s for s in seq[i + 1 :] if s in order), None)
            if nxt is not None:
                order.insert(order.index(nxt), sid)
            else:
                order.append(sid)
    return order


def _in_order(seq: list[str], wanted: tuple[str, str, str]) -> bool:
    """True if the three stops appear in ``seq`` in this order."""
    i = 0
    for sid in seq:
        if sid == wanted[i]:
            i += 1
            if i == len(wanted):
                return True
    return False


def _mark_skipped(
    times: dict[str, dict[str, str]], seqs: dict[str, list[str]], order: list[str]
) -> None:
    """Mark stops a trip leaves out between its first and last stop.

    A stop counts as passed (レ) when another trip of the table serves it
    between the same two neighbouring stops; otherwise the trip runs another
    way (‖). Stops before the first or after the last stop stay empty.
    """
    pos = {sid: i for i, sid in enumerate(order)}
    for tid, seq in seqs.items():
        served = sorted({pos[s] for s in seq})
        if not served:
            continue
        for p in range(served[0] + 1, served[-1]):
            sid = order[p]
            if sid in times[tid]:
                continue
            prev = order[max(i for i in served if i < p)]
            nxt = order[min(i for i in served if i > p)]
            passed = any(
                _in_order(other, (prev, sid, nxt)) for o, other in seqs.items() if o != tid
            )
            times[tid][sid] = PASS if passed else NOT_VIA


def _hhmm(value: str, wrap: bool = False) -> str:
    secs = parse_time(value)
    if secs is None:
        return ""
    hour = secs // 3600
    return f"{hour % 24 if wrap else hour:02d}:{secs // 60 % 60:02d}"


def route_timetable(
    feed: Feed,
    route_id: str,
    *,
    direction: str | None = None,
    on: date | None = None,
    day_type: str = "weekday",
    lang: str = "en",
    wrap_midnight: bool = False,
    marks: bool = True,
    translate: str | None = None,
) -> RouteTimetable:
    """Build a route timetable (stops down, trips across).

    With ``marks`` (the default), a stop row with ``pickup_type=1`` and
    ``drop_off_type=1`` is shown as レ (passes), and so is a stop the trip
    leaves out while another trip serves it between the same neighbours; a
    stop left out on a different way is shown as ‖ (does not run via).

    ``translate`` (e.g. ``"en"``) replaces the route name, stop names,
    ``trip_headsign`` and ``jp_trip_desc`` with their translations.txt
    entries in that language where there are any (trip rows are copies).

    frequencies.txt is applied automatically: ``exact_times=1`` expands
    into one column per run, and ``exact_times=0`` (or empty) is one
    column per window whose cells are the service span at that stop
    (``07:00-09:00``) and whose headsign is marked with the headway
    (``~10``).
    """
    routes = feed["routes"].index("route_id")
    if route_id not in routes:
        raise KeyError(f"no route {route_id!r}")
    route = routes[route_id]
    cal = ServiceCalendar(feed)
    if on is not None:
        services, title = cal.active(on), on.isoformat()
    else:
        services = cal.day_type_services(day_type)
        title = DAY_TYPE_LABELS.get(lang, DAY_TYPE_LABELS["en"])[day_type]
    trips = [
        t
        for t in feed["trips"]
        if t.get("route_id") == route_id
        and t.get("service_id") in services
        and (direction is None or t.get("direction_id", "") == direction)
    ]
    ids = {t["trip_id"] for t in trips}
    seqs: dict[str, list[tuple[int, str, str, bool]]] = {}
    for st in feed["stop_times"]:
        if st.get("trip_id") in ids:
            seqs.setdefault(st["trip_id"], []).append(
                (
                    int(st.get("stop_sequence") or 0),
                    st.get("stop_id", ""),
                    st.get("departure_time") or st.get("arrival_time", ""),
                    marks and st.get("pickup_type") == "1" and st.get("drop_off_type") == "1",
                )
            )
    windows = frequencies_by_trip(feed)
    times: dict[str, dict[str, str]] = {}
    orders: dict[str, list[str]] = {}
    first: dict[str, int] = {}
    shown: list[dict[str, str]] = []
    by_id = {t["trip_id"]: t for t in trips}
    for tid, rows in seqs.items():
        rows.sort()
        trip = by_id[tid]
        freq = windows.get(tid)
        if not freq:
            orders[tid] = [sid for _, sid, _, _ in rows]
            times[tid] = {
                sid: PASS if passing else _hhmm(t, wrap_midnight) for _, sid, t, passing in rows
            }
            known = [s for _, _, t, _ in rows if (s := parse_time(t)) is not None]
            first[tid] = min(known, default=0)
            shown.append(trip)
            continue
        sts = [
            {
                "stop_id": sid,
                "departure_time": t,
                "arrival_time": t,
            }
            for _, sid, t, _ in rows
        ]
        template = parse_time(rows[0][2]) if rows else None
        for window in freq:
            if window.exact:
                if template is None:
                    continue
                for start in window.starts():
                    iid = instance_id(tid, start)
                    offset = start - template
                    orders[iid] = [sid for _, sid, _, _ in rows]
                    times[iid] = {
                        sid: PASS if passing else _hhmm(shift_time(t, offset), wrap_midnight)
                        for _, sid, t, passing in rows
                    }
                    first[iid] = start
                    shown.append({**trip, "trip_id": iid})
            else:
                iid = instance_id(tid, window.start)
                orders[iid] = [sid for _, sid, _, _ in rows]
                cells: dict[str, str] = {}
                for i, (_, sid, _t, passing) in enumerate(rows):
                    if passing:
                        cells[sid] = PASS
                        continue
                    offset = stop_offset(sts, sts[i])
                    a = format_hm(window.start + offset, wrap_midnight)
                    b = format_hm(window.end + offset, wrap_midnight)
                    cells[sid] = f"{a}-{b}"
                times[iid] = cells
                first[iid] = window.start
                shown.append({**trip, "trip_id": iid, "_headway": headway_label(window.headway)})
    trips = sorted((t for t in shown if t["trip_id"] in times), key=lambda t: first[t["trip_id"]])
    order = merge_stop_orders(list(orders.values()))
    if marks:
        _mark_skipped(times, orders, order)
    names = feed["stops"].index("stop_id")
    stops = [(sid, names.get(sid, {}).get("stop_name", sid)) for sid in order]
    tr = translator(feed, translate)
    if tr:
        stops = [(sid, tr("stops", "stop_name", name, sid)) for sid, name in stops]
        trips = [
            {
                **t,
                **{
                    f: tr("trips", f, t[f], t["trip_id"].split("#", 1)[0])
                    for f in ("trip_headsign", "jp_trip_desc")
                    if t.get(f)
                },
            }
            for t in trips
        ]
    trips = [
        {
            **t,
            "trip_headsign": f"{t.get('trip_headsign', '')} {t['_headway']}".strip(),
        }
        if t.get("_headway")
        else t
        for t in trips
    ]
    return RouteTimetable(
        route_name=route_name(route, tr) or route_id,
        title=title,
        stops=stops,
        trips=trips,
        times=times,
    )
