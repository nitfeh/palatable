"""Checks a timetable against the rules. Shares no code with the scheduler."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations

# A day and a slot in that day, both counted from 0.
Slot = tuple[int, int]


@dataclass(frozen=True)
class Exams:
    """What the scheduler was asked for."""

    courses: dict[str, int]  # the halls each course needs
    students: dict[str, set[str]]  # the courses each student takes
    days: int
    slots: int
    halls: int | None = None
    exams_in_a_day: int = 2
    back_to_back: bool = False  # whether a student may sit two exams in a row
    fixed: dict[str, Slot] = field(default_factory=dict)
    blocked: frozenset[Slot] = frozenset()


@dataclass(frozen=True)
class Timetable:
    """What the scheduler answered."""

    placed: list[tuple[str, Slot]]
    unplaced: list[str] = field(default_factory=list)
    moved: list[str] = field(default_factory=list)  # fixed exams that lost their slot


def check(exams: Exams, timetable: Timetable) -> list[str]:
    """Lists everything wrong with a timetable. An empty list means it is sound."""
    return [
        *_listed_once(exams, timetable),
        *_broken_rules(exams, timetable.placed),
        *_fixed_exams(exams, timetable),
    ]


def _listed_once(exams: Exams, timetable: Timetable) -> list[str]:
    listed = Counter([course for course, _ in timetable.placed] + timetable.unplaced)
    wrong = [
        f"{course} was never asked for" for course in listed.keys() - exams.courses
    ]
    for course in exams.courses:
        if listed[course] == 0:
            wrong.append(f"{course} is missing")
        elif listed[course] > 1:
            wrong.append(f"{course} is listed {listed[course]} times")
    return wrong


def _broken_rules(exams: Exams, placed: list[tuple[str, Slot]]) -> list[str]:
    return [*_slot_rules(exams, placed), *_student_rules(exams, placed)]


def _slot_rules(exams: Exams, placed: list[tuple[str, Slot]]) -> list[str]:
    wrong = []
    halls_used: Counter[Slot] = Counter()
    for course, (day, slot) in placed:
        if not (0 <= day < exams.days and 0 <= slot < exams.slots):
            wrong.append(f"{course} is outside the exam days")
        if (day, slot) in exams.blocked:
            wrong.append(f"{course} is in a blocked slot")
        halls_used[day, slot] += exams.courses.get(course, 0)

    for (day, slot), used in halls_used.items():
        if exams.halls is not None and used > exams.halls:
            wrong.append(f"day {day} slot {slot} needs {used} halls")
    return wrong


def _student_rules(exams: Exams, placed: list[tuple[str, Slot]]) -> list[str]:
    wrong = []
    for student, courses in exams.students.items():
        days = defaultdict(list)
        for course, (day, slot) in placed:
            if course in courses:
                days[day].append((slot, course))

        for day, sittings in days.items():
            if len(sittings) > exams.exams_in_a_day:
                wrong.append(f"{student} has {len(sittings)} exams on day {day}")
            for (slot, course), (other_slot, other) in combinations(
                sorted(sittings), 2
            ):
                if slot == other_slot:
                    wrong.append(f"{student} has {course} and {other} at once")
                elif other_slot - slot == 1 and not exams.back_to_back:
                    wrong.append(f"{student} has {course} and {other} back to back")
    return wrong


def _fixed_exams(exams: Exams, timetable: Timetable) -> list[str]:
    wrong = []
    given = dict(timetable.placed)
    moved = set(timetable.moved)
    kept = [(c, slot) for c, slot in exams.fixed.items() if c not in moved]

    for course, slot in kept:
        if given.get(course) != slot:
            wrong.append(f"{course} left its fixed slot and is not listed as moved")
    for course in moved:
        if course not in exams.fixed:
            wrong.append(f"{course} is listed as moved but was not fixed")
        elif given.get(course) == exams.fixed[course]:
            wrong.append(f"{course} is listed as moved but kept its slot")
        elif not _broken_rules(exams, [*kept, (course, exams.fixed[course])]):
            wrong.append(f"{course} was moved but could have stayed")
    return wrong
