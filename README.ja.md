# gtfs-jp-kit

[英語版 / English](README.md)

GTFS-JP のチェックと、日本のバス停に掲示されているような時刻表を出す Python
ツールです。依存ライブラリはありません。ここでは frequencies.txt の時刻表と、
`gtfs-jp diff` の `--moved-threshold` と `--format json` を説明します。ほかの
コマンドは [README.md](README.md) を参照してください。

## frequencies.txt の時刻表

`gtfs-jp timetable stop` と `gtfs-jp timetable route` は、フィードに
frequencies.txt があるとその内容を自動で使います。追加のオプションはありません。

- `exact_times=1`：等間隔の確定ダイヤです。stop_times が最初の便で、以降は
  `start_time` から `headway_secs` ごとに `end_time` の手前まで展開します
  （24:10 のような深夜も可）。停留所時刻表では分、路線時刻表では列になります。
- `exact_times=0` または空欄：発車時刻が定まらない等間隔運行です。架空の分は
  作らず、停留所時刻表ではその時間帯の各時に `~10`（凡例は約10分間隔）、路線
  時刻表では停留所ごとの運行時間帯（`07:00-09:00`）を 1 列で示します。停留所間
  の所要時間は stop_times の差です。
- 1 つの trip に複数の時間帯があるときは開始時刻順に扱います。
- frequencies.txt がないフィードの時刻表はこれまでどおりです。
- `gtfs-jp check` は trips.txt にない `trip_id` を `frequency-unknown-trip` として報告します。

## `gtfs-jp diff`

```console
gtfs-jp diff OLD NEW [--stop STOP ...] [--moved-threshold M] [--format text|json]
                     [--lang en|ja]
```

二つのフィードを比べて、ダイヤ改正で乗客に見える差分を出します。停留所の
発車時刻（時刻変更・新設・廃止）、停留所の新設・廃止・名称変更、路線の
新設・廃止に加え、両方のフィードにある停留所がしきい値より長く動いたときも
示します。

`--moved-threshold` は距離のしきい値で、単位はメートル、既定は 50 です。
`stop_lat` / `stop_lon` をハバサイン距離で比べ、四捨五入して 0.1 m 単位にした
距離がこの値より大きい停留所を「移動した停留所」に出します。表示は停留所名、
停留所 ID、距離（メートル）です。座標が欠けている、数値でない、緯度が
-90〜90 の外、または経度が -180〜180 の外の停留所は距離を計算せず除きます。

`--format json` は一つの JSON オブジェクトを出します。`feed` がフィードの差分、
`stops` が `--stop` ごとの時刻表差分です。`--stop` を付けないときは `stops` は
空の配列です。既定の `--format text` は英語（`--lang en`）または日本語
（`--lang ja`）のテキストです。

```console
$ gtfs-jp diff old/ new/ --lang ja
$ gtfs-jp diff old/ new/ --stop ST_EKI --moved-threshold 100 --format json
```
