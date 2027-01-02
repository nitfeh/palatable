"""Runs the scheduler for the tests. The one file to change for a new engine."""

import palatable
from tests.checker import Exams, Timetable


def schedule(exams: Exams) -> Timetable:
    timetable = run(exams)
    return Timetable(
        placed=[(e.course, (e.day - 1, e.slot - 1)) for e in timetable.placed],
        unplaced=[left.course for left in timetable.unplaced],
        moved=[moved.course for moved in timetable.moved],
    )


def run(exams: Exams) -> palatable.Timetable:
    """Gives the scheduler's own answer. It counts days and slots from 1."""
    fixed = {
        course: palatable.Fixed(day + 1, slot + 1)
        for course, (day, slot) in exams.fixed.items()
    }
    return palatable.schedule(
        palatable.Exams(
            courses=tuple(
                palatable.Course(course, halls=halls, fixed=fixed.get(course))
                for course, halls in exams.courses.items()
            ),
            students={s: tuple(sorted(taken)) for s, taken in exams.students.items()},
            days=exams.days,
            slots=exams.slots,
        ),
        halls=exams.halls,
        exams_in_a_day=exams.exams_in_a_day,
        back_to_back=exams.back_to_back,
        blocked=[(day + 1, slot + 1) for day, slot in sorted(exams.blocked)],
    )
