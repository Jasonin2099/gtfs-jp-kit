import json
import zipfile

from conftest import FIXTURE

from gtfs_jp_kit.cli import main
from gtfs_jp_kit.findings import Finding
from gtfs_jp_kit.sarif import sarif_report


def _bad_feed(tmp_path):
    feed = tmp_path / "gtfs"
    feed.mkdir()
    (feed / "agency.txt").write_text("agency_id,agency_name\nA,バス\n", encoding="utf-8")
    return feed


def test_sarif_shape(tmp_path, monkeypatch, capsys):
    _bad_feed(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert main(["check", "gtfs", "--format", "sarif"]) == 1
    log = json.loads(capsys.readouterr().out)
    assert log["version"] == "2.1.0" and log["$schema"].endswith("sarif-2.1.0.json")
    (run,) = log["runs"]
    driver = run["tool"]["driver"]
    assert driver["name"] == "gtfs-jp-kit"
    ids = [r["id"] for r in driver["rules"]]
    assert len(ids) == len(set(ids))
    for res in run["results"]:
        assert driver["rules"][res["ruleIndex"]]["id"] == res["ruleId"]
        assert res["level"] in {"error", "warning", "note"}
        assert len(res["locations"]) == 1
    by_code = {r["ruleId"]: r for r in run["results"]}
    row = by_code["agency-id-not-corporate-number"]["locations"][0]["physicalLocation"]
    assert row == {"artifactLocation": {"uri": "gtfs/agency.txt"}, "region": {"startLine": 2}}
    # A missing file has no line to point at.
    missing = by_code["missing-required-file"]["locations"][0]["physicalLocation"]
    assert missing["artifactLocation"]["uri"].startswith("gtfs/") and "region" not in missing
    # Feed-level findings point at the feed directory.
    feed_level = by_code["missing-calendar"]["locations"][0]["physicalLocation"]
    assert feed_level == {"artifactLocation": {"uri": "gtfs"}}
    assert {r["level"] for r in run["results"]} >= {"error", "note"}


def test_sarif_info_is_note_and_ja_messages(capsys):
    assert main(["check", str(FIXTURE), "--format", "sarif", "--lang", "ja"]) == 0
    (run,) = json.loads(capsys.readouterr().out)["runs"]
    assert run["results"] and all(r["level"] == "note" for r in run["results"])
    assert any("推奨" in r["message"]["text"] for r in run["results"])


def test_sarif_zip_points_at_archive(tmp_path):
    zpath = tmp_path / "feed.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr("agency.txt", "agency_id,agency_name\nA,バス\n")
    f = Finding("x-code", "warning", "msg", "メッセージ", file="agency.txt", line=2, spec="§1")
    (res,) = sarif_report([f], str(zpath))["runs"][0]["results"]
    assert res["locations"][0]["physicalLocation"] == {"artifactLocation": {"uri": zpath.as_uri()}}
    assert res["message"]["text"] == "agency.txt:2: msg (§1)"


def test_sarif_relative_non_ascii_path_is_percent_encoded(tmp_path, monkeypatch):
    feed = tmp_path / "東西市"
    feed.mkdir()
    (feed / "stops.txt").write_text("stop_id\n1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    f = Finding("x-code", "error", "msg", "msg", file="stops.txt", line=2)
    (res,) = sarif_report([f], "東西市")["runs"][0]["results"]
    uri = res["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
    assert uri == "%E6%9D%B1%E8%A5%BF%E5%B8%82/stops.txt"


def test_sarif_empty():
    log = sarif_report([], "gtfs", is_zip=False)
    assert log["runs"][0]["results"] == [] and log["runs"][0]["tool"]["driver"]["rules"] == []
