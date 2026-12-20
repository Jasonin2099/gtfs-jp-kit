import json
import shutil

from conftest import FIXTURE

from gtfs_jp_kit.cli import main
from gtfs_jp_kit.diff import (
    diff_to_dict,
    feed_diff,
    haversine_m,
    render_feed_diff,
    render_stop_diff,
    stop_diff,
)
from gtfs_jp_kit.feed import load_feed


def revised(make_feed):
    """The fixture after a fictional timetable revision."""
    base = load_feed(FIXTURE)
    times = base.raw("stop_times.txt").decode()
    # Shift the 07:10 trip to 07:15, drop the 21:50 one, rename a stop.
    times = times.replace("R1_0_WD_0710,07:10:00,07:10:00", "R1_0_WD_0710,07:15:00,07:15:00")
    times = "\n".join(line for line in times.splitlines() if not line.startswith("R1_0_WD_2150"))
    stops = base.raw("stops.txt").decode().replace("市役所前", "市役所・図書館前")
    info = base.raw("feed_info.txt").decode().replace("2026.10.01_v1", "2027.04.01_v1")
    return make_feed(stop_times=times + "\n", stops=stops, feed_info=info)


def test_stop_diff(make_feed, tozai):
    new = revised(make_feed)
    weekday, saturday, _ = stop_diff(tozai, new, "ST_EKI")
    assert [(a[0], b[0]) for a, b in weekday.shifted] == [(7 * 3600 + 600, 7 * 3600 + 900)]
    assert [k[0] for k in weekday.removed] == [21 * 3600 + 3000]
    assert weekday.added == []
    assert (weekday.before, weekday.after) == (13, 12)
    assert not saturday.changed
    text = render_stop_diff("東西駅前", [weekday, saturday], "ja")
    assert "07:10 → 07:15" in text and "廃止 21:50" in text and "変更なし" in text


def test_feed_diff(make_feed, tozai):
    d = feed_diff(tozai, revised(make_feed))
    assert d.version == ("2026.10.01_v1", "2027.04.01_v1")
    assert d.stops_renamed == [("ST_SHI", "市役所前", "市役所・図書館前")]
    assert d.stops_added == d.stops_removed == d.stops_moved == []


def _shifted_stops(base: str) -> str:
    """Move two stops, and give three others coordinates that must be skipped."""
    text = base
    text = text.replace("ST_SHI,市役所前,36.1050,138.2550", "ST_SHI,市役所南,36.1060,138.2550")
    text = text.replace("ST_EKI,東西駅前,36.1000,138.2500", "ST_EKI,東西駅前,36.1002,138.2500")
    text = text.replace("ST_DAN,みどり団地,34.3950,138.2400", "ST_DAN,みどり団地,,139.0000")
    text = text.replace("ST_BYO,市民病院,36.1100,138.2600", "ST_BYO,市民病院,nope,139.0000")
    text = text.replace("ST_EKI_1,東西駅前,36.1001,138.2501", "ST_EKI_1,東西駅前,91.0,138.2501")
    return text


def test_moved_stops(make_feed, tozai):
    far = round(haversine_m(36.1050, 138.2550, 36.1060, 138.2550), 1)
    near = round(haversine_m(36.1000, 138.2500, 36.1002, 138.2500), 1)
    assert far > 50 > near > 10
    new = make_feed(stops=_shifted_stops(tozai.raw("stops.txt").decode()))

    moved = feed_diff(tozai, new).stops_moved
    assert [(m.stop_id, m.stop_name, m.distance_m) for m in moved] == [("ST_SHI", "市役所南", far)]

    # Equal to the rounded distance does not exceed the threshold.
    assert feed_diff(tozai, new, moved_threshold_m=far).stops_moved == []
    assert [m.stop_id for m in feed_diff(tozai, new, moved_threshold_m=near).stops_moved] == [
        "ST_SHI"
    ]
    both = feed_diff(tozai, new, moved_threshold_m=near - 0.1).stops_moved
    assert [(m.stop_id, m.distance_m) for m in both] == [("ST_EKI", near), ("ST_SHI", far)]
    assert feed_diff(tozai, new, moved_threshold_m=1000).stops_moved == []

    skipped = {"ST_DAN", "ST_BYO", "ST_EKI_1"}
    assert skipped.isdisjoint(m.stop_id for m in both)


def test_moved_stops_text_en_ja(make_feed, tozai):
    new = make_feed(stops=_shifted_stops(tozai.raw("stops.txt").decode()))
    d = feed_diff(tozai, new)
    distance = f"{d.stops_moved[0].distance_m:.1f} m"
    en = render_feed_diff(d, "en")
    assert "Stops renamed:" in en and "Stops moved:" in en
    assert "市役所前 → 市役所南 (ST_SHI)" in en
    assert f"市役所南 (ST_SHI): {distance}" in en
    assert "市民病院" not in en and "みどり団地" not in en
    ja = render_feed_diff(d, "ja")
    assert "名称変更:" in ja and "移動した停留所:" in ja
    assert f"市役所南 (ST_SHI): {distance}" in ja
    assert "Stops moved" not in ja

    # A blank new name keeps the old one; a stop with no name is shown by id.
    old = make_feed(stops="stop_id,stop_name,stop_lat,stop_lon\nS1,旧名,36.0,138.0\n")
    blank = make_feed(stops="stop_id,stop_name,stop_lat,stop_lon\nS1,,36.0,138.0\n")
    shifted = make_feed(stops="stop_id,stop_name,stop_lat,stop_lon\nS1,,36.001,138.0\n")
    kept = feed_diff(old, shifted).stops_moved[0]
    assert kept.stop_name == "旧名"
    assert f"旧名 (S1): {kept.distance_m:.1f} m" in render_feed_diff(feed_diff(old, shifted), "ja")
    only_id = feed_diff(blank, shifted).stops_moved[0]
    assert only_id.stop_name == ""
    assert render_feed_diff(feed_diff(blank, shifted), "en").splitlines()[-1] == (
        f"  - S1: {only_id.distance_m:.1f} m"
    )


