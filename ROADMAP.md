# Roadmap

Small, self-contained items. Each one should be a single pull request with tests.

## Checks

- [x] `--profile v3` that applies the GTFS-JP v3 required/optional table instead of v4
- [x] attributions.txt: one of is_producer / is_operator / is_authority must be 1 (条件付必須)
- [x] agency_url / feed_publisher_url: http(s) URL format
- [x] agency_phone: Japanese phone number format (half-width, digit count; missing hyphens are info per §4.13; also attribution_phone)
- [x] stops.txt: platform_code without 番線 / のりば words, half-width hint; stop_name without platform numbers
- [x] stops.txt: coordinates inside Japan's bounding box (catch swapped lat/lon)
- [x] stops.txt: same stop_name with different readings across rows (warning within one station, info elsewhere)
- [x] translations.txt: duplicate primary keys
- [x] translations.txt: half-width katakana in readings (info, suggests hiragana; not a spec rule)
- [x] translations.txt: English stop names that look translated instead of romanized (e.g. "Primary school"; info, a fixed list of words)
- [x] routes.txt: jp_parent_route_id usage notes (v1/v2 vs v3/v4 meaning; a note in docs/rules.md, no check, since a value alone does not show which edition it was written for)
- [x] trips.txt: jp_trip_desc_symbol set without jp_trip_desc
- [x] fare_attributes.txt: payment_method / transfers enum values (also transfer_duration, ic_price)
- [x] fare_rules.txt: references to unknown fare_id / route_id / zone
- [x] calendar_dates.txt: national holidays not handled when weekday service runs on them (warning when other holidays are handled, else one info; built-in holiday table 2000–2099)
- [x] feed_info.txt: feed_version without a date (info; the spec recommends ダイヤ改正日 + 管理コード, e.g. `20250401_0003`, not a fixed format)
- [x] Fares V2 (任意): minimal referential checks for fare_products / fare_leg_rules (also fare_transfer_rules, fare_leg_join_rules, timeframes, stop_areas, route_networks) — `fares-v2-reference`
- [x] Flex (任意): note that Google 乗換案内 does not accept Flex files (as of 2025-12) — info `flex-not-accepted-by-google`
- [x] `--select` to run only some rule groups (the six sections of docs/rules.md)
- [x] SARIF output for GitHub code scanning (`--format sarif`; checked against the SARIF 2.1.0 schema)
- [x] Markdown report output for pull request comments

## Timetables

- [x] Option to show 24:xx / 25:xx as 0:xx / 1:xx (next day)
- [ ] Group by direction / boarding platform (のりば) at large stations
- [ ] Vertical (tategaki) friendly HTML variant
- [x] Highlight first and last departures (始発 / 最終) — `--mark-ends`
- [x] Route timetable: mark stops where a trip passes without stopping (レ; ‖ for stops on another way) — on by default, `--no-marks`
- [x] Route timetable: split into pages of N trips — `--page-size N`
- [ ] Use the ja-Hrkt / en translations for an English or ruby-annotated timetable
- [x] English timetables that use translated stop and headsign names — `--translate en` (labels stay on `--lang`)
- [x] Frequency-based trips (frequencies.txt)
- [ ] Batch mode: one HTML file per stop with an index page

## Diff

- [ ] Diff route timetables
- [x] Detect stops that moved by more than N metres
- [ ] Fare changes (price per fare_id)
- [x] JSON output for diffs

## Project

- [ ] Publish to PyPI
- [ ] Docs site with examples
- [ ] Benchmark on a large feed (100k+ stop_times) and stream stop_times if needed
- [x] Type-check with mypy in CI (`mypy --strict` on src/)
