# Check rules / チェック項目

All rules come from 国土交通省「公共交通運行情報標準データ仕様（GTFS-JP）」第 4.0 版
(March 2026). "§8.2" is the file list, "参考1" the former v3 extensions and
"参考3" the table of differences from the international GTFS reference.
Only rules that are specific to GTFS-JP are checked; run the
[MobilityData GTFS validator](https://github.com/MobilityData/gtfs-validator)
for plain GTFS validity.

Severity: **error** = breaks a 必須 / 禁止 rule; **warning** = very likely wrong
or against a [JP] value rule; **info** = 推奨 items and notes.

Each section below is one rule group. `gtfs-jp check --select values,translations`
runs only those groups (default: all); `--ignore CODE` drops single codes.
各セクションが 1 つのグループです。`--select` で実行するグループを指定できます（既定は全部）。

## Profiles

`--profile v4` (default) uses the tables above. `--profile v3` uses the
"JP v3 区分" columns of 国土交通省「公共交通運行情報標準データ仕様（GTFS-JP）と
標準的なバス情報フォーマット第３版（GTFS-JP v3）等との差分について」(March 2026),
§3.1 (files) and §3.2 (fields):

| | v4 | v3 |
|---|---|---|
| Required files | same 8 files + calendar / calendar_dates | same |
| shapes.txt | 条件付必須 / recommended (`missing-shapes`) | 任意 (not reported) |
| attributions.txt, transfers.txt | 推奨 (`missing-recommended-file`) | not defined / 任意 |
| Extra required fields | feed_lang, feed_start_date, feed_end_date, feed_version, agency_id, agency_lang, stop_name, stop_lat, stop_lon, location_type, routes.agency_id | feed_lang, agency_id, agency_lang, stop_name, stop_lat, stop_lon, routes.agency_id |
| 推奨 fields (`recommended-field-empty`) | see `spec.RECOMMENDED_FIELDS` | none (v3 has no 推奨) |
| 不要 fields (`unneeded-field`) | default_lang, tts_stop_name, stop_timezone | stop_timezone, wheelchair_boarding, fare_rules.contains_id |
| agency_jp / office_jp / pattern_jp (`v3-extension-file`) | info: no longer needed | part of the spec, not reported (references are still checked) |
| English translations (`english-missing`) | 推奨 | 任意 (not reported) |

v3 marks feed_lang, agency_timezone, agency_lang, route_type and currency_type
as 固定 (required with a fixed value), and makes `ja-Hrkt` readings in
translations.txt 必須 (v3 §2-14-1), so the value and reading rules are the
same in both profiles.

## Files and fields (structure)

Group / グループ: `structure` (`--select structure`)

| Code | Severity | Rule |
|---|---|---|
| `not-utf8` | error | every .txt file is UTF-8 (§3.3); says whether it was saved as Shift_JIS (cp932) or has invalid bytes, and the line of the first one |
| `missing-required-file` | error | feed_info, agency, stops, routes, trips, stop_times, fare_attributes and translations are 必須 (§8.2); a file with only its header row counts as missing (e.g. fare_attributes.txt, which §8.2 asks for even when every service is free); a header-only feed_info.txt is left to `feed-info-rows` |
| `missing-calendar` | error | calendar.txt or calendar_dates.txt must exist |
| `missing-recommended-file` | info | attributions.txt and transfers.txt are 推奨 |
| `missing-fare-rules` | error | fare_rules.txt is required unless there is a single flat fare |
| `missing-shapes` | error / info | shapes.txt is required with continuous pickup/drop-off (フリー乗降), otherwise recommended |
| `missing-levels` | error | levels.txt is required when pathways.txt has elevators |
| `forbidden-file` | error | networks.txt / route_networks.txt are forbidden when routes.txt uses network_id |
| `missing-required-field` | error | a column that GTFS-JP makes 必須 is missing (参考3) |
| `empty-required-field` | error | a 必須 column is empty in a row |
| `recommended-field-empty` | info | a 推奨 column is missing or empty (counts per file) |
| `unneeded-field` | info | default_lang, tts_stop_name, stop_timezone are 不要 for domestic feeds |
| `flex-not-accepted-by-google` | info | the feed contains GTFS-Flex (location_groups.txt, location_group_stops.txt, locations.geojson, booking_rules.txt, or stop_times.txt rows with location_id / location_group_id). The spec keeps Flex 任意 because, as of the end of December 2025, Google 乗換案内 does not accept datasets that contain it (§8.2 「Flex 拡張」). Flex itself is not validated; use the MobilityData validator for that |

## Values ([JP] rules)

Group / グループ: `values` (`--select values`)

| Code | Severity | Rule |
|---|---|---|
| `feed-info-rows` | error | feed_info.txt has exactly one row |
| `feed-lang-not-ja` | error | feed_lang is `ja` |
| `bad-date` | error | feed_start_date / feed_end_date are YYYYMMDD |
| `feed-period-reversed` | error | feed_start_date ≤ feed_end_date |
| `feed-version-no-date` | info | feed_version contains no date; the spec recommends combining the ダイヤ改正日 (YYYYMMDD) with a management code, version etc. (例「20250401_0003」) [JP]. Not a format rule: any value with a date passes (20250401, 2025/03/30, 2025.04.01, 2025年4月1日, 令和7年4月1日) |
| `service-outside-feed-period` | warning | a calendar.txt service does not overlap the feed validity period |
| `agency-timezone` | warning | agency_timezone is `Asia/Tokyo` |
| `agency-lang` | warning | agency_lang is `ja` |
| `agency-id-not-corporate-number` | info | agency_id should be the 13-digit 法人番号 (optionally `_N`) |
| `agency-id-check-digit` | warning | a 13-digit agency_id has a wrong 法人番号 check digit |
| `bad-phone` | warning | agency_phone and attribution_phone are dialable Japanese numbers: half-width only, no notes or hours in the field, 10 digits (11 for 0X0 / 0800) or `+81` without the leading 0 |
| `phone-no-hyphen` | info | a valid phone number written as digits only; §4.13 asks for half-width digits with hyphens (`03-5253-8111`). Not auto-fixed, since the hyphen positions depend on the area code |
| `bad-url` | error | agency_url, agency_fare_url, feed_publisher_url and feed_contact_url are http(s) URLs with a host (no missing scheme, spaces or full-width ASCII) |
| `route-text-color-missing` | error | route_text_color is set whenever route_color is set |
| `route-text-color-without-color` | error | route_text_color is empty whenever route_color is empty |
| `bad-color` | error | colors are 6 hex digits without `#` |
| `route-color-contrast` | warning | route_color / route_text_color contrast is below 3:1 |
| `fare-currency` | warning | currency_type is `JPY` |
| `fare-price-yen` | error | JPY prices are whole numbers (half-width digits) |
| `bad-fare-value` | error | payment_method is 0 (pay after boarding, on board) or 1 (pay before boarding, at a counter or machine) — not the bus 前払い / 後払い distinction; transfers is empty (unlimited), 0, 1 or 2; transfer_duration is whole seconds; ic_price is whole yen or -1 (fare_attributes.txt, §4.14). Full-width digits get a half-width hint |
| `zone-id-missing` | error | fare_rules.txt uses zones but stops have no zone_id |
| `platform-code-words` | warning | platform_code contains 「番線」「のりば」 or similar words; set only the number, letter or sign (stops.txt [国際]). The message suggests the value without them |
| `platform-code-full-width` | info | platform_code is full-width alphanumerics. Not a spec rule: a hint, since the spec examples and route planners use half-width |
| `stop-name-platform` | warning | the stop_name of a platform (location_type 0 or empty) contains a platform number such as 「1番のりば」「のりばA」「3番線」; it belongs in platform_code (stops.txt [Google]). Parenthesised sub-names like 「博多駅(JR)」 are not flagged |

## References

Group / グループ: `references` (`--select references`)

| Code | Severity | Rule |
|---|---|---|
| `attribution-role` | error | each attributions.txt row has is_producer, is_operator or is_authority = 1 (条件付必須) |
| `stop-outside-japan` | warning | stop coordinates are outside Japan (and a hint when lat/lon look swapped) |
| `fare-rule-reference` | error | fare_rules.txt refers to an unknown fare_id, route_id or zone |
| `trip-symbol-without-desc` | warning | jp_trip_desc_symbol is set but jp_trip_desc does not explain it |
| `fares-v2-reference` | error | a Fares V2 file (任意 in GTFS-JP v4) refers to an ID that is not defined: fare_products → rider_categories / fare_media; fare_leg_rules → fare_products, areas, timeframes and a network (routes.network_id or networks.txt); fare_leg_join_rules → networks, stops; fare_transfer_rules → fare_leg_rules.leg_group_id, fare_products; timeframes.service_id → calendar / calendar_dates; stop_areas → areas, stops; route_networks → networks, routes. Only the files that are present are read; how rules match legs and transfers is not checked (use the MobilityData validator for that). Note that, as of the end of December 2025, Google 乗換案内 does not read Fares V2, so fare_attributes.txt / fare_rules.txt are still needed |
| `frequency-unknown-trip` | error | frequencies.txt (任意) refers to a trip_id that is not in trips.txt. Other GTFS rules for that file (headway, overlapping windows) are left to the MobilityData validator; unusable rows are skipped when building a timetable |

## Service days (calendar_dates.txt)

Group / グループ: `service-days` (`--select service-days`)

The spec makes calendar_dates.txt 必須 when there is a timetable for 祝日,
お盆 or 年末年始, says the exception dates (祝日 etc.) must be updated every
year, and lists forgetting 「calendar_dates.txt の祝日等の設定」 as a thing to
check when a feed is extended (calendar_dates.txt 必須の条件; calendar.txt 補足;
feed_info.txt 補足 2, 例 3).
Holidays come from `gtfs_jp_kit.holidays` (2000–2099, 振替休日 and 国民の休日
included, the 2019–2021 special laws too; checked against the Cabinet Office
list up to 2027). 春分の日 / 秋分の日 after the last announced year use the usual
approximation and are not official.

Only national holidays on Monday–Friday and only "weekday" services (a
calendar.txt pattern with weekdays but no Sunday) are looked at. A holiday
counts as handled when none of those services runs on it, or when
calendar_dates.txt has any row for that date. Saturdays are not checked, since
operators differ on whether a Saturday holiday uses the 土曜 or 日祝 timetable;
some operators run the weekday timetable on holidays on purpose, hence the
info level when no holiday is handled at all.

| Code | Severity | Rule |
|---|---|---|
| `holiday-not-in-calendar-dates` | warning | a weekday national holiday on which weekday services run as usual and calendar_dates.txt has no row, while other holidays in the same feed are handled (typically a missed 振替休日 or 国民の休日, or holidays not updated for the next year) |
| `holidays-run-weekday-service` | info | weekday services run on every weekday national holiday in the service period (one finding listing the first dates); fine only if the operator really runs the weekday timetable on holidays |

## translations.txt

Group / グループ: `translations` (`--select translations`)

| Code | Severity | Rule |
|---|---|---|
| `translations-old-format` | error | the first-edition `trans_id` format is used |
| `translation-duplicate` | error | two rows share the GTFS primary key (table_name, field_name, language, record_id, record_sub_id, field_value); the message says whether the translations differ |
| `translation-unknown-table` | error | table_name is not a translatable file |
| `translation-feed-info-key` | error | feed_info translations must not set record_id / record_sub_id / field_value |
| `translation-key` | error | exactly one of record_id and field_value is set |
| `translation-sub-id` | error | stop_times translations by record_id need record_sub_id |
| `translation-unknown-record` | error | record_id does not exist in the target file |
| `translation-unused-value` | warning | no row matches field_value exactly, so the translation never applies |
| `reading-not-kana` | warning | a `ja-Hrkt` reading contains kanji, digits or Latin letters |
| `reading-half-width-kana` | info | a `ja-Hrkt` reading uses half-width katakana (ｼﾔｸｼｮ); the message suggests the hiragana form the spec's examples use. Hint only: the spec has no rule on half-width kana, and full-width katakana readings are not flagged |
| `reading-varies` | warning / info | one stop_name has different ja-Hrkt readings (readings drive 50音 search). Warning when the stops belong to one station (same parent_station), info otherwise, since different places with the same name can be read differently |
| `english-name-translated` | info | an English (`en`) stop_name translates a word instead of romanizing it (小学校 → "Primary School" rather than Shogakko). The spec's note under translations.txt asks for romaji that matches the announcements, so the message gives the romaji; it is only a hint because the stop sign or English announcement may use the translated wording. Checked for 小学校, 中学校, 高校, 大学, 市役所, 役場, 病院, 郵便局, 公園, 神社, 図書館, 公民館, 体育館, 交差点, 入口, 団地; 駅 is not checked ("Station" is usual) |
| `reading-missing` | error / warning | a Japanese name has no `ja-Hrkt` reading (error for stop_name, warning for agency, route, headsign names) |
| `english-missing` | info | names without an English (`en`) translation, which is 推奨 |

## GTFS-JP v3 / first-edition files (参考1)

Group / グループ: `legacy` (`--select legacy`)

| Code | Severity | Rule |
|---|---|---|
| `v3-extension-file` | info | agency_jp.txt, office_jp.txt, pattern_jp.txt are no longer needed in v4 |
| `v1-legacy-file` | warning | routes_jp.txt is from the first edition |
| `agency-jp-unknown-agency` | error | agency_jp.agency_id is not in agency.txt |
| `agency-jp-zip` | warning | agency_zip_number is 7 digits without a hyphen |
| `office-jp-name` | error | office_jp.office_name is required |
| `trip-unknown-office` | error | trips.jp_office_id is not in office_jp.txt |
| `trip-unknown-pattern` | warning | trips.jp_pattern_id is not in pattern_jp.txt (only when that file exists) |

## Notes

### routes.txt: jp_parent_route_id (v1/v2 vs v3/v4 meaning) / jp_parent_route_id の意味の違い

No check reads `jp_parent_route_id` for its meaning, because a value alone cannot
tell which edition it was written for. The field changed its role, so keep this
in mind when you read a feed, and when `v1-legacy-file`
points you at it (GTFS-JP 第 4.0 版, routes.txt 補足 6):

| What the row describes | First / second edition | Third edition and this spec (v4) |
|---|---|---|
| A route per via or short-turn variant (経由違いや途中止まりを別々に設定した経路) | `route_id` | `jp_pattern_id` (in trips.txt) |
| A line that groups the variants of one line name (路線名が同じなら経由違いや途中止まりをまとめた路線) | `jp_parent_route_id` | `route_id` |
| A direction or area that groups lines (路線をまとめた方面等) | none | `jp_parent_route_id` |

In v4 `jp_parent_route_id` is optional, a [JP] extension, and the value is an ID
you make up for the direction, or the direction name itself; bus on-board units
show it as the name that bundles routes (e.g. a 方面 name). The older wording
("the parent of the route: a line ID or line name") was the same in the second
and third editions even though the meaning had changed, and the 4.0 spec
rewrote it.

So a feed that still puts a line ID in `jp_parent_route_id` and splits one line
into several `route_id` values by via is written in the older meaning; in v4
those variants are one `route_id` with different `jp_pattern_id` values in
trips.txt.
