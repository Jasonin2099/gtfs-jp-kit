"""Headway-based trips from frequencies.txt.

GTFS uses frequencies.txt for two kinds of service:

- ``exact_times=1``: a compressed timetable. The stop_times of the trip are
  the first run; later runs start every ``headway_secs`` from ``start_time``
  until ``end_time`` (exclusive). Timetables expand these into ordinary
  departures.
- ``exact_times=0`` or empty: the vehicle keeps a headway, without a posted
  clock time. Stop times only give the travel time between stops. Timetables
  show the headway (``~10`` for every 10 minutes) instead of inventing
  minutes.

A trip listed in frequencies.txt is not also shown from its raw stop_times.
Feeds without the file are unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass

from .feed import Feed


def parse_time(value: str) -> int | None:
    """Seconds after midnight of the service day; GTFS allows hours ≥ 24.

    >>> parse_time("25:10:00")
    90600
    >>> parse_time("7:05:00")
    25500
    """
    parts = value.strip().split(":")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    h, m, s = (int(p) for p in parts)
    return h * 3600 + m * 60 + s


#: Cap on expanded runs of one window, so a 1-second headway cannot explode.
MAX_RUNS = 2000


@dataclass(frozen=True)
class Frequency:
    """One frequencies.txt window of a trip."""

    trip_id: str
    start: int
    end: int
    headway: int
    exact: bool

    def starts(self) -> list[int]:
        """Departure seconds of each run from the first stop.

        >>> Frequency("T", 7 * 3600, 8 * 3600, 1200, True).starts()
        [25200, 26400, 27600]
        """
        out: list[int] = []
        t = self.start
        while t < self.end and len(out) < MAX_RUNS:
            out.append(t)
            t += self.headway
        return out


def format_hms(seconds: int) -> str:
    """GTFS ``HH:MM:SS``; hours may be 24 or more.

    >>> format_hms(90600)
    '25:10:00'
    """
    return f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"


def format_hm(seconds: int, wrap: bool = False) -> str:
    """``HH:MM`` for timetable cells; ``wrap`` shows 24:30 as 00:30."""
    hour = seconds // 3600
    return f"{hour % 24 if wrap else hour:02d}:{seconds // 60 % 60:02d}"


def headway_label(secs: int) -> str:
    """Cell mark for a headway: ``~10`` (minutes) or ``~90s``.

    >>> headway_label(600)
    '~10'
    >>> headway_label(90)
    '~90s'
    """
    if secs % 60 == 0:
        return f"~{secs // 60}"
    return f"~{secs}s"


def instance_id(trip_id: str, start: int) -> str:
    """Stable id of one expanded run, unique among a trip's windows."""
    return f"{trip_id}#{format_hms(start).replace(':', '')}"


def parse_frequency(row: dict[str, str]) -> Frequency | None:
    """A usable window, or ``None`` when the row cannot drive a timetable."""
    trip_id = row.get("trip_id", "")
    start = parse_time(row.get("start_time", ""))
    end = parse_time(row.get("end_time", ""))
    raw = row.get("headway_secs", "")
    if not trip_id or start is None or end is None or not raw.isdigit():
        return None
    headway = int(raw)
    if headway < 1 or start >= end:
        return None
    exact_raw = row.get("exact_times", "")
    if exact_raw not in ("", "0", "1"):
        return None
    return Frequency(trip_id, start, end, headway, exact_raw == "1")


def frequencies_by_trip(feed: Feed) -> dict[str, list[Frequency]]:
    """Usable frequency windows, grouped by trip_id and ordered by start."""
    out: dict[str, list[Frequency]] = {}
    if not feed.has("frequencies"):
        return out
    for row in feed["frequencies"]:
        freq = parse_frequency(row)
        if freq is None:
            continue
        out.setdefault(freq.trip_id, []).append(freq)
    for windows in out.values():
        windows.sort(key=lambda f: (f.start, f.end, f.headway))
    return out


def stop_offset(sts: list[dict[str, str]], st: dict[str, str]) -> int:
    """Seconds from the first stop of ``sts`` to ``st`` (0 if times are missing)."""
    first = parse_time(sts[0].get("departure_time") or sts[0].get("arrival_time", ""))
    here = parse_time(st.get("departure_time") or st.get("arrival_time", ""))
    if first is None or here is None:
        return 0
    return here - first


def shift_time(value: str, offset: int) -> str:
    """``value`` moved by ``offset`` seconds; empty when ``value`` is not a time."""
    secs = parse_time(value)
    if secs is None:
        return ""
    return format_hms(secs + offset)


def last_start(start: int, end: int, headway: int) -> int:
    """Last run start in ``[start, end)`` with the given headway."""
    if headway < 1 or start >= end:
        return start
    steps = (end - start - 1) // headway
    return start + min(steps, MAX_RUNS - 1) * headway
