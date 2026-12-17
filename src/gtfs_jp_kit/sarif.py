"""SARIF 2.1.0 output for GitHub code scanning (``gtfs-jp check --format sarif``).

Only the properties GitHub reads are written: one ``run`` with the tool and
its rules, and one ``result`` per finding with a file location. See
https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/sarif-support-for-code-scanning
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote

from . import __version__
from .findings import Finding

SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
HOME = "https://github.com/Jasonin2099/gtfs-jp-kit"
RULES_DOC = f"{HOME}/blob/main/docs/rules.md"
LEVELS = {"error": "error", "warning": "warning", "info": "note"}


def _uri(path: str) -> str:
    """A URI reference for a local path: relative paths stay relative (GitHub
    resolves them from the repository root), absolute ones become file URIs."""
    p = Path(path)
    if p.is_absolute():
        return p.as_uri()
    return quote(PurePosixPath(*p.parts).as_posix() if p.parts else ".", safe="/")


def _location(f: Finding, source: str, is_zip: bool) -> dict[str, Any]:
    if is_zip or not f.file:
        # Lines inside a ZIP cannot be shown; point at the archive itself.
        return {"physicalLocation": {"artifactLocation": {"uri": _uri(source)}}}
    path = Path(source) / f.file
    loc: dict[str, Any] = {"artifactLocation": {"uri": _uri(str(path))}}
    if path.is_file():
        # File-level findings (no row) point at the header line. A missing
        # file (missing-required-file …) gets no region.
        loc["region"] = {"startLine": f.line or 1}
    return {"physicalLocation": loc}


def _message(f: Finding, lang: str, is_zip: bool) -> str:
    text = f.message_ja if lang == "ja" else f.message
    if f.spec:
        text += f" ({f.spec})"
    if is_zip and f.file:
        where = f.file + (f":{f.line}" if f.line else "")
        text = f"{where}: {text}"
    return text


def sarif_report(
    findings: list[Finding], source: str, lang: str = "en", is_zip: bool | None = None
) -> dict[str, Any]:
    """Findings for the feed at ``source`` (a directory or ZIP path) as a SARIF log.

    Paths are kept as given, so run the check from the repository root with
    a relative feed path (``gtfs-jp check gtfs/ --format sarif``) and GitHub
    will annotate the files in ``gtfs/``.
    """
    if is_zip is None:
        is_zip = Path(source).is_file()
    rules: list[dict[str, Any]] = []
    index: dict[str, int] = {}
    results = []
    for f in findings:
        if f.code not in index:
            index[f.code] = len(rules)
            rules.append(
                {
                    "id": f.code,
                    "shortDescription": {"text": f.code.replace("-", " ").capitalize()},
                    "helpUri": RULES_DOC,
                    "defaultConfiguration": {"level": LEVELS.get(f.severity, "note")},
                }
            )
        results.append(
            {
                "ruleId": f.code,
                "ruleIndex": index[f.code],
                "level": LEVELS.get(f.severity, "note"),
                "message": {"text": _message(f, lang, is_zip)},
                "locations": [_location(f, source, is_zip)],
            }
        )
    return {
        "$schema": SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "gtfs-jp-kit",
                        "version": __version__,
                        "informationUri": HOME,
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