def test_feed_diff_json(make_feed, tozai):
    new = make_feed(stops=_shifted_stops(tozai.raw("stops.txt").decode()))
    d = feed_diff(tozai, new)
    body = d.to_dict()
    assert set(body) == {
        "version",
        "period",
        "stops_added",
        "stops_removed",
        "stops_renamed",
        "stops_moved",
        "routes_added",
        "routes_removed",
    }
    assert body["stops_renamed"] == [
        {"stop_id": "ST_SHI", "old_name": "市役所前", "new_name": "市役所南"}
    ]
    assert body["stops_moved"] == [
        {
            "stop_id": "ST_SHI",
            "stop_name": "市役所南",
            "distance_m": d.stops_moved[0].distance_m,
        }
    ]
    assert body["stops_added"] == body["stops_removed"] == []


def test_stop_diff_json(make_feed, tozai):
    cols = stop_diff(tozai, revised(make_feed), "ST_EKI")
    weekday, saturday, sunday = (c.to_dict() for c in cols)
    assert set(weekday) == {"column", "added", "removed", "shifted", "before", "after", "changed"}
    assert weekday["column"] == "Weekdays" and weekday["changed"] is True
    assert weekday["before"] == 13 and weekday["after"] == 12
    assert weekday["shifted"] == [
        {
            "from": {
                "seconds": 7 * 3600 + 600,
                "time": "07:10",
                "route": "1",
                "headsign": "市民病院",
            },
            "to": {
                "seconds": 7 * 3600 + 900,
                "time": "07:15",
                "route": "1",
                "headsign": "市民病院",
            },
        }
    ]
    assert weekday["removed"] == [
        {"seconds": 21 * 3600 + 3000, "time": "21:50", "route": "1", "headsign": "市民病院"}
    ]
    assert weekday["added"] == []
    assert saturday["changed"] is False and sunday["changed"] is False
    ja = stop_diff(tozai, revised(make_feed), "ST_EKI", lang="ja")[0].to_dict()
    assert ja["column"] == "平日"
    en = render_stop_diff("ST_EKI", cols, "en")
    assert "07:10 → 07:15" in en and "removed 21:50" in en and "no change" in en

    doc = diff_to_dict(feed_diff(tozai, revised(make_feed)), [("ST_EKI", cols)])
    assert doc["stops"][0]["stop"] == "ST_EKI"
    assert doc["stops"][0]["columns"][0]["shifted"][0]["to"]["time"] == "07:15"
    assert doc["feed"]["stops_moved"] == []


def test_cli_diff_same_feed(capsys):
    assert main(["diff", str(FIXTURE), str(FIXTURE), "--stop", "ST_EKI", "--lang", "ja"]) == 0
    out = capsys.readouterr().out
    assert out.count("変更なし") == 3
    assert "移動した停留所" not in out


def test_cli_diff_moved_and_json(tmp_path, capsys):
    old, new = tmp_path / "old", tmp_path / "new"
    shutil.copytree(FIXTURE, old)
    shutil.copytree(FIXTURE, new)
    stops = (new / "stops.txt").read_text(encoding="utf-8")
    (new / "stops.txt").write_text(_shifted_stops(stops), encoding="utf-8")

    assert main(["diff", str(old), str(new), "--lang", "ja"]) == 0
    text = capsys.readouterr().out
    assert "移動した停留所:" in text and "市役所南 (ST_SHI):" in text
    assert "東西駅前 (ST_EKI):" not in text

    assert main(["diff", str(old), str(new), "--moved-threshold", "10", "--lang", "en"]) == 0
    text = capsys.readouterr().out
    assert "Stops moved:" in text
    assert "市役所南 (ST_SHI):" in text and "東西駅前 (ST_EKI):" in text

    assert main(["diff", str(old), str(new), "--moved-threshold", "1000"]) == 0
    assert "Stops moved" not in capsys.readouterr().out

    args = ["diff", str(old), str(new), "--format", "json", "--stop", "ST_EKI", "--stop", "ST_SHI"]
    assert main(args) == 0
    data = json.loads(capsys.readouterr().out)
    assert [m["stop_id"] for m in data["feed"]["stops_moved"]] == ["ST_SHI"]
    assert [s["stop"] for s in data["stops"]] == ["ST_EKI", "ST_SHI"]
    assert all(not c["changed"] for s in data["stops"] for c in s["columns"])

    assert main(["diff", str(old), str(new), "--format", "json", "--stop", "NOPE"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "no stop" in captured.err


def test_cli_stop_diff_json(make_feed, tmp_path, capsys):
    new = tmp_path / "new"
    new.mkdir()
    feed = revised(make_feed)
    for name in feed.file_names:
        raw = feed.raw(name)
        assert raw is not None
        (new / name).write_bytes(raw)
    assert main(["diff", str(FIXTURE), str(new), "--format", "json", "--stop", "ST_EKI"]) == 0
    data = json.loads(capsys.readouterr().out)
    weekday = data["stops"][0]["columns"][0]
    assert weekday["shifted"][0]["from"]["time"] == "07:10"
    assert weekday["shifted"][0]["to"]["time"] == "07:15"
    assert weekday["removed"][0]["time"] == "21:50"
    assert data["feed"]["version"] == ["2026.10.01_v1", "2027.04.01_v1"]
    assert data["feed"]["stops_renamed"][0]["new_name"] == "市役所・図書館前"
