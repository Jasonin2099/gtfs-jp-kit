"""GTFS-JP profile checks.

Each check is a function ``(feed) -> Iterable[Finding]`` registered in
:data:`CHECKS`. Checks whose result depends on the spec version also take a
``profile`` argument (see :mod:`gtfs_jp_kit.spec`). :func:`run_checks` runs
them all and sorts the result.

Checks are grouped by the module they live in (:data:`GROUPS`, the same
sections as docs/rules.md); :func:`select_checks` picks some groups, e.g. for
``gtfs-jp check --select``.
"""

from __future__ import annotations

from collections.abc import Iterable
from inspect import signature
from typing import Callable

from .. import spec
from ..feed import Feed
from ..findings import SEVERITIES, Finding
from . import legacy, references, service_days, structure, translations, values

#: ``(feed) -> findings``, or ``(feed, profile) -> findings`` for profile-aware checks.
Check = Callable[..., Iterable[Finding]]

CHECKS: list[Check] = [
    structure.encoding,
    structure.required_files,
    structure.conditional_files,
    structure.required_fields,
    structure.recommended_fields,
    structure.unneeded_fields,
    structure.flex_files,
    values.feed_info,
    values.agency,
    values.attributions,
    values.urls,
    values.stops,
    values.routes,
    values.fares,
    translations.structure,
    translations.readings,
    translations.stop_reading_consistency,
    translations.stop_english_names,
    references.attributions,
    references.stop_coordinates,
    references.fare_rules,
    references.fares_v2,
    references.frequencies,
    references.trip_symbols,
    service_days.holidays,
    legacy.presence,
    legacy.references,
]


def _group(check: Check) -> str:
    return check.__module__.rsplit(".", 1)[-1].replace("_", "-")


#: Rule groups in docs/rules.md order.
GROUPS: tuple[str, ...] = (
    "structure",
    "values",
    "references",
    "service-days",
    "translations",
    "legacy",
)


def select_checks(groups: Iterable[str]) -> list[Check]:
    """The checks that belong to ``groups`` (names from :data:`GROUPS`), in run order.

    Raises ``ValueError`` for an unknown group name.
    """
    wanted = set(groups)
    unknown = sorted(wanted - set(GROUPS))
    if unknown:
        raise ValueError(f"unknown rule group: {', '.join(unknown)} (use {', '.join(GROUPS)})")
    return [c for c in CHECKS if _group(c) in wanted]


def run_checks(
    feed: Feed,
    checks: Iterable[Check] | None = None,
    profile: spec.Profile | str | None = None,
) -> list[Finding]:
    """Run the checks against ``feed`` with the ``"v4"`` (default) or ``"v3"`` profile."""
    prof = spec.get_profile(profile)
    found: list[Finding] = []
    for check in CHECKS if checks is None else checks:
        if "profile" in signature(check).parameters:
            found.extend(check(feed, prof))
        else:
            found.extend(check(feed))
    order = {s: i for i, s in enumerate(SEVERITIES)}
    found.sort(key=lambda f: (order.get(f.severity, 9), f.file, f.line, f.code))
    return found


__all__ = ["CHECKS", "GROUPS", "Finding", "run_checks", "select_checks"]
