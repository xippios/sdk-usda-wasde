"""``README.md``'s ``## Scope``: where it stands, and the public issue of each choice left out.

The README's ``## Scope`` says what of WASDE the package reads and what it leaves out, and
names each documented choice that a caller cannot make with its public issue (conventions
§2; sdk-core ADR-0060, decision 8; https://github.com/xippios/sdk-faostat/issues/58, part
2). No page of the snapshot lists WASDE's choices in a form a test can read, as an OpenAPI
document lists its parameters, so ``LEFT_OUT`` names them by their issues, and a choice that
the README adds or drops fails here until ``LEFT_OUT`` follows it. The README's counts of
the month's tasks and of its lists are held against ``tasks.__all__``.
"""

import inspect
import re
from pathlib import Path

from xippios.usda.wasde import tasks

ROOT = Path(__file__).resolve().parents[1]
ISSUE = re.compile(r"https://github\.com/xippios/sdk-usda-wasde/issues/(\d+)")

LEFT_OUT = {
    30: "WAOB's archive of report data on www.usda.gov",
    31: "the TXT tables of the releases before July 2010",
    34: "the release dates that WAOB's WASDE page prints",
}
"""The choices the package leaves out, by the public issue that asks for each."""

NUMBERS = ("two", "three", "four", "five", "six", "seven", "eight")
"""The number words that a count of tasks in the README may take, from two."""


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
    """The list cites the three issues of ``LEFT_OUT`` and no other: the TXT tables before
    July 2010, the archive of report data and WAOB's release dates. A release or a file that
    the caller names, August 2013's revision and the units that the XLS's page sheets print
    are answered since 0.3.1 (https://github.com/xippios/sdk-usda-wasde/issues/16,
    https://github.com/xippios/sdk-usda-wasde/issues/20,
    https://github.com/xippios/sdk-usda-wasde/issues/17)."""
    cited = {int(number) for item in left_out() for number in ISSUE.findall(item)}
    assert sorted(cited) == sorted(LEFT_OUT)


def test_the_readme_counts_the_month_s_tasks_and_lists_as_tasks_holds_them() -> None:
    """A count in the README is that of ``tasks.__all__``: the month's tasks are those that take
    ``release_id``, its lists those that take ``search``, so a task added or dropped fails here
    until each count follows it (https://github.com/xippios/sdk-usda-wasde/pull/87, finding 1).
    """

    def taking(argument: str) -> str:
        count = sum(
            argument in inspect.signature(getattr(tasks, name)).parameters for name in tasks.__all__
        )
        return NUMBERS[count - 2]

    text = " ".join(" ".join(readme()).split())
    words = "|".join(NUMBERS)
    month = re.findall(rf"\b({words}) tasks of a month\b", text, re.IGNORECASE)
    assert [word.lower() for word in month] == [taking("release_id")]
    lists = re.findall(rf"\b({words}) lists\b", text, re.IGNORECASE)
    assert lists
    assert {word.lower() for word in lists} == {taking("search")}
