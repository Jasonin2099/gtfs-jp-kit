"""Japanese national holidays (国民の祝日・休日) for 2000-2099, without dependencies.

The dates follow 「国民の祝日に関する法律」 as amended up to 2018 (天皇誕生日
moved to 23 February from 2020) and the special laws for 2019 (即位), 2020 and
2021 (Olympic games). 振替休日 (art. 3-2) and 国民の休日 (art. 3-3) are included.

春分の日 and 秋分の日 are fixed each February for the following year by the
National Astronomical Observatory (暦要項). Years that are not announced yet use
the usual approximation, which matches every announced date from 2000 to 2027
but is not official, and the law itself can change. Check later years against
the Cabinet Office list (内閣府「国民の祝日について」) before relying on them.

>>> japanese_holidays(2026)[date(2026, 9, 22)]
'国民の休日'
>>> holiday_name(date(2027, 3, 22))
'振替休日'
>>> holiday_name(date(2026, 12, 1)) is None
True
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import cache

FIRST_YEAR, LAST_YEAR = 2000, 2099

# One-off holidays and the Olympic moves (特別措置法). Values replace the usual
# date of the named holiday in that year.
_SPECIAL = {
    2019: {date(2019, 5, 1): "天皇の即位の日", date(2019, 10, 22): "即位礼正殿の儀の行われる日"},
}
_MOVED = {
    2020: {
        "海の日": date(2020, 7, 23),
        "スポーツの日": date(2020, 7, 24),
        "山の日": date(2020, 8, 10),
    },
    2021: {
        "海の日": date(2021, 7, 22),
        "スポーツの日": date(2021, 7, 23),
        "山の日": date(2021, 8, 8),
    },
}


def _nth_monday(year: int, month: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(7 - first.weekday()) % 7 + 7 * (n - 1))


def _equinox(year: int, base: float) -> int:
    # Day of month, valid for 1980-2099 (e.g. 春分 base 20.8431, 秋分 base 23.2488).
    return int(base + 0.242194 * (year - 1980) - (year - 1980) // 4)


def _national(year: int) -> dict[date, str]:
    d: dict[date, str] = {
        date(year, 1, 1): "元日",
        _nth_monday(year, 1, 2): "成人の日",
        date(year, 2, 11): "建国記念の日",
        date(year, 3, _equinox(year, 20.8431)): "春分の日",
        date(year, 5, 3): "憲法記念日",
        date(year, 5, 5): "こどもの日",
        date(year, 9, _equinox(year, 23.2488)): "秋分の日",
        date(year, 11, 3): "文化の日",
        date(year, 11, 23): "勤労感謝の日",
    }
    if year >= 2007:
        d[date(year, 4, 29)] = "昭和の日"
        d[date(year, 5, 4)] = "みどりの日"
    else:
        d[date(year, 4, 29)] = "みどりの日"
    if year <= 2018:
        d[date(year, 12, 23)] = "天皇誕生日"
    elif year >= 2020:
        d[date(year, 2, 23)] = "天皇誕生日"
    moved = _MOVED.get(year, {})
    d[moved.get("海の日", date(year, 7, 20) if year <= 2002 else _nth_monday(year, 7, 3))] = (
        "海の日"
    )
    d[date(year, 9, 15) if year <= 2002 else _nth_monday(year, 9, 3)] = "敬老の日"
    sports = "スポーツの日" if year >= 2020 else "体育の日"
    d[moved.get("スポーツの日", _nth_monday(year, 10, 2))] = sports
    if year >= 2016:
        d[moved.get("山の日", date(year, 8, 11))] = "山の日"
    d.update(_SPECIAL.get(year, {}))
    return d


@cache
def _holidays(year: int) -> dict[date, str]:
    if not FIRST_YEAR <= year <= LAST_YEAR:
        raise ValueError(f"holidays are only known for {FIRST_YEAR}-{LAST_YEAR}, not {year}")
    national = _national(year)
    out = dict(national)
    # 国民の休日: a day between two national holidays (only possible in May and September,
    # and in 2019 around the accession).
    for day in national:
        between = day + timedelta(days=1)
        if between not in national and day + timedelta(days=2) in national:
            if between.weekday() != 6:
                out[between] = "国民の休日"
    # 振替休日: a national holiday on a Sunday moves the holiday to the next non-holiday day
    # (since 2007; before that, only to Monday, which the loop also gives).
    for day in sorted(national):
        if day.weekday() == 6:
            sub = day + timedelta(days=1)
            while sub in national:
                sub += timedelta(days=1)
            out[sub] = "振替休日"
    return dict(sorted(out.items()))


def japanese_holidays(year: int) -> dict[date, str]:
    """``{date: name}`` of the national holidays in ``year`` (2000-2099)."""
    return dict(_holidays(year))


def holiday_name(d: date) -> str | None:
    """The holiday name for ``d``, or ``None`` (also outside 2000-2099)."""
    if not FIRST_YEAR <= d.year <= LAST_YEAR:
        return None
    return _holidays(d.year).get(d)
