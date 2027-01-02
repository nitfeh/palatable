import datetime as dt
from dataclasses import dataclass

from palatable.problems import Problem
from palatable.reading import Fixed
from palatable.rules import Rule


@dataclass(frozen=True)
class Exam:
    """When a course has its exam. Days and slots count from 1."""

    course: str
    day: int
    slot: int
    date: dt.date | None = None


@dataclass(frozen=True)
class Unplaced:
    """A course left over, and how many slots each rule takes from it."""

    course: str
    excluded: dict[Rule, int]


@dataclass(frozen=True)
class Clash:
    """The rule a fixed exam would break, and the fixed exams it breaks it with."""

    rule: Rule
    courses: tuple[str, ...] = ()


@dataclass(frozen=True)
class Moved:
    """A fixed exam that lost its slot. `given` is None when it fits nowhere."""

    course: str
    asked: Fixed
    given: Exam | None
    clashes: tuple[Clash, ...]


@dataclass(frozen=True)
class Timetable:
    placed: tuple[Exam, ...]
    unplaced: tuple[Unplaced, ...]
    moved: tuple[Moved, ...]
    crowding: float
    # The students with more than one exam in a day.
    same_day_students: int
    # For each day, the halls used in each of its slots.
    halls_used: tuple[tuple[int, ...], ...]
    notices: tuple[Problem, ...] = ()
