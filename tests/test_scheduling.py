import pytest

from tests.checker import Exams, check
from tests.engine import schedule
from tests.samples import sample_exams, saved_exams


def fails_in_0_1_2(reason, error=AssertionError):
    """Expects the old fault, and fails the day it is gone, so the mark comes off."""
    return pytest.mark.xfail(reason=reason, raises=error, strict=True)


def problems(exams):
    """Broken rules and courses left without a slot, in exams that all fit."""
    timetable = schedule(exams)
    return check(exams, timetable) + timetable.unplaced


@pytest.mark.parametrize("name", ["50-1", "50-2", "50-3"])
def test_saved_timetables(name):
    assert problems(saved_exams(name, days=14)) == []


@fails_in_0_1_2("courses it could not place are not reported")
def test_sample_files():
    assert problems(sample_exams(halls=11)) == []


@fails_in_0_1_2("a course is scheduled only if it shares a student")
def test_course_that_shares_no_student():
    students = {"sara": {"art", "biology"}, "omar": {"drama"}}
    exams = Exams({"art": 1, "biology": 1, "drama": 1}, students, days=2, slots=3)

    assert problems(exams) == []


@fails_in_0_1_2("a full slot is offered again", error=ValueError)
def test_full_slot_is_passed_over():
    students = {"sara": {"art", "biology"}, "omar": {"chemistry", "drama"}}
    courses = {"art": 1, "biology": 2, "chemistry": 1, "drama": 2}

    assert problems(Exams(courses, students, days=2, slots=3, halls=2)) == []


@fails_in_0_1_2("a course that fills a slot exactly is refused")
def test_course_may_fill_a_slot_exactly():
    students = {"sara": {"art", "biology"}}
    exams = Exams({"art": 2, "biology": 2}, students, days=2, slots=3, halls=2)

    assert problems(exams) == []


@fails_in_0_1_2("the number of days is used as the number of halls", error=RuntimeError)
def test_halls_are_not_days():
    students = {"sara": {"art", "biology"}}
    exams = Exams({"art": 2, "biology": 2}, students, days=1, slots=3, halls=3)

    assert problems(exams) == []


@fails_in_0_1_2("courses are remembered between runs", error=AttributeError)
def test_second_run_in_one_process():
    students = {"sara": {"art", "biology"}}
    exams = Exams({"art": 1, "biology": 1}, students, days=3, slots=3)

    first, second = schedule(exams), schedule(exams)

    assert check(exams, first) == check(exams, second) == []
