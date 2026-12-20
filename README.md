# gtfs-jp-kit

[![ci](https://github.com/Jasonin2099/gtfs-jp-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/Jasonin2099/gtfs-jp-kit/actions/workflows/ci.yml)

GTFS-JP profile checks and Japanese-style timetables for GTFS feeds, in pure
Python with no dependencies.

- **`gtfs-jp check`** checks the rules that the Japanese national profile
  ([GTFS-JP v4](https://www.mlit.go.jp/commmmons/document/007/), MLIT, March 2026)
  adds on top of GTFS: required files and fields, `ja-Hrkt` readings in
  translations.txt, 法人番号 agency IDs, `Asia/Tokyo`, yen fares, national
  holidays missing from calendar_dates.txt, and the former v3 extension files. Messages in English or Japanese, text or JSON.
- **`gtfs-jp timetable stop`** prints a stop timetable the way it is posted at
  a Japanese bus stop: one row per hour, minutes per day type
  (平日 / 土曜 / 日曜・祝日), marks for other destinations and
  `jp_trip_desc_symbol`, as text, Markdown, CSV or printable HTML.
- **`gtfs-jp timetable route`** prints a route timetable (stops × trips).
- **`gtfs-jp diff`** shows what a timetable revision (ダイヤ改正) changes for
  passengers: departures moved, added or removed at a stop, stops renamed,
  stops that moved by more than a set distance, routes added or removed.
  Text or JSON.
- **`gtfs-jp info`** summarizes a feed.

```console
$ pip install git+https://github.com/Jasonin2099/gtfs-jp-kit
$ gtfs-jp check feed.zip --lang ja
$ gtfs-jp timetable stop feed.zip 東西駅前 --format md --lang ja
```

```markdown
| 時 | 平日 | 土曜 | 日曜・祝日 |
|---:|:---|:---|:---|
| 7 | み05 10 40 | 40 |  |
| 8 | み05 病20 |  |  |
| 9 | 20 | 20 | 20 |

- 無印：1 市民病院行き
- み：2 みどり団地行き
- 病: 市民病院 正面玄関まで乗り入れ
```

(Output from the fictional test feed in `tests/fixtures/tozai`.)

## Usage

```console
gtfs-jp check FEED [--profile v4|v3] [--lang en|ja] [--format text|json|markdown|sarif]
                   [--select GROUP,GROUP] [--min-severity info|warning|error]
                   [--ignore CODE,CODE] [--strict]
gtfs-jp info FEED [--lang en|ja] [--format text|json]
gtfs-jp timetable stop FEED STOP [--date YYYYMMDD | --days weekday,saturday,sunday]
                                 [--route ROUTE_ID] [--format text|md|csv|html] [--lang en|ja]
                                 [--wrap-midnight] [--mark-ends] [--translate LANG]
gtfs-jp timetable route FEED ROUTE_ID [--direction 0|1] [--date YYYYMMDD | --day weekday]
                                      [--format text|md|csv|html] [--lang en|ja]
                                      [--wrap-midnight] [--no-marks] [--page-size N]
                                      [--translate LANG]
gtfs-jp diff OLD NEW [--stop STOP ...] [--moved-threshold M] [--format text|json]
                     [--lang en|ja]
```

`--profile v3` checks a feed made for GTFS-JP v3 (標準的なバス情報フォーマット
第 3 版) against the v3 file and field table instead of v4: shapes.txt,
location_type, feed dates and feed_version are optional, nothing is 推奨, and
agency_jp.txt / office_jp.txt / pattern_jp.txt are not reported as leftovers.
Value rules (`ja`, `Asia/Tokyo`, `JPY`, readings) are the same, because v3 fixes
those values too. See [docs/rules.md](docs/rules.md#profiles).

Times after midnight keep GTFS service-day hours (24:30) by default;
`--wrap-midnight` prints them as 00:30 while keeping them at the end of the day.
`--mark-ends` adds the first and last departure (始発 / 最終) of each column to
the legend and underlines them in HTML (a double underline for the last one).

In a route timetable, a stop that a trip passes without stopping is shown as
レ: either its stop_times row has `pickup_type=1` and `drop_off_type=1`, or the
trip leaves the stop out while another trip of the table serves it between the
same two stops. A stop the trip leaves out because it runs another way (a
branch) is shown as ‖ (does not run via), as in Japanese railway timetables.
Stops before a trip's first or after its last stop stay empty. `--no-marks`
leaves all skipped stops empty. `--page-size N` splits a long route timetable
into pages of N trips with every stop on each page (titles get "1/3" etc.; in
HTML each page starts on a new sheet when printed). CSV output stays one table.

`--translate en` uses the English names from translations.txt for stops,
routes, headsigns and `jp_trip_desc` (any language tag works, e.g. `ja-Hrkt`
for readings). A translation for one record wins over one for a field value;
names without a translation stay as they are. `--lang` still sets the labels,
so `--lang en --translate en` gives an all-English timetable, and the STOP
argument is matched against the original stop_name.

When the feed has frequencies.txt, timetables use it automatically. A trip
with `exact_times=1` is a compressed timetable: stop_times are the first run,
and later runs start every `headway_secs` from `start_time` until `end_time`
(exclusive), including hours past midnight (`24:10`). Those runs appear as
ordinary minutes (stop timetable) or columns (route timetable). A trip with
`exact_times=0` or empty keeps a headway and has no posted clock time, so
the stop timetable shows `~10` in every hour of the window (legend: every
10 min / 約10分間隔) and the route timetable shows one column whose cells
are the service span at that stop (`07:00-09:00`). Travel time between
stops comes from the differences in stop_times. Several windows on one trip
are applied in start-time order. Feeds without frequencies.txt are unchanged.
`gtfs-jp check` reports a frequencies.txt `trip_id` that is not in trips.txt.

`gtfs-jp diff` lists stops that are in both feeds and moved by more than
`--moved-threshold` metres (default 50), with the stop id, name and distance.
A stop with a missing coordinate, a non-numeric one, or a latitude or
longitude outside the valid range is left out. `--format json` prints one
JSON object: the feed diff, and a `stops` list with one entry per `--stop`
timetable diff. The default format is text.

`FEED` is a GTFS zip or a directory. `STOP` is a stop_id, a station
(its platforms are included) or an exact stop_name. `check` exits with 1 when
there are errors (or warnings with `--strict`), so it can gate CI.

In GitHub Actions, the Markdown report can go straight into the job summary:

```yaml
- run: pip install git+https://github.com/Jasonin2099/gtfs-jp-kit
- run: gtfs-jp check gtfs/ --lang ja --format markdown >> "$GITHUB_STEP_SUMMARY"
```

or into GitHub code scanning as SARIF, so findings show up as annotations on
the feed files (`security-events: write` permission needed):

```yaml
- run: gtfs-jp check gtfs/ --format sarif > gtfs-jp.sarif || true
- uses: github/codeql-action/upload-sarif@v4
  with:
    sarif_file: gtfs-jp.sarif
    category: gtfs-jp
```

Run it from the repository root with a relative feed path: SARIF locations
use the path as given (`gtfs/stops.txt`, line numbers from the CSV). Findings
in a ZIP point at the archive, with the file and line in the message; a
missing file has no line to point at.

Every check code is listed in [docs/rules.md](docs/rules.md) with the part of
the specification it comes from. The checks are in six groups (`structure`,
`values`, `references`, `service-days`, `translations`, `legacy`, the sections
of that page); `--select translations` runs only the readings and English
names checks, for example while those are being fixed.

From Python:

```python
from gtfs_jp_kit import load_feed
from gtfs_jp_kit.checks import run_checks
from gtfs_jp_kit.timetable import stop_timetable

feed = load_feed("feed.zip")
errors = [f for f in run_checks(feed) if f.severity == "error"]
tt = stop_timetable(feed, "東西駅前", lang="ja")
```

## Related projects / why this exists

Good tools already exist, and this project tries not to duplicate them:

- [MobilityData/gtfs-validator](https://github.com/MobilityData/gtfs-validator)
  is the reference validator for GTFS itself. It does not know the GTFS-JP
  profile (for example that translations.txt and `ja-Hrkt` readings are
  required). Run it first; gtfs-jp-kit only checks the Japanese layer.
- [gtfs-analyzer](https://github.com/ttezer/gtfs-analyzer) (Rust/WASM, browser)
  includes a GTFS-JP v3/v4 profile. gtfs-jp-kit is the small pip-installable
  equivalent for Python pipelines, notebooks and CI, with Japanese messages.
- [gtfs-semantic-diff](https://github.com/niyalist/gtfs-semantic-diff) does a full
  semantic diff of two feeds. `gtfs-jp diff` is intentionally narrow: the
  per-stop view needed for a 改正のお知らせ.
- [gtfs-to-html](https://github.com/BlinkTagInc/gtfs-to-html) (Node.js) builds
  route timetables for websites. gtfs-jp-kit adds the Japanese bus-stop layout
  (hour rows × day types, destination marks).
- [gtfs-kit](https://pypi.org/project/gtfs-kit/) and
  [partridge](https://github.com/remix/partridge) are pandas-based GTFS
  analysis libraries. gtfs-jp-kit uses only the standard library so that it
  installs anywhere, including small CI images.
- [GTFS-JP作成ツール（西沢ツール）](https://gtfs-gis.jp/gtfs/) creates GTFS-JP
  from Excel; gtfs-jp-kit is meant for checking and presenting the result.

## 日本語

gtfs-jp-kit は、GTFS データを「標準的なバス情報フォーマット」の後継である
**公共交通運行情報標準データ仕様（GTFS-JP）第 4 版**の観点でチェックし、
日本のバス停に掲示されているような時刻表を出力する Python ツールです。
依存ライブラリはありません。

- `gtfs-jp check`：GTFS-JP 独自の必須ファイル・必須項目、読み仮名（ja-Hrkt）、
  法人番号の検査用数字、`Asia/Tokyo`、円単位の運賃、calendar_dates.txt の祝日設定漏れ、第 3 版拡張ファイル
  （agency_jp.txt など）の参照整合性を確認します。`--lang ja` で日本語表示。
  第 3 版向けに作ったデータは `--profile v3` で第 3 版の必須・任意の区分で確認できます。
  `--select translations` のように、チェックのグループ（`structure`・`values`・
  `references`・`service-days`・`translations`・`legacy`）を絞って実行できます。
  `--format sarif` で GitHub のコードスキャンに渡せば、指摘がフィードのファイルの該当行に表示されます。
- `gtfs-jp timetable stop`：時ごとの行 × 平日・土曜・日曜祝日の列で停留所時刻表を
  作ります。行先違いと `jp_trip_desc_symbol` は記号と凡例で示します。
  テキスト・Markdown・CSV・印刷向け HTML に対応。`--mark-ends` で列ごとの始発・最終を
  凡例に示し、HTML では下線（最終は二重下線）で強調します。
- `gtfs-jp timetable route`：路線時刻表（停留所 × 便）。通過する停留所は「レ」
  （stop_times で `pickup_type=1` かつ `drop_off_type=1`、または同じ区間を走る別の便が
  停車する停留所を飛ばしている場合）、別の経路を走って経由しない停留所は「‖」で示します。
  始発前・終着後の停留所は空欄です。`--no-marks` で記号を出さずに空欄にします。
  `--page-size N` で N 便ごとのページに分けます（各ページに全停留所。HTML は印刷時にページごとに改ページ。CSV は分けません）。
- 時刻表の `--translate en`：停留所名・路線名・行先・`jp_trip_desc` を translations.txt の
  英語名に置き換えます（`ja-Hrkt` など他の言語タグも可）。翻訳のない名前はそのまま。
  見出しなどの表示言語は `--lang` で別に指定します（`--lang en --translate en` で英語の時刻表）。
- frequencies.txt があるフィードでは、時刻表が自動で使います。`exact_times=1` は
  等間隔の確定ダイヤで、stop_times が最初の便、以降は `start_time` から `headway_secs`
  ごと（`end_time` は含まない。24:10 のような深夜も可）に展開し、停留所時刻表では分、
  路線時刻表では列として出します。`exact_times=0` または空欄は発車時刻が定まらない
  等間隔運行なので、停留所時刻表ではその時間帯の各時に `~10`（凡例は約10分間隔）、
  路線時刻表では停留所ごとの運行時間帯（`07:00-09:00`）を1列で示します。停留所間の
  所要時間は stop_times の差です。1つの trip に複数の時間帯があっても開始時刻順に扱います。
  frequencies.txt がないフィードの出力は変わりません。`gtfs-jp check` は trips.txt にない
  `trip_id` を報告します。
- `gtfs-jp diff`：ダイヤ改正で停留所の発車時刻がどう変わるか（時刻変更・新設・廃止）、
  停留所名の変更、しきい値を超えて移動した停留所、路線の新設・廃止を表示します。
  `--moved-threshold` は距離のしきい値（メートル、既定 50）です。座標が欠けている、
  数値でない、または緯度・経度の範囲外の停留所は除きます。`--format json` で
  フィードの差分と `--stop` ごとの時刻表差分を一つの JSON にします（既定は text）。

GTFS 本体の検証は [MobilityData の GTFS Validator](https://github.com/MobilityData/gtfs-validator)
に任せ、このツールは日本向けの規定だけを扱います。チェック項目と仕様書の該当箇所は
[docs/rules.md](docs/rules.md) を参照してください。

テスト用データ `tests/fixtures/tozai` は、仕様書の記載例に出てくる架空の「東西市」を
もとにした架空のデータです。実在の事業者・停留所とは関係ありません。

## License

MIT. The GTFS-JP specification is published by 国土交通省 (MLIT); this project
only refers to it.
