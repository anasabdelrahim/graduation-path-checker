"""Load curriculum data from the CSV files (see data/README.md)."""

import csv
from dataclasses import dataclass
from pathlib import Path

from gpc.periods import Period, parse_periods


@dataclass(frozen=True)
class Course:
    code: str
    name: str
    credits: int
    periods: tuple[Period, ...]  # empty means timing is not published
    group: str  # group id


@dataclass(frozen=True)
class Group:
    group_id: str
    parent: str | None  # None for a top-level group
    name: str
    min_credits: int
    max_credits: int | None  # None means not stated


def _read_rows(path):
    """Read a semicolon-separated CSV file into a list of dicts."""
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter=";"))


def load_curriculum(curriculum_id, data_dir="data"):
    """Return (courses by code, groups by group_id) for one curriculum."""
    folder = Path(data_dir)

    courses = {}
    for row in _read_rows(folder / f"{curriculum_id}.csv"):
        courses[row["code"]] = Course(
            code=row["code"],
            name=row["name"],
            credits=int(row["credits"]),
            periods=tuple(parse_periods(row["periods"])),
            group=row["group"],
        )

    groups = {}
    for row in _read_rows(folder / f"{curriculum_id}_groups.csv"):
        groups[row["group_id"]] = Group(
            group_id=row["group_id"],
            parent=row["parent"] or None,
            name=row["name"],
            min_credits=int(row["min_credits"]),
            max_credits=int(row["max_credits"]) if row["max_credits"] else None,
        )

    return courses, groups


def programme_of(curriculum_id):
    """Return the programme name, based on the start of the curriculum id."""
    if curriculum_id.startswith("TXD"):
        return "Electronics"
    if curriculum_id.startswith("SXO"):
        return "Nursing"
    raise ValueError(f"unknown curriculum id: {curriculum_id!r}")


def list_curricula(data_dir="data"):
    """Return the sorted ids of the curricula found in the folder."""
    return sorted(
        path.stem
        for path in Path(data_dir).glob("*.csv")
        if not path.stem.endswith("_groups") and path.stem not in ("links", "prerequisites", "flexible")
    )


def load_links(curriculum_id, data_dir="data"):
    """Return course code -> study guide page URL (empty if there is no links file)."""
    path = Path(data_dir) / "links.csv"
    if not path.exists():
        return {}
    return {
        row["code"]: row["url"]
        for row in _read_rows(path)
        if row["curriculum"] == curriculum_id
    }


def load_prerequisites(data_dir="data"):
    """Return course code -> list of (required course code, study guide text)."""
    path = Path(data_dir) / "prerequisites.csv"
    if not path.exists():
        return {}
    result = {}
    for row in _read_rows(path):
        result.setdefault(row["course"], []).append((row["requires"], row["source_text"]))
    return result


def load_flexible(data_dir="data"):
    """Return course code -> study guide text for courses open in any semester.

    Work placements run as one long implementation (for example 01.01.2026 -
    31.07.2030) that a student can start whenever the prerequisite is done.
    """
    path = Path(data_dir) / "flexible.csv"
    if not path.exists():
        return {}
    return {row["course"]: row["source_text"] for row in _read_rows(path)}
