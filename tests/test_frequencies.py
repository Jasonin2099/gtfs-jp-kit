"""frequencies.txt: exact_times expansion and headway display."""

from __future__ import annotations

import shutil
from pathlib import Path

from conftest import FIXTURE

from gtfs_jp_kit import html, render
from gtfs_jp_kit.checks import references, run_checks
from gtfs_jp_kit.cli import main
from gtfs_jp_kit.frequencies import Frequency, frequencies_by_trip, parse_frequency
from gtfs_jp_kit.route_timetable import route_timetable
from gtfs_jp_kit.timetable import stop_timetable

TRIPS = "route_id,service_id,trip_id,trip_headsign,direction_id\nR1,WD,T_LOOP,市民病院,0\n"
TIMES = (
    "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
    "T_LOOP,07:00:00,07:00:00,ST_EKI_1,1\n"
    "T_LOOP,07:06:00,07:06:00,ST_SHI,2\n"
    "T_LOOP,07:12:00,07:12:00,ST_BYO,3\n"
)
EXACT = "trip_id,start_time,end_time,headway_secs,exact_times\nT_LOOP,07:00:00,08:00:00,1200,1\n"
HEADWAY = "trip_id,start_time,end_time,headway_secs,exact_times\nT_LOOP,07:00:00,09:00:00,600,0\n"


def _feed(make_feed, frequencies: str, times: str = TIMES, trips: str = TRIPS):
    return make_feed(trips=trips, stop_times=times, frequencies=frequencies)


def test_parse_frequency_rejects_unusable_rows():
    assert parse_frequency({"trip_id": "T", "start_time": "07:00:00"}) is None
    assert (
        parse_frequency(
            {
                "trip_id": "T",
                "start_time": "08:00:00",
                "end_time": "07:00:00",
                "headway_secs": "600",
            }
        )
        is None
    )
    assert Frequency("T", 0, 3600, 600, False).starts()[0] == 0


def test_without_frequencies_unchanged(tozai):
    assert frequencies_by_trip(tozai) == {}
    tt = stop_timetable(tozai, "東西駅前", lang="ja")
    assert tt.cell("平日", 8) == ["み05", "病20"]
    assert tt.hours[0] == 6 and tt.hours[-1] == 24


def test_exact_times_expands_stop_and_route(make_feed):
    feed = _feed(make_feed, EXACT)
    tt = stop_timetable(feed, "ST_EKI_1", day_types=("weekday",), lang="ja")
    assert [d.hhmm for d in tt.departures["平日"]] == ["07:00", "07:20", "07:40"]
    assert tt.cell("平日", 7) == ["00", "20", "40"]
    # Last stop is not a boarding.
    assert stop_timetable(feed, "ST_BYO", day_types=("weekday",)).departures["Weekdays"] == []
    shi = stop_timetable(feed, "ST_SHI", day_types=("weekday",))
    assert [d.hhmm for d in shi.departures["Weekdays"]] == ["07:06", "07:26", "07:46"]
    rt = route_timetable(feed, "R1", direction="0")
    assert [t["trip_id"] for t in rt.trips] == [
        "T_LOOP#070000",
        "T_LOOP#072000",
        "T_LOOP#074000",
    ]
    assert rt.row("ST_SHI") == ["07:06", "07:26", "07:46"]
    assert rt.row("ST_BYO") == ["07:12", "07:32", "07:52"]


def test_headway_display_not_invented_minutes(make_feed):
    feed = _feed(make_feed, HEADWAY)
    tt = stop_timetable(feed, "ST_EKI_1", day_types=("weekday",), lang="ja")
    deps = tt.departures["平日"]
    assert len(deps) == 1
    assert deps[0].headway_secs == 600
    assert deps[0].hhmm == "07:00"
    assert tt.cell("平日", 7) == ["~10"]
    assert tt.cell("平日", 8) == ["~10"]
    assert 9 not in tt.hours or tt.cell("平日", 9) == []
    assert "~10：約10分間隔" in tt.legend("ja")
    # Later stop: travel time shifts the window to 07:06-09:06, so hour 9 is covered.
    shi = stop_timetable(feed, "ST_SHI", day_types=("weekday",), lang="en")
    assert shi.cell("Weekdays", 9) == ["~10"]
    assert "~10: every 10 min" in shi.legend("en")
    md = render.stop_markdown(tt, "ja")
    assert "| 7 | ~10 |" in md
    csv_out = render.stop_csv(tt)
    assert "07:00-09:00/~10" in csv_out
    html_out = html.stop_html(tt, "ja")
    assert ">~10</span>" in html_out
    rt = route_timetable(feed, "R1", direction="0", lang="ja")
    assert len(rt.trips) == 1
    assert rt.trips[0]["trip_headsign"] == "市民病院 ~10"
    assert rt.row("ST_EKI_1") == ["07:00-09:00"]
    assert rt.row("ST_SHI") == ["07:06-09:06"]
    assert "~10：約10分間隔" in rt.legend("ja")


