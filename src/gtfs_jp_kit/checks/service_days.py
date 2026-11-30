"""Checks on service days (calendar.txt / calendar_dates.txt)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

from ..calendar import ServiceCalendar
from ..feed import Feed
from ..findings import Finding
from ..holidays import FIRST_YEAR, LAST_YEAR, japanese_holidays

_WD_JA = "月火水木金土日"
_WEEKDAYS = {0, 1, 2, 3, 4}


def _weekday_holidays(start: date, end: date) -> list[tuple[date, str]]:
    out = []
    for year in range(max(start.year, FIRST_YEAR), min(end.year, LAST_YEAR) + 1):
        for d, name in japanese_holidays(year).items():
            if start <= d <= end and d.weekday() in _WEEKDAYS:
                out.append((d, name))
    return out


def holidays(feed: Feed) -> Iterator[Finding]:
    """National holidays on Monday-Friday where weekday services run as usual.

    Only services whose weekly pattern has weekdays but not Sunday count (a
    平日 timetable, not an every-day one). A holiday is "handled" when none of
    them runs or calendar_dates.txt has any row for that date.
    """
    cal = ServiceCalendar(feed)
    weekday_services = sorted(
        sid for sid, (days, _, _) in cal.weekly.items() if days & _WEEKDAYS and 6 not in days
    )
    period = cal.period()
    if not weekday_services or period is None:
        return
    exception_days = {d for dates in (*cal.added.values(), *cal.removed.values()) for d in dates}
    handled: list[date] = []
    missing: list[tuple[date, str, list[str]]] = []
    for d, name in _weekday_holidays(*period):
        running = [s for s in weekday_services if cal.runs_on(s, d)]
        if not running or d in exception_days:
            handled.append(d)
        else:
            missing.append((d, name, running))
    if not missing:
        return
    if handled:
        example = handled[0].isoformat()
        for d, name, running in missing:
            ids = ", ".join(running)
            yield Finding(
                "holiday-not-in-calendar-dates",
                "warning",
                f"{d.isoformat()} ({name}, {d.strftime('%a')}) is a national holiday, but "
                f"weekday service {ids} runs as usual and calendar_dates.txt has no row for it, "
                f"while other holidays (e.g. {example}) have one",
                f"{d.isoformat()}（{_WD_JA[d.weekday()]}・{name}）は祝日ですが、平日の運行区分 "
                f"{ids} がそのまま運行し、calendar_dates.txt にこの日付の行がありません"
                f"（他の祝日、例えば {example} には設定があります）",
                file="calendar_dates.txt",
                spec="calendar_dates.txt",
            )
    else:
        shown = ", ".join(d.isoformat() for d, _, _ in missing[:5])
        more = f" (+{len(missing) - 5})" if len(missing) > 5 else ""
        yield Finding(
            "holidays-run-weekday-service",
            "info",
            f"weekday services run on all {len(missing)} national holidays in the service "
            f"period ({shown}{more}); if holidays use the 日祝 / 土休日 timetable or have no "
            "service, add calendar_dates.txt rows for them",
            f"サービス期間中の祝日 {len(missing)} 日（{shown}{more}）すべてで平日の運行区分が"
            "運行します。祝日を日祝・土休日ダイヤで運行する場合や運休する場合は、"
            "calendar_dates.txt に設定します",
            file="calendar_dates.txt",
            spec="calendar_dates.txt",
        )
