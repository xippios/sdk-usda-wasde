"""``README.md``'s ``## Scope``: where it stands, and the public issue of each choice left out.

The README's ``## Scope`` says what of WASDE the package reads and what it leaves out, and
names each documented choice that a caller cannot make with its public issue (conventions
§2; sdk-core ADR-0060, decision 8; https://github.com/xippios/sdk-faostat/issues/58, part
2). No page of the snapshot lists WASDE's choices in a form a test can read, as an OpenAPI
document lists its parameters, so ``LEFT_OUT`` names them by their issues, and a choice that
the README adds or drops fails here until ``LEFT_OUT`` follows it.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUE = re.compile(r"https://github\.com/xippios/sdk-usda-wasde/issues/(\d+)")

LEFT_OUT = {
    16: "a release or a file of a month that the caller names",
    17: "the XLS's page sheets, which print the unit of each row",
    19: "the XML of the older layouts, which the reader refuses after its download",
    20: "the revision of August 2013, which the month's first XML file is not",
    30: "WAOB's archive of report data on www.usda.gov",
    31: "the TXT tables of the releases before July 2010",
    34: "the release dates that WAOB's WASDE page prints",
}
"""The choices the package leaves out, by the public issue that asks for each."""


def readme() -> list[str]:
    return (ROOT / "README.md").read_text(encoding="utf-8").splitlines()


def scope() -> list[str]:
    """The lines of the README's ``## Scope``, up to the next ``##`` heading."""
    lines = readme()
    start = lines.index("## Scope") + 1
    end = next(i for i in range(start, len(lines)) if lines[i].startswith("## "))
    return lines[start:end]


def left_out() -> list[str]:
    """The items of the scope's list of what the package leaves out, each on one line."""
    items: list[str] = []
    for line in scope():
        if line.startswith("- "):
            items.append(line[2:])
        elif line.startswith("  ") and items:
            items[-1] += " " + line.strip()
    return items


def test_the_scope_is_the_readme_s_first_section() -> None:
    """``## Scope`` stands before ``## Install``: what the package wraps comes first in the
    family's order of a README (conventions §13)."""
    headings = [line for line in readme() if line.startswith("## ")]
    assert headings[:2] == ["## Scope", "## Install"]


def test_each_choice_left_out_cites_its_public_issue() -> None:
    """Every item of the scope's list names the issue that asks for it: a documented choice
    that a caller cannot make stands while the scope names it with its public issue
    (conventions §2)."""
    items = left_out()
    assert items, "the scope lists what the package leaves out"
    assert [item for item in items if not ISSUE.search(item)] == []


def test_the_scope_names_every_choice_left_out() -> None:
    """The list cites the seven issues of ``LEFT_OUT`` and no other: the TXT tables before
    July 2010, the XML of the older layouts, the XLS's page sheets, a release or a file that
    the caller names, August 2013's revision, the archive of report data and WAOB's release
    dates."""
    cited = {int(number) for item in left_out() for number in ISSUE.findall(item)}
    assert sorted(cited) == sorted(LEFT_OUT)