def test_empty_exact_times_is_headway(make_feed):
    freq = "trip_id,start_time,end_time,headway_secs,exact_times\nT_LOOP,07:00:00,08:00:00,900,\n"
    tt = stop_timetable(_feed(make_feed, freq), "ST_EKI_1", day_types=("weekday",))
    assert tt.cell("Weekdays", 7) == ["~15"]


def test_multiple_windows(make_feed):
    freq = (
        "trip_id,start_time,end_time,headway_secs,exact_times\n"
        "T_LOOP,07:00:00,08:00:00,1200,1\n"
        "T_LOOP,08:00:00,09:00:00,1800,1\n"
        "T_LOOP,17:00:00,19:00:00,600,0\n"
    )
    feed = _feed(make_feed, freq)
    tt = stop_timetable(feed, "ST_EKI_1", day_types=("weekday",), lang="ja")
    assert tt.cell("平日", 7) == ["00", "20", "40"]
    assert tt.cell("平日", 8) == ["00", "30"]
    assert tt.cell("平日", 17) == ["~10"]
    assert tt.cell("平日", 18) == ["~10"]
    rt = route_timetable(feed, "R1", direction="0")
    assert len(rt.trips) == 3 + 2 + 1  # 07:00/20/40, 08:00/30, one evening headway column
    assert rt.row("ST_EKI_1")[-1] == "17:00-19:00"


def test_midnight_wraparound(make_feed):
    times = (
        "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        "T_LOOP,23:50:00,23:50:00,ST_EKI_1,1\n"
        "T_LOOP,24:05:00,24:05:00,ST_SHI,2\n"
        "T_LOOP,24:20:00,24:20:00,ST_BYO,3\n"
    )
    exact = (
        "trip_id,start_time,end_time,headway_secs,exact_times\nT_LOOP,23:50:00,24:30:00,1200,1\n"
    )
    feed = _feed(make_feed, exact, times=times)
    tt = stop_timetable(feed, "ST_EKI_1", day_types=("weekday",), wrap_midnight=True)
    assert [d.hhmm for d in tt.departures["Weekdays"]] == ["23:50", "24:10"]
    assert tt.time_label(tt.departures["Weekdays"][-1]) == "00:10"
    shi = stop_timetable(feed, "ST_SHI", day_types=("weekday",))
    assert [d.hhmm for d in shi.departures["Weekdays"]] == ["24:05", "24:25"]
    rt = route_timetable(feed, "R1", direction="0", wrap_midnight=True)
    assert rt.row("ST_SHI") == ["00:05", "00:25"]

    headway = (
        "trip_id,start_time,end_time,headway_secs,exact_times\nT_LOOP,23:50:00,24:30:00,1200,0\n"
    )
    hw = stop_timetable(_feed(make_feed, headway, times=times), "ST_SHI", day_types=("weekday",))
    assert hw.cell("Weekdays", 24) == ["~20"]
    wrapped = route_timetable(
        _feed(make_feed, headway, times=times), "R1", direction="0", wrap_midnight=True
    )
    assert wrapped.row("ST_SHI") == ["00:05-00:45"]


def test_invalid_frequency_row_falls_back_to_stop_times(make_feed):
    freq = "trip_id,start_time,end_time,headway_secs,exact_times\nT_LOOP,bad,08:00:00,0,1\n"
    tt = stop_timetable(_feed(make_feed, freq), "ST_EKI_1", day_types=("weekday",))
    assert [d.hhmm for d in tt.departures["Weekdays"]] == ["07:00"]


def test_unknown_trip_is_an_error(make_feed):
    feed = make_feed(
        frequencies="trip_id,start_time,end_time,headway_secs\nNOPE,07:00:00,08:00:00,600\n"
    )
    found = list(references.frequencies(feed))
    assert [(f.code, f.line, f.field) for f in found] == [("frequency-unknown-trip", 2, "trip_id")]
    assert any(f.code == "frequency-unknown-trip" for f in run_checks(feed))
    assert list(references.frequencies(make_feed())) == []


def test_cli_frequency_timetables(tmp_path, capsys):
    dest = Path(tmp_path) / "feed"
    shutil.copytree(FIXTURE, dest)
    (dest / "trips.txt").write_text(TRIPS, encoding="utf-8")
    (dest / "stop_times.txt").write_text(TIMES, encoding="utf-8")
    (dest / "frequencies.txt").write_text(EXACT, encoding="utf-8")
    assert main(["timetable", "stop", str(dest), "ST_EKI_1", "--days", "weekday"]) == 0
    out = capsys.readouterr().out
    assert "00 20 40" in out
    (dest / "frequencies.txt").write_text(HEADWAY, encoding="utf-8")
    assert (
        main(["timetable", "stop", str(dest), "ST_EKI_1", "--days", "weekday", "--lang", "ja"]) == 0
    )
    out = capsys.readouterr().out
    assert "~10" in out and "約10分間隔" in out
    assert main(["timetable", "route", str(dest), "R1", "--direction", "0", "--lang", "ja"]) == 0
    out = capsys.readouterr().out
    assert "07:00-09:00" in out and "~10" in out
    assert main(["check", str(dest), "--select", "references"]) == 0
