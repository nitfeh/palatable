import csv

import pytest

from tests.samples import ROOT, SAVED, sample_exams, saved_exams


def test_csv_samples_hold_the_same_lists():
    exams = sample_exams(halls=11)
    with (ROOT / "files" / "courses.csv").open(encoding="utf-8", newline="") as file:
        courses = {row["course"]: int(row["halls"]) for row in csv.DictReader(file)}
    with (ROOT / "files" / "schedule.csv").open(encoding="utf-8", newline="") as file:
        _, *rows = csv.reader(file)
    students = {student: set(filter(None, taken)) for student, *taken in rows}

    assert courses == exams.courses
    assert students == exams.students
    assert len(courses) == 12
    assert len(students) == 11


def test_every_saved_timetable_is_here():
    sizes = [50, 100, 200, 400, 1000]

    assert {path.stem for path in SAVED} == {
        f"{n}-{i}" for n in sizes for i in (1, 2, 3)
    }


@pytest.mark.parametrize("name", [path.stem for path in SAVED])
def test_saved_timetable_is_complete(name):
    exams = saved_exams(name, days=1)

    assert len(exams.courses) == int(name.split("-")[0])
    assert set.union(*exams.students.values()) == set(exams.courses)
