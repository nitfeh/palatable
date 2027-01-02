"""Runs the scheduler for the tests. The one file to change for a new engine."""

from pathlib import Path
from tempfile import TemporaryDirectory

from palatable.course import Course
from palatable.graphbuilder import GraphBuilder
from palatable.graphpainter import GraphPainter
from tests.checker import Exams, Timetable


def schedule(exams: Exams) -> Timetable:
    """Schedules with 0.1.2, which takes no number of halls and reports nothing."""
    if exams.fixed or exams.blocked or exams.back_to_back:
        raise NotImplementedError("0.1.2 has no such option")

    # With no limit on halls, every course asks for none.
    limited = exams.halls is not None
    courses = [f"{c} name 1 {n if limited else 0}" for c, n in exams.courses.items()]
    students = [" ".join([s, *sorted(taken)]) for s, taken in exams.students.items()]

    with TemporaryDirectory() as folder:
        courses_path, students_path = Path(folder, "courses"), Path(folder, "students")
        courses_path.write_text("\n".join(courses))
        students_path.write_text("\n".join(students))
        graph = GraphBuilder(exams.slots, students_path, courses_path).build()

    GraphPainter(graph, exams.days, exams.slots, exams.exams_in_a_day).paint()
    return Timetable(
        placed=[
            (course.key, (course.color.day, course.color.slot))
            for course in map(Course.get, exams.courses)
            if course.is_colored
        ]
    )
