"""Every finding code in the source must be documented in docs/rules.md."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_rules_documented():
    src = "".join(
        p.read_text(encoding="utf-8") for p in (ROOT / "src/gtfs_jp_kit/checks").glob("*.py")
    )
    codes = set(re.findall(r'Finding\(\s*"([a-z0-9-]+)"', src))
    docs = set(
        re.findall(r"^\| `([a-z0-9-]+)` \|", (ROOT / "docs/rules.md").read_text("utf-8"), re.M)
    )
    assert codes, "no codes found"
    assert codes - docs == set(), "undocumented"
    assert docs - codes == set(), "documented but not implemented"


def test_rules_listed_under_their_group():
    """Each section of docs/rules.md names its --select group; codes must sit in the right one."""
    from gtfs_jp_kit.checks import GROUPS

    code_group = {}
    for p in (ROOT / "src/gtfs_jp_kit/checks").glob("*.py"):
        for code in re.findall(r'Finding\(\s*"([a-z0-9-]+)"', p.read_text(encoding="utf-8")):
            code_group[code] = p.stem.replace("_", "-")
    group = None
    seen = set()
    for line in (ROOT / "docs/rules.md").read_text("utf-8").splitlines():
        if line.startswith("## "):
            group = None
        m = re.match(r"Group / グループ: `([a-z-]+)`", line)
        if m:
            group = m.group(1)
            seen.add(group)
        m = re.match(r"^\| `([a-z0-9-]+)` \|", line)
        if m:
            assert code_group[m.group(1)] == group, m.group(1)
    assert seen == set(GROUPS)
