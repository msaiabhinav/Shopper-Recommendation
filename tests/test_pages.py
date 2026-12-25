"""The pages of this repository link to each other. A link must lead somewhere.

The pages are the README, CLAUDE.md and everything in docs. A link to a file is followed to
the file. A link to a heading, such as page.md#how-it-works, is followed to the heading. Links
to the web are not opened: a test must not depend on another site being up.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PAGES = sorted([ROOT / "README.md", ROOT / "CLAUDE.md", *(ROOT / "docs").rglob("*.md")])
LINK = re.compile(r"\]\(([^)\s]+)\)")
# Code is not text: a link inside it is an example and leads nowhere.
CODE = re.compile(r"```.*?```|`[^`\n]*`", flags=re.S)


def address_of(heading: str) -> str:
    """The address that GitHub gives a heading: small letters, and hyphens for spaces."""
    words = re.sub(r"`|\*", "", heading.strip().lower())
    return re.sub(r"[^a-z0-9 _-]", "", words).replace(" ", "-")


def headings_of(page: Path) -> set[str]:
    text = CODE.sub("", page.read_text(encoding="utf-8"))
    return {address_of(heading) for heading in re.findall(r"^#+ (.+)$", text, flags=re.M)}


def links_of(page: Path) -> list[str]:
    text = page.read_text(encoding="utf-8")
    # Lines that start with four spaces are commands to copy, not text.
    text = "\n".join(line for line in text.splitlines() if not line.startswith("    "))
    return LINK.findall(CODE.sub("", text))


def test_the_pages_are_found():
    names = {page.name for page in PAGES}
    assert {"README.md", "CLAUDE.md", "design.md", "findings.md", "result_tables.md"} <= names


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(page.relative_to(ROOT)))
def test_every_link_to_a_file_or_a_heading_leads_somewhere(page):
    problems = []
    for link in links_of(page):
        if link.startswith(("https://", "http://", "mailto:")):
            continue
        path, _, heading = link.partition("#")
        target = (page.parent / path).resolve() if path else page
        if not target.exists():
            problems.append(f"{link}: no such file")
        elif ROOT.resolve() not in [target, *target.parents]:
            problems.append(f"{link}: leads out of the repository")
        elif heading and target.suffix == ".md" and heading not in headings_of(target):
            problems.append(f"{link}: no such heading")
    assert problems == []


def test_the_address_of_a_heading_is_made_as_github_makes_it():
    assert address_of("What this costs") == "what-this-costs"
    assert address_of("1. How do sales move from week to week through the year?") == (
        "1-how-do-sales-move-from-week-to-week-through-the-year"
    )
    assert address_of("Things to know before using it") == "things-to-know-before-using-it"


# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
WALKTHROUGHS = sorted((ROOT / "docs" / "walkthroughs").glob("*.md"))


def figures_of(page: Path) -> set[str]:
    return set(FIGURE.findall(page.read_text(encoding="utf-8")))


@pytest.mark.parametrize("page", WALKTHROUGHS, ids=lambda page: page.name)
def test_a_walkthrough_repeats_figures_and_brings_none_of_its_own(page):
    """A walkthrough is typed by hand. So each of its figures has to stand on another page too.

    The pages of results are written by code from the saved tables, and the other pages name
    the run that measured each figure. A figure that only a walkthrough has is a typing
    mistake, or a result that nobody can trace.
    """
    elsewhere = set()
    for other in (ROOT / "docs").glob("*.md"):
        elsewhere |= figures_of(other)
    assert figures_of(page), "the walkthrough names no figure at all"
    assert sorted(figures_of(page) - elsewhere) == []


def test_a_figure_is_a_percentage_or_a_count_with_a_comma():
    text = "11.2% of 31,788,324 pieces in 52 weeks, 4 of 10, at 0.95 and 1,024 GiB, or 80%."
    assert FIGURE.findall(text) == ["11.2%", "31,788,324", "1,024", "80%"]
