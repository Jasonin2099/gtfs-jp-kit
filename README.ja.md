# gtfs-jp-kit

[英語版 / English](README.md)

GTFS-JP のチェックと、日本のバス停に掲示されているような時刻表を出す Python
ツールです。依存ライブラリはありません。ここでは `gtfs-jp diff` の
`--moved-threshold` と `--format json` を説明します。ほかのコマンドは
[README.md](README.md) を参照してください。

## `gtfs-jp diff`

```console
gtfs-jp diff OLD NEW [--stop STOP ...] [--moved-threshold M] [--format text|json]
                     [--lang en|ja]
```

二つのフィードを比べて、ダイヤ改正で乗客に見える差分を出します。停留所の
発車時刻（時刻変更・新設・廃止）、停留所の新設・廃止・名称変更、路線の
新設・廃止、運賃の新設・廃止・変更（fare_id ごとの price、currency_type、
ic_price）に加え、両方のフィードにある停留所がしきい値より長く動いたときも
示します。fare_attributes.txt が無い、または空のフィードは運賃なしとして扱います。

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
