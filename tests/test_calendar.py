from datetime import date

from gtfs_jp_kit.calendar import ServiceCalendar
from gtfs_jp_kit.checks import run_checks


def test_active_with_holiday_exception(tozai):
    cal = ServiceCalendar(tozai)
    assert cal.active(date(2026, 11, 24)) == {"WD"}  # Tuesday
    assert cal.active(date(2026, 11, 23)) == {"SU"}  # Monday, 勤労感謝の日
    assert cal.active(date(2026, 11, 28)) == {"SA"}
    assert cal.active(date(2027, 5, 1)) == set()  # after the feed


def test_period_and_day_types(tozai):
    cal = ServiceCalendar(tozai)
    assert cal.period() == (date(2026, 10, 1), date(2027, 3, 31))
    assert cal.day_type_services("weekday") == {"WD"}
    assert cal.day_type_services("sunday") == {"SU"}


def test_calendar_dates_only(make_feed):
    dates = "service_id,date,exception_type\nX,20261107,1\nX,20261114,1\nX,20261108,1\n"
    cal = ServiceCalendar(make_feed(calendar=None, calendar_dates=dates))
    assert cal.day_type_services("saturday") == {"X"}
    assert cal.dates("X")[0] == date(2026, 11, 7)


CAL_HEAD = (
    "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
)


def test_end_date_9999_does_not_overflow(make_feed):
    calendar = CAL_HEAD + "WD,1,1,1,1,1,0,0,20260401,99991231\n"
    feed = make_feed(calendar=calendar, calendar_dates=None)
    cal = ServiceCalendar(feed)
    assert cal.period() == (date(2026, 4, 1), date(9999, 12, 31))  # a Friday
    run_checks(feed)  # used to raise OverflowError in service_days.holidays


def test_bounds_match_dates(make_feed):
    calendar = CAL_HEAD + (
        "A,0,0,0,0,0,1,0,20261101,20261130\n"  # Saturdays; the first one removed
        "B,1,0,0,0,0,0,0,20261103,20261105\n"  # no Monday in range: runs only on its added date
        "C,0,0,0,0,0,0,0,20261101,20261130\n"  # no weekdays at all
    )
    dates = (
        "service_id,date,exception_type\n"
        "A,20261107,2\nA,20261228,1\n"
        "B,20261210,1\n"
        "C,20261111,1\nC,20261111,2\n"  # added and removed: does not run
    )
    cal = ServiceCalendar(make_feed(calendar=calendar, calendar_dates=dates))
    for sid in ("A", "B", "C"):
        listed = cal.dates(sid)
        assert cal.bounds(sid) == ((listed[0], listed[-1]) if listed else None)
    assert cal.bounds("A") == (date(2026, 11, 14), date(2026, 12, 28))
    assert cal.period() == (date(2026, 11, 14), date(2026, 12, 28))
