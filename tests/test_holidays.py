"""Holiday dates checked against 内閣府「国民の祝日について」syukujitsu.csv.

The expected lists below were copied from that CSV (Cabinet Office, 政府標準利用規約
第 2.0 版 / CC BY 4.0 compatible): https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html
"""

from datetime import date

import pytest

from gtfs_jp_kit.holidays import holiday_name, japanese_holidays

# Number of 祝日・休日 per year in syukujitsu.csv.
OFFICIAL_COUNTS = {
    2000: 15, 2001: 19, 2002: 18, 2003: 15, 2004: 15, 2005: 16, 2006: 16, 2007: 19,
    2008: 17, 2009: 17, 2010: 16, 2011: 15, 2012: 18, 2013: 17, 2014: 17, 2015: 17,
    2016: 17, 2017: 17, 2018: 20, 2019: 22, 2020: 18, 2021: 17, 2022: 16, 2023: 17,
    2024: 21, 2025: 19, 2026: 18, 2027: 17,
}  # fmt: skip

# 春分の日 / 秋分の日 (day of March / September) as announced.
OFFICIAL_EQUINOX = {
    2000: (20, 23), 2001: (20, 23), 2002: (21, 23), 2003: (21, 23), 2004: (20, 23),
    2005: (20, 23), 2006: (21, 23), 2007: (21, 23), 2008: (20, 23), 2009: (20, 23),
    2010: (21, 23), 2011: (21, 23), 2012: (20, 22), 2013: (20, 23), 2014: (21, 23),
    2015: (21, 23), 2016: (20, 22), 2017: (20, 23), 2018: (21, 23), 2019: (21, 23),
    2020: (20, 22), 2021: (20, 23), 2022: (21, 23), 2023: (21, 23), 2024: (20, 22),
    2025: (20, 23), 2026: (20, 23), 2027: (21, 23),
}  # fmt: skip

# Full lists for the years with special laws and for the fixture period.
OFFICIAL_DATES = {
    2019: "0101 0114 0211 0321 0429 0430 0501 0502 0503 0504 0505 0506 0715 0811 0812 "
    "0916 0923 1014 1022 1103 1104 1123",
    2020: "0101 0113 0211 0223 0224 0320 0429 0503 0504 0505 0506 0723 0724 0810 0921 "
    "0922 1103 1123",
    2021: "0101 0111 0211 0223 0320 0429 0503 0504 0505 0722 0723 0808 0809 0920 0923 1103 1123",
    2026: "0101 0112 0211 0223 0320 0429 0503 0504 0505 0506 0720 0811 0921 0922 0923 "
    "1012 1103 1123",
    2027: "0101 0111 0211 0223 0321 0322 0429 0503 0504 0505 0719 0811 0920 0923 1011 1103 1123",
}


@pytest.mark.parametrize("year", sorted(OFFICIAL_COUNTS))
def test_counts_and_equinoxes(year):
    days = japanese_holidays(year)
    assert len(days) == OFFICIAL_COUNTS[year]
    spring, autumn = OFFICIAL_EQUINOX[year]
    assert days[date(year, 3, spring)] == "春分の日"
    assert days[date(year, 9, autumn)] == "秋分の日"


@pytest.mark.parametrize("year", sorted(OFFICIAL_DATES))
def test_full_lists(year):
    got = [d.strftime("%m%d") for d in japanese_holidays(year)]
    assert got == OFFICIAL_DATES[year].split()


def test_names():
    assert holiday_name(date(2019, 5, 1)) == "天皇の即位の日"
    assert holiday_name(date(2019, 4, 30)) == "国民の休日"
    assert holiday_name(date(2008, 5, 6)) == "振替休日"  # みどりの日 on Sunday, 5/5 in between
    assert holiday_name(date(2018, 12, 23)) == "天皇誕生日"
    assert holiday_name(date(2019, 12, 23)) is None
    assert holiday_name(date(2006, 4, 29)) == "みどりの日"
    assert holiday_name(date(2019, 10, 14)) == "体育の日"
    assert holiday_name(date(2020, 7, 24)) == "スポーツの日"
    assert holiday_name(date(1999, 1, 1)) is None


def test_out_of_range():
    with pytest.raises(ValueError):
        japanese_holidays(2100)
