from pathlib import Path

from gtfs_jp_kit import render
from gtfs_jp_kit.cli import main
from gtfs_jp_kit.route_timetable import route_timetable
from gtfs_jp_kit.timetable import stop_timetable
from gtfs_jp_kit.translate import Translator

FIXTURE = Path(__file__).parent / "fixtures" / "tozai"
HEAD = "table_name,field_name,language,translation,record_id,record_sub_id,field_value\n"


def test_translator_record_beats_value_and_language_tags(make_feed):
    feed = make_feed(
        translations=HEAD
        + "stops,stop_name,en-US,Tozai Eki,,,東西駅前\n"
        + "stops,stop_name,EN,Tozai Station,,,東西駅前\n"
        + "stops,stop_name,en-US,City Hall,,,市役所前\n"
        + "stops,stop_name,en,Tozai Sta. Bus Bay 2,ST_EKI_2,,\n"
        + "stops,stop_name,ja-Hrkt,しやくしょまえ,,,市役所前\n"
    )
    tr = Translator(feed, "en")
    assert tr("stops", "stop_name", "東西駅前", "ST_EKI_1") == "Tozai Station"  # exact tag wins
    assert tr("stops", "stop_name", "東西駅前", "ST_EKI_2") == "Tozai Sta. Bus Bay 2"
    assert tr("stops", "stop_name", "市役所前") == "City Hall"  # en matches en-US
    assert tr("stops", "stop_name", "市民病院") == "市民病院"  # untranslated stays
    assert Translator(feed, "ja-Hrkt")("stops", "stop_name", "市役所前") == "しやくしょまえ"
    assert not Translator(feed, "ko")


def test_stop_timetable_translated_names(tozai):
    tt = stop_timetable(tozai, "東西駅前", translate="en")
    assert tt.stop_name == "Tozai Station"
    assert tt.legend()[:2] == ["(no mark): route 1 to Shimin Byoin", "M: route 2 to Midori Danchi"]
    # Labels still follow lang; names follow translate.
    ja = stop_timetable(tozai, "東西駅前", lang="ja", translate="en")
    assert ja.columns[0] == "平日" and ja.stop_name == "Tozai Station"


def test_stop_timetable_untranslated_by_default(tozai):
    assert stop_timetable(tozai, "東西駅前").stop_name == "東西駅前"


def test_stop_headsign_and_desc_translations(make_feed, tozai):
    times = tozai["stop_times"]
    rows = [",".join(r[c] for c in times.columns) for r in times]
    # rows[0] is R1_0_WD_0640 at ST_EKI_1, stop_sequence 1.
    feed = make_feed(
        stop_times=",".join([*times.columns, "stop_headsign"])
        + "\n"
        + "\n".join(r + (",市役所経由 市民病院" if i == 0 else ",") for i, r in enumerate(rows))
        + "\n",
        translations=HEAD
        + "stop_times,stop_headsign,en,Shimin Byoin via City Hall,R1_0_WD_0640,1,\n"
        + "trips,jp_trip_desc,en,To the hospital main entrance,,,"
        + "市民病院 正面玄関まで乗り入れ\n",
    )
    tt = stop_timetable(feed, "東西駅前", translate="en")
    first_dep = tt.departures["Weekdays"][0]
    assert first_dep.headsign == "Shimin Byoin via City Hall"
    assert tt.symbols == {"病": "To the hospital main entrance"}


def test_route_timetable_translated(tozai):
    rt = route_timetable(tozai, "R1", direction="0", translate="en")
    assert rt.route_name == "1"  # short name has no translation
    assert [n for _, n in rt.stops] == ["Tozai Station", "Shiyakusho-mae", "Shimin Byoin"]
    assert {t["trip_headsign"] for t in rt.trips} == {"Shimin Byoin"}
    # The feed's own rows are not changed.
    assert tozai["trips"].rows[0]["trip_headsign"] == "市民病院"
    lines = render.route_text(rt).splitlines()
    assert lines[1].startswith("Tozai Station   06:40")
    assert lines[2].startswith("Shiyakusho-mae  06:46")


def test_route_long_name_translated(make_feed, tozai):
    routes = tozai["routes"]
    rows = [{**r, "route_short_name": ""} for r in routes]
    text = ",".join(routes.columns) + "\n"
    text += "".join(",".join(r.get(c, "") for c in routes.columns) + "\n" for r in rows)
    rt = route_timetable(make_feed(routes=text), "R2", translate="en")
    assert rt.route_name == "Tozai Sta. - Midori Danchi"


def test_route_text_pads_mixed_width_names():
    lines = render._pad(["東西駅前", "市役所前(1)", "Midori"])
    assert {render._cols(x) for x in lines} == {11}
    assert render._pad(["東西駅前", "市役所"]) == ["東西駅前", "市役所\u3000"]


def test_cli_translate(capsys):
    assert main(["timetable", "route", str(FIXTURE), "R2", "--translate", "en"]) == 0
    out = capsys.readouterr().out
    assert "Tozai Station  07:05" in out
    assert main(["timetable", "stop", str(FIXTURE), "市民病院", "--translate", "en",
                 "--format", "md"]) == 0  # fmt: skip
    assert "## Shimin Byoin" in capsys.readouterr().out
