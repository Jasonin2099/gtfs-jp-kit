# Benchmark

How to generate a large synthetic GTFS-JP feed, run the benchmark, and read
the numbers measured in the environment that added this document.

## English

### Generate a feed

`scripts/make_large_feed.py` writes a fictional GTFS-JP directory feed using
only the standard library. The same `--seed` and `--stop-times` always produce
the same files. The default size is 100_000 stop_times.

```console
python scripts/make_large_feed.py --out /tmp/large-feed
python scripts/make_large_feed.py --out /tmp/small-feed --stop-times 200 --seed 1
```

The default feed has 400 stops, 40 routes, 5_000 trips and 100_000 stop_times
(seed 1). Names, the agency id and the URLs are made up.

### Run the benchmark

```console
python scripts/bench.py /tmp/large-feed
python scripts/bench.py --stop-times 100000 --seed 1
```

Without a feed path, `bench.py` generates a temporary feed and deletes it
afterwards. The script times three phases:

1. **load** — `load_feed` and parse every `.txt` table
2. **checks** — `run_checks` on the loaded feed
3. **timetable** — `stop_timetable` for the first stop (or `--stop`)

Wall times are measured with tracemalloc off. Peak and current traced memory
come from a second pass with tracemalloc on.

### Measured numbers

These figures were measured on the machine that added this file: CPython
3.12.3 on Linux, synthetic feed from `make_large_feed.py --seed 1 --stop-times
100000` (100_000 stop_times, 5_000 trips, 400 stops, 40 routes). Times are the
median of five `scripts/bench.py` runs. They are not a guarantee for other
machines or Python versions.

| Phase | Time (median) | Peak memory | Current memory |
|---|---:|---:|---:|
| load | 0.587 s | 88.9 MiB | 66.9 MiB |
| checks | 0.222 s | 174.6 KiB | 81.7 KiB |
| timetable | 0.157 s | 1.1 MiB | 46.0 KiB |

The generated feed produced 0 findings. The stop timetable for `S0001` listed
249 departures.

At this size the loader keeps every parsed row in memory (about 67 MiB traced
after load). Streaming `stop_times` was not needed.

Profiling the same feed showed `translations.structure` rebuilding the set of
values in a column once per `field_value` row. That scan is now cached per
`(table, field)`.

### Tests

The default test run generates a small feed (hundreds of stop_times). The
100_000-row check is opt-in:

```console
pytest
GTFS_JP_LARGE=1 pytest tests/test_benchmark.py::test_large_feed_benchmark
```

## 日本語

### フィードの生成

`scripts/make_large_feed.py` は標準ライブラリだけで、架空の GTFS-JP
ディレクトリフィードを書き出します。同じ `--seed` と `--stop-times` なら
毎回同じファイルになります。既定の規模は stop_times 100_000 行です。

```console
python scripts/make_large_feed.py --out /tmp/large-feed
python scripts/make_large_feed.py --out /tmp/small-feed --stop-times 200 --seed 1
```

既定のフィードは停留所 400、路線 40、便 5_000、stop_times 100_000 行です
（seed 1）。名称・事業者 ID・URL はすべて架空です。

### ベンチマークの実行

```console
python scripts/bench.py /tmp/large-feed
python scripts/bench.py --stop-times 100000 --seed 1
```

フィードを省略すると、`bench.py` が一時フィードを生成し、終了後に削除します。
計測する処理は次の 3 つです。

1. **load** — `load_feed` のあと、すべての `.txt` を読む
2. **checks** — 読み込んだフィードに `run_checks` を実行する
3. **timetable** — 先頭の停留所（または `--stop`）の `stop_timetable`

経過時間は tracemalloc を止めた状態で測ります。ピークメモリと現在のトレース量は
tracemalloc を入れた 2 回目の実行で取ります。

### 測定値

以下は、この文書を追加した環境での測定です。CPython 3.12.3 / Linux、
`make_large_feed.py --seed 1 --stop-times 100000` の合成フィード
（stop_times 100_000 行、便 5_000、停留所 400、路線 40）。時間は
`scripts/bench.py` を 5 回実行した中央値です。他のマシンや Python
の版での値を保証するものではありません。

| 処理 | 時間（中央値） | ピークメモリ | 現在のメモリ |
|---|---:|---:|---:|
| load | 0.587 秒 | 88.9 MiB | 66.9 MiB |
| checks | 0.222 秒 | 174.6 KiB | 81.7 KiB |
| timetable | 0.157 秒 | 1.1 MiB | 46.0 KiB |

生成したフィードの指摘は 0 件でした。停留所 `S0001` の時刻表の発車は 249 件です。

この規模では、読み込んだ行をすべてメモリに置きます（load 後のトレース量は約
67 MiB）。`stop_times` のストリーム読み込みは不要でした。

同じフィードのプロファイルでは、`translations.structure` が `field_value` の
行ごとに列の値集合を作り直していました。現在は `(table, field)` ごとに
一度だけ作ります。

### テスト

通常のテストは小さなフィード（数百行の stop_times）を生成します。
100_000 行の確認は任意です。

```console
pytest
GTFS_JP_LARGE=1 pytest tests/test_benchmark.py::test_large_feed_benchmark
```
