from gtfs_jp_kit.checks import run_checks, structure


def codes(findings, severity=None):
    return sorted({f.code for f in findings if severity in (None, f.severity)})


def test_fixture_has_no_errors(tozai):
    found = run_checks(tozai)
    assert [f for f in found if f.severity == "error"] == []


def test_missing_required_files(make_feed):
    feed = make_feed(translations=None, fare_attributes=None)
    found = list(structure.required_files(feed))
    assert {f.file for f in found if f.code == "missing-required-file"} == {
        "translations.txt",
        "fare_attributes.txt",
    }


def test_required_file_with_only_a_header(make_feed):
    feed = make_feed(fare_attributes="fare_id,price,currency_type,payment_method,transfers\n")
    found = [f for f in structure.required_files(feed) if f.code == "missing-required-file"]
    assert [f.file for f in found] == ["fare_attributes.txt"]
    assert "no rows" in found[0].message


def test_header_only_feed_info_is_reported_once(make_feed):
    feed = make_feed(
        feed_info="feed_publisher_name,feed_publisher_url,feed_lang,feed_start_date,feed_end_date,feed_version\n"
    )
    found = [f for f in structure.required_files(feed) if f.code == "missing-required-file"]
    assert found == []
    assert "feed-info-rows" in {f.code for f in run_checks(feed)}


def test_calendar_needs_one_of_two(make_feed):
    assert "missing-calendar" not in codes(structure.required_files(make_feed(calendar=None)))
    feed = make_feed(calendar=None, calendar_dates=None)
    assert "missing-calendar" in codes(structure.required_files(feed), "error")


def test_fare_rules_required_for_multiple_fares(make_feed):
    fares = "fare_id,price,currency_type,payment_method,transfers\nA,200,JPY,0,0\nB,300,JPY,0,0\n"
    feed = make_feed(fare_attributes=fares, fare_rules=None)
    assert "missing-fare-rules" in codes(structure.conditional_files(feed), "error")
    flat = "fare_id,price,currency_type,payment_method,transfers\nA,200,JPY,0,0\n"
    assert "missing-fare-rules" not in codes(
        structure.conditional_files(make_feed(fare_attributes=flat, fare_rules=None))
    )


def test_shapes_required_with_continuous_stops(make_feed):
    routes = (
        "route_id,agency_id,route_short_name,route_long_name,route_type,continuous_pickup\n"
        "R1,A,1,線,3,0\n"
    )
    assert "missing-shapes" in codes(structure.conditional_files(make_feed(routes=routes)), "error")


def test_required_field_rows(make_feed):
    stops = "stop_id,stop_name,stop_lat,stop_lon\nS1,駅前,36.1,138.2\nS2,,36.1,138.2\n"
    found = list(structure.required_fields(make_feed(stops=stops)))
    missing_col = [f for f in found if f.code == "missing-required-field"]
    assert [f.field for f in missing_col] == ["location_type"]
    empty = [f for f in found if f.code == "empty-required-field"]
    assert [(f.field, f.line) for f in empty] == [("stop_name", 3)]


def test_unneeded_default_lang(make_feed):
    info = (
        "feed_publisher_name,feed_publisher_url,feed_lang,default_lang,feed_start_date,"
        "feed_end_date,feed_version\nX,https://example.jp,ja,ja,20260101,20261231,1\n"
    )
    assert codes(structure.unneeded_fields(make_feed(feed_info=info))) == ["unneeded-field"]


def test_flex_files(make_feed, tozai):
    assert list(structure.flex_files(tozai)) == []
    feed = make_feed(booking_rules="booking_rule_id,booking_type\nB1,1\n")
    found = list(structure.flex_files(feed))
    assert [(f.code, f.severity, f.file) for f in found] == [
        ("flex-not-accepted-by-google", "info", "booking_rules.txt")
    ]


def test_flex_stop_times_columns(make_feed):
    st = "trip_id,stop_sequence,location_group_id,arrival_time,departure_time,stop_id\nT1,1,G1,,,\n"
    found = list(structure.flex_files(make_feed(stop_times=st)))
    assert len(found) == 1 and "location_group_id" in found[0].message
    empty = "trip_id,stop_sequence,location_id,stop_id\nT1,1,,S1\n"
    assert list(structure.flex_files(make_feed(stop_times=empty))) == []


def test_encoding(make_feed):
    assert codes(structure.encoding(make_feed())) == []

    sjis = make_feed()
    sjis._raw["stops.txt"] = "stop_id,stop_name,stop_lat,stop_lon\nS1,市役所前,35,139\n".encode(
        "cp932"
    )
    found = list(structure.encoding(sjis))
    assert [(f.code, f.file, f.line) for f in found] == [("not-utf8", "stops.txt", 0)]
    assert "Shift_JIS" in found[0].message
    assert sjis["stops"].rows[0]["stop_name"] == "市役所前"

    broken = make_feed()
    broken._raw["stops.txt"] = (
        "stop_id,stop_name,stop_lat,stop_lon\nS1,市役所前,35,139\n".encode()
        + b"S2,\xff\xfe,35,139\n"
    )
    found = list(structure.encoding(broken))
    assert [(f.code, f.file, f.line) for f in found] == [("not-utf8", "stops.txt", 3)]
    # The valid rows keep their text instead of being read as cp932.
    assert broken["stops"].rows[0]["stop_name"] == "市役所前"


def test_encoding_utf8_that_also_decodes_as_cp932(make_feed):
    # Much UTF-8 Japanese is also valid cp932; one bad byte must not turn the
    # whole file into mojibake or be reported as Shift_JIS.
    feed = make_feed()
    raw = feed._raw["agency.txt"]
    feed._raw["agency.txt"] = raw + b"\xff\n"
    found = list(structure.encoding(feed))
    assert [(f.code, f.file) for f in found] == [("not-utf8", "agency.txt")]
    assert "invalid" in found[0].message
    assert feed["agency"].rows[0]["agency_name"] == raw.decode().splitlines()[1].split(",")[1]


def test_encoding_line_with_bom():
    from gtfs_jp_kit.feed import detect_encoding

    assert detect_encoding(b"\xef\xbb\xbfa,b\r\nc,d\r\n\xff") == ("invalid", 3)
