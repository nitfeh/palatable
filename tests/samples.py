"""The lists the tests schedule."""

import json
from pathlib import Path

from tests.checker import Exams

ROOT = Path(__file__).parent.parent
SAVED = sorted((ROOT / "tests" / "timetables").glob("*.json"))


def saved_exams(name: str, days: int, slots: int = 3) -> Exams:
    """A saved timetable: `n` courses, and the courses each student takes."""
    saved = json.loads((ROOT / "tests" / "timetables" / f"{name}.json").read_text())
    return Exams(
        courses={str(course): 1 for course in range(saved["n"])},
        students={
            str(student): {str(course) for course in courses}
            for student, courses in enumerate(saved["st"])
        },
        days=days,
        slots=slots,
    )


def sample_exams(halls: int) -> Exams:
    """The repo's sample files, with the days and slots the command starts from."""
    courses = [line.split() for line in _lines("courses.txt")]
    students = [line.split() for line in _lines("schedule.txt")]
    return Exams(
        courses={course: int(sections) for course, _, _, sections in courses},
        students={student: set(taken) for student, *taken in students},
        days=5,
        slots=5,
        halls=halls,
    )


def _lines(name: str) -> list[str]:
    lines = (ROOT / "files" / name).read_text(encoding="utf-8").splitlines()
    return [line for line in lines if not line.startswith("#")]
