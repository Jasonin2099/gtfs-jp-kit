#!/usr/bin/env python3
"""Time loading, GTFS-JP checks, and a stop timetable; report tracemalloc peaks.

    python scripts/make_large_feed.py --out /tmp/large-feed
    python scripts/bench.py /tmp/large-feed

Without a feed path, a temporary feed of 100_000+ stop_times is generated
(stdlib generator, seed 1) and removed afterwards.

Wall times are measured with tracemalloc off. Peak memory is a second pass
with tracemalloc on, so the times match a normal run.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(SCRIPTS))

from make_large_feed import DEFAULT_SEED, DEFAULT_STOP_TIMES, write_feed  # noqa: E402

from gtfs_jp_kit.checks import run_checks  # noqa: E402
from gtfs_jp_kit.feed import Feed, load_feed  # noqa: E402
from gtfs_jp_kit.timetable import stop_timetable  # noqa: E402

T = TypeVar("T")


def _parse_all(feed: Feed) -> Feed:
    for name in feed.file_names:
        if name.endswith(".txt"):
            feed.get(name)
    return feed


def time_call(fn: Callable[[], T]) -> tuple[T, float]:
    t0 = time.perf_counter()
    result = fn()
    return result, time.perf_counter() - t0


def peak_call(fn: Callable[[], T]) -> tuple[T, int, int]:
    """Run ``fn`` under tracemalloc; return ``(result, current_bytes, peak_bytes)``."""
    tracemalloc.start()
    tracemalloc.reset_peak()
    result = fn()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return result, current, peak


def _fmt_bytes(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.1f} MiB"
    if n >= 1024:
        return f"{n / 1024:.1f} KiB"
    return f"{n} B"


def run_benchmark(feed_path: Path, stop: str | None = None) -> dict[str, object]:
    """Load ``feed_path``, run checks, build one stop timetable; return measurements."""

    def load() -> Feed:
        return _parse_all(load_feed(feed_path))

    feed, load_s = time_call(load)
    _, load_cur, load_peak = peak_call(load)
    n_stop_times = len(feed["stop_times"])
    stop_id = stop or feed["stops"].rows[0]["stop_id"]

    findings, check_s = time_call(lambda: run_checks(feed))
    _, check_cur, check_peak = peak_call(lambda: run_checks(feed))
    timetable, tt_s = time_call(lambda: stop_timetable(feed, stop_id))
    _, tt_cur, tt_peak = peak_call(lambda: stop_timetable(feed, stop_id))
    n_deps = sum(len(v) for v in timetable.departures.values())
    return {
        "feed": str(feed_path),
        "stop_times": n_stop_times,
        "stop_id": stop_id,
        "findings": len(findings),
        "departures": n_deps,
        "load_s": load_s,
        "load_peak": load_peak,
        "load_current": load_cur,
        "check_s": check_s,
        "check_peak": check_peak,
        "check_current": check_cur,
        "timetable_s": tt_s,
        "timetable_peak": tt_peak,
        "timetable_current": tt_cur,
    }


def format_report(m: dict[str, object]) -> str:
    lines = [
        f"feed: {m['feed']}",
        f"stop_times: {m['stop_times']}",
        f"timetable stop: {m['stop_id']} ({m['departures']} departures)",
        f"findings: {m['findings']}",
        "",
        f"{'phase':<12} {'time':>10} {'peak':>12} {'current':>12}",
        (
            f"{'load':<12} {m['load_s']:>9.3f}s {_fmt_bytes(int(m['load_peak'])):>12} "
            f"{_fmt_bytes(int(m['load_current'])):>12}"
        ),
        (
            f"{'checks':<12} {m['check_s']:>9.3f}s {_fmt_bytes(int(m['check_peak'])):>12} "
            f"{_fmt_bytes(int(m['check_current'])):>12}"
        ),
        (
            f"{'timetable':<12} {m['timetable_s']:>9.3f}s "
            f"{_fmt_bytes(int(m['timetable_peak'])):>12} "
            f"{_fmt_bytes(int(m['timetable_current'])):>12}"
        ),
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    p.add_argument("feed", nargs="?", help="GTFS zip or directory (default: generate a temp feed)")
    p.add_argument("--stop", help="stop_id for the timetable (default: first stop)")
    p.add_argument("--seed", type=int, default=DEFAULT_SEED, help="seed when generating a feed")
    p.add_argument(
        "--stop-times",
        type=int,
        default=DEFAULT_STOP_TIMES,
        help=f"minimum stop_times when generating (default: {DEFAULT_STOP_TIMES})",
    )
    args = p.parse_args(argv)
    if args.feed:
        report = run_benchmark(Path(args.feed), stop=args.stop)
        sys.stdout.write(format_report(report))
        return 0
    with tempfile.TemporaryDirectory(prefix="gtfs-jp-bench-") as tmp:
        out = Path(tmp) / "feed"
        write_feed(out, seed=args.seed, stop_times=args.stop_times)
        report = run_benchmark(out, stop=args.stop)
        sys.stdout.write(format_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
