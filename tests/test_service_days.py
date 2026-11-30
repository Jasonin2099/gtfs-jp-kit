from gtfs_jp_kit.checks import service_days

CAL = "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
WEEK = CAL + "WD,1,1,1,1,1,0,0,{0},{1}\nSU,0,0,0,0,0,0,1,{0},{1}\n"


def found(make_feed, calendar, dates):
    feed = make_feed(calendar=calendar, calendar_dates="service_id,date,exception_type\n" + dates)
    return list(service_days.holidays(feed))


def test_fixture_clean(tozai):
    assert list(service_days.holidays(tozai)) == []


def test_missed_substitute_holiday(make_feed):
    # 2027-03-21 (春分の日) is a Sunday; the feed handles 2027-02-23 but not the 振替休日.
    out = found(
        make_feed,
        WEEK.format("20270201", "20270331"),
        "WD,20270211,2\nSU,20270211,1\nWD,20270223,2\nSU,20270223,1\n",
    )
    assert [(f.code, f.severity) for f in out] == [("holiday-not-in-calendar-dates", "warning")]
    assert "2027-03-22" in out[0].message and "振替休日" in out[0].message_ja


def test_no_holidays_handled_is_one_info(make_feed):
    out = found(make_feed, WEEK.format("20261001", "20270331"), "")
    assert [(f.code, f.severity) for f in out] == [("holidays-run-weekday-service", "info")]
    assert "all 8 national holidays" in out[0].message and "(+3)" in out[0].message


def test_removed_without_replacement_counts_as_handled(make_feed):
    # A weekday-only route that simply does not run on holidays (土日祝運休).
    cal = CAL + "WD,1,1,1,1,1,0,0,20261101,20261130\n"
    assert found(make_feed, cal, "WD,20261103,2\nWD,20261123,2\n") == []


def test_every_day_service_ignored(make_feed):
    cal = CAL + "ALL,1,1,1,1,1,1,1,20261101,20261130\n"
    assert found(make_feed, cal, "") == []
