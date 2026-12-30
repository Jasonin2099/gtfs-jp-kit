"""Synthetic large-feed generator, benchmark helpers, and a translations scan sanity check."""

from __future__ import annotations

import hashlib
import os
import sys
import time
from pathlib import Path

import pytest

from gtfs_jp_kit.checks import run_checks, translations
from gtfs_jp_kit.feed import load_feed
from gtfs_jp_kit.timetable import stop_timetable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import bench  # noqa: E402
import make_large_feed  # noqa: E402

LARGE = pytest.mark.skipif(
    os.environ.get("GTFS_JP_LARGE") != "1",
    reason="opt-in large-feed test; set GTFS_JP_LARGE=1",
)


def _digest(directory: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(directory.iterdir()):
        h.update(path.name.encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def test_kana_int_and_plan_size():
    assert make_large_feed.kana_int(12, 4) == "ぜろぜろいちに"
    n_stops, n_routes, stops_per_trip, n_trips = make_large_feed.plan_size(100_000)
    assert stops_per_trip == 20
    assert n_trips * stops_per_trip >= 100_000
    assert n_stops >= stops_per_trip
    assert n_routes >= 2
    with pytest.raises(ValueError):
        make_large_feed.plan_size(0)


def test_generator_is_deterministic(tmp_path):
    a, b, c = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    make_large_feed.write_feed(a, seed=1, stop_times=200)
    make_large_feed.write_feed(b, seed=1, stop_times=200)
    make_large_feed.write_feed(c, seed=2, stop_times=200)
    assert _digest(a) == _digest(b)
    assert _digest(a) != _digest(c)


def test_small_generated_feed_is_valid(tmp_path):
    out = tmp_path / "feed"
    counts = make_large_feed.write_feed(out, seed=1, stop_times=200)
    assert counts["stop_times"] >= 200
    feed = load_feed(out)
    assert len(feed["stop_times"]) == counts["stop_times"]
    found = run_checks(feed)
    assert [f for f in found if f.severity == "error"] == []
    tt = stop_timetable(feed, feed["stops"].rows[0]["stop_id"])
    assert tt.columns
    assert sum(len(v) for v in tt.departures.values()) > 0


def test_cli_writes_feed(tmp_path, capsys):
    out = tmp_path / "cli-feed"
    assert make_large_feed.main(["--out", str(out), "--stop-times", "200", "--seed", "1"]) == 0
    assert (out / "stop_times.txt").is_file()
    assert "stop_times" in capsys.readouterr().out


def test_unused_stop_headsign_value_still_reported(tmp_path):
    out = tmp_path / "feed"
    make_large_feed.write_feed(out, seed=1, stop_times=200)
    text = (out / "translations.txt").read_text(encoding="utf-8")
    (out / "translations.txt").write_text(
        text + "stop_times,stop_headsign,en,Nowhere,,,存在しない行先\n",
        encoding="utf-8",
    )
    found = list(translations.structure(load_feed(out)))
    unused = [f for f in found if f.code == "translation-unused-value"]
    assert unused
    assert "存在しない行先" in unused[0].message


def test_structure_field_value_scan_stays_fast(tmp_path):
    """Many field_value rows against stop_times must not rescan the table each time."""
    out = tmp_path / "feed"
    make_large_feed.write_feed(out, seed=1, stop_times=5000)
    feed = load_feed(out)
    t0 = time.perf_counter()
    found = list(translations.structure(feed))
    elapsed = time.perf_counter() - t0
    assert found == []
    assert elapsed < 1.0


def test_bench_on_small_feed(tmp_path, capsys):
    out = tmp_path / "feed"
    make_large_feed.write_feed(out, seed=1, stop_times=200)
    report = bench.run_benchmark(out)
    assert report["stop_times"] >= 200
    assert report["findings"] == 0
    assert report["load_s"] >= 0
    assert report["load_peak"] > 0
    text = bench.format_report(report)
    assert "stop_times:" in text
    assert "load" in text and "checks" in text and "timetable" in text
    assert bench.main([str(out)]) == 0
    assert "peak" in capsys.readouterr().out


@LARGE
def test_large_feed_benchmark(tmp_path):
    out = tmp_path / "large"
    counts = make_large_feed.write_feed(out, seed=1, stop_times=100_000)
    assert counts["stop_times"] >= 100_000
    feed = load_feed(out)
    t0 = time.perf_counter()
    found = run_checks(feed)
    elapsed = time.perf_counter() - t0
    assert [f for f in found if f.severity == "error"] == []
    assert elapsed < 5.0
    tt = stop_timetable(feed, "S0001")
    assert sum(len(v) for v in tt.departures.values()) > 0
