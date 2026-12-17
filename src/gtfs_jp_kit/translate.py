"""Look up translated names in translations.txt (GTFS / GTFS-JP v4 format).

A translation applies to one record (``record_id`` / ``record_sub_id``) or
to every record whose field has a given value (``field_value``); a record
translation wins over a value translation. ``stop_times`` records are keyed
by ``trip_id`` and ``stop_sequence``.

The language matches exactly (case-insensitive), and a plain tag such as
``en`` also matches regional tags such as ``en-US`` when there is no exact
row. See https://gtfs.org/documentation/schedule/reference/#translationstxt
"""

from __future__ import annotations

from .feed import Feed


class Translator:
    """``tr("stops", "stop_name", "東西駅前", record_id="ST_EKI")`` -> translation or the value.

    >>> from gtfs_jp_kit.feed import Feed
    >>> feed = Feed({"translations.txt": (
    ...     "table_name,field_name,language,translation,record_id,record_sub_id,field_value\\n"
    ...     "stops,stop_name,en,Tozai Station,,,東西駅前\\n"
    ...     "stops,stop_name,en,Tozai Sta. (East Exit),S2,,\\n").encode()})
    >>> tr = Translator(feed, "en")
    >>> tr("stops", "stop_name", "東西駅前", "S1"), tr("stops", "stop_name", "東西駅前", "S2")
    ('Tozai Station', 'Tozai Sta. (East Exit)')
    >>> tr("stops", "stop_name", "市役所前")
    '市役所前'
    """

    def __init__(self, feed: Feed, language: str) -> None:
        self.language = language
        want = language.lower()
        self._record: dict[tuple[str, str, str, str], str] = {}
        self._value: dict[tuple[str, str, str], str] = {}
        rows = [
            r
            for r in feed["translations"]
            if r.get("language", "").lower() == want
            or r.get("language", "").lower().startswith(want + "-")
        ]
        # Regional tags first so that an exact tag overwrites them.
        rows.sort(key=lambda r: r.get("language", "").lower() == want)
        for r in rows:
            text = r.get("translation", "")
            if not text:
                continue
            table, fld = r.get("table_name", ""), r.get("field_name", "")
            if r.get("record_id"):
                key = (table, fld, r["record_id"], r.get("record_sub_id", ""))
                self._record[key] = text
            elif r.get("field_value"):
                self._value[(table, fld, r["field_value"])] = text

    def __bool__(self) -> bool:
        return bool(self._record or self._value)

    def __call__(
        self, table: str, field: str, value: str, record_id: str = "", record_sub_id: str = ""
    ) -> str:
        if not value:
            return value
        if record_id:
            found = self._record.get((table, field, record_id, record_sub_id))
            if found:
                return found
        return self._value.get((table, field, value), value)


def translator(feed: Feed, language: str | None) -> Translator | None:
    """A :class:`Translator` for ``language``, or ``None`` when no language is given."""
    return Translator(feed, language) if language else None


__all__ = ["Translator", "translator"]
