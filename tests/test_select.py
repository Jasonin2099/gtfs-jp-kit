import pytest

from gtfs_jp_kit.checks import CHECKS, GROUPS, run_checks, select_checks


def test_every_check_is_in_a_group():
    assert [c for g in GROUPS for c in select_checks([g])] != []
    assert sorted(select_checks(GROUPS), key=CHECKS.index) == CHECKS
    assert sum(len(select_checks([g])) for g in GROUPS) == len(CHECKS)


def test_select_keeps_run_order():
    picked = select_checks(["legacy", "structure"])
    assert picked == [c for c in CHECKS if c in picked]
    assert {c.__module__.rsplit(".", 1)[-1] for c in picked} == {"legacy", "structure"}


def test_service_days_group_name():
    assert [c.__name__ for c in select_checks(["service-days"])] == ["holidays"]


def test_unknown_group():
    with pytest.raises(ValueError, match="unknown rule group: timetable"):
        select_checks(["values", "timetable"])


def test_empty_selection_runs_nothing(tozai):
    assert run_checks(tozai, []) == []


def test_groups_partition_the_findings(tozai):
    parts = [f for g in GROUPS for f in run_checks(tozai, select_checks([g]))]
    assert sorted(parts, key=repr) == sorted(run_checks(tozai), key=repr)
