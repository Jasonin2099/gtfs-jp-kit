from datetime import date

import pytest

from gtfs_jp_kit import render
from gtfs_jp_kit.route_timetable import merge_stop_orders, route_timetable


def test_merge_orders_branch_and_short_turn():
    assert merge_stop_orders([["A", "B", "C"], ["A", "B"]]) == ["A", "B", "C"]
    assert merge_stop_orders([["X", "A", "B"], ["A", "B", "C"]]) == ["X", "A", "B", "C"]


def test_route_matrix(tozai):
    rt = route_timetable(tozai, "R1", direction="0", lang="ja")
    assert rt.title == "平日"
    assert [name for _, name in rt.stops] == ["東西駅前", "市役所前", "市民病院"]
    assert len(rt.trips) == 10
    assert rt.row("ST_SHI")[:3] == ["06:46", "07:16", "07:46"]
    assert rt.trips[3]["jp_trip_desc_symbol"] == "病"


def test_route_on_holiday(tozai):
    rt = route_timetable(tozai, "R1", on=date(2026, 11, 23))
    assert len(rt.trips) == 2


def test_unknown_route(tozai):
    with pytest.raises(KeyError):
        route_timetable(tozai, "R9")


def test_route_renderers(tozai):
    rt = route_timetable(tozai, "R2")
    md = render.route_markdown(rt)
    assert "| みどり団地 | 07:14 | 08:14 | 17:14 |" in md
    assert render.route_csv(rt).splitlines()[1].startswith("ST_EKI_2,東西駅前,07:05")
    assert render.route_text(rt).splitlines()[0] == "2 (Weekdays)"


def test_route_wrap_midnight(tozai):
    rt = route_timetable(tozai, "R1", direction="0", wrap_midnight=True)
    assert rt.row("ST_BYO")[-1] == "00:42"


MARK_STOPS = "stop_id,stop_name,stop_lat,stop_lon,location_type\n" + "".join(
    f"{s},{n},36,138,0\n"
    for s, n in [("A", "駅前"), ("B", "一丁目"), ("C", "二丁目"), ("E", "団地"), ("D", "病院")]
)
MARK_TRIPS = "route_id,service_id,trip_id,trip_headsign,direction_id\n" + "".join(
    f"R1,WD,{t},病院,0\n" for t in ["LOCAL", "EXPRESS", "VIA_E", "SHORT", "TIMED"]
)


def _times(trip: str, start: int, stops: str, no_stop: str = "") -> str:
    rows = []
    for i, sid in enumerate(stops, 1):
        t = f"07:{start + 2 * i:02d}:00"
        flag = "1" if sid in no_stop else ""
        rows.append(f"{trip},{t},{t},{sid},{i},{flag},{flag}\n")
    return "".join(rows)


@pytest.fixture
def marks_feed(make_feed):
    times = (
        "trip_id,arrival_time,departure_time,stop_id,stop_sequence,pickup_type,drop_off_type\n"
        + _times("LOCAL", 0, "ABCD")
        + _times("EXPRESS", 10, "ACD")  # leaves B out: passes it
        + _times("VIA_E", 20, "AED")  # another way: never passes B or C
        + _times("SHORT", 30, "AB")  # short turn: nothing after B
        + _times("TIMED", 40, "ABCD", no_stop="B")  # B listed, no pickup and no drop-off
    )
    return make_feed(stops=MARK_STOPS, trips=MARK_TRIPS, stop_times=times)


def test_pass_marks(marks_feed):
    rt = route_timetable(marks_feed, "R1", lang="ja")
    assert [s for s, _ in rt.stops] == ["A", "B", "C", "E", "D"]
    assert [t["trip_id"] for t in rt.trips] == ["LOCAL", "EXPRESS", "VIA_E", "SHORT", "TIMED"]
    assert rt.row("B") == ["07:04", "レ", "‖", "07:34", "レ"]
    assert rt.row("C") == ["07:06", "07:14", "‖", "", "07:46"]
    assert rt.row("E") == ["‖", "‖", "07:24", "", "‖"]
    assert rt.legend("ja") == ["レ：通過", "‖：この停留所を経由しない"]


def test_pass_marks_off(marks_feed):
    rt = route_timetable(marks_feed, "R1", marks=False)
    assert rt.row("B") == ["07:04", "", "", "07:34", "07:44"]
    assert rt.legend() == []


def test_pass_marks_rendered(marks_feed):
    from gtfs_jp_kit import html

    rt = route_timetable(marks_feed, "R1")
    assert "| 一丁目 | 07:04 | レ | ‖ | 07:34 | レ |" in render.route_markdown(rt)
    assert render.route_markdown(rt).endswith(
        "- レ: passes without stopping\n- ‖: does not run via this stop\n"
    )
    text = render.route_text(rt).splitlines()
    assert text[2] == "一丁目  07:04   レ    ‖   07:34   レ "
    assert text[-2:] == ["レ: passes without stopping", "‖: does not run via this stop"]
    page = html.route_html(rt)
    assert '<td class="mark">レ</td>' in page and '<td class="mark">‖</td>' in page
    assert "<li>レ: passes without stopping</li>" in page


def test_pages(tozai):
    rt = route_timetable(tozai, "R1", direction="0", lang="ja")
    pages = rt.pages(4)
    assert [p.title for p in pages] == ["平日 1/3", "平日 2/3", "平日 3/3"]
    assert [len(p.trips) for p in pages] == [4, 4, 2]
    assert all(p.stops == rt.stops for p in pages)
    assert pages[2].row("ST_BYO") == ["22:02", "24:42"]
    assert rt.pages(10) == [rt]
    with pytest.raises(ValueError):
        rt.pages(0)


def test_pages_cli(capsys):
    from conftest import FIXTURE

    from gtfs_jp_kit.cli import main

    args = ["timetable", "route", str(FIXTURE), "R1", "--direction", "0", "--page-size", "4"]
    assert main([*args, "--format", "md"]) == 0
    md = capsys.readouterr().out
    assert md.count("## 1 (") == 3 and "## 1 (Weekdays 3/3)" in md
    assert main([*args, "--format", "html"]) == 0
    page = capsys.readouterr().out
    assert page.count('<section class="page">') == 3 and page.count("<table>") == 3
    assert "<title>1</title>" in page
    assert main([*args, "--format", "csv"]) == 0
    assert len(capsys.readouterr().out.splitlines()[0].split(",")) == 12  # one table
    assert main([*args[:-1], "0"]) == 2
