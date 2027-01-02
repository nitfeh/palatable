import random
from dataclasses import replace

import pytest

from tests.checker import Exams, Timetable, check
from tests.engine import run, schedule
from tests.samples import sample_exams, saved_exams


def problems(exams):
    """Broken rules and courses left without a slot, in exams that all fit."""
    timetable = schedule(exams)
    return check(exams, timetable) + timetable.unplaced


@pytest.mark.parametrize(
    ("name", "days"),
    [
        *[("50-1", 10), ("50-2", 11), ("50-3", 11)],
        *[(f"100-{i}", 13) for i in (1, 2, 3)],
        *[(f"200-{i}", 15) for i in (1, 2, 3)],
        *[(f"400-{i}", 17) for i in (1, 2, 3)],
        *[(f"1000-{i}", 19) for i in (1, 2, 3)],
    ],
)
def test_saved_timetables(name, days):
    assert problems(saved_exams(name, days)) == []


def test_another_try_places_what_the_first_left_over(monkeypatch):
    exams = saved_exams("100-1", days=12)
    assert problems(exams) == []

    monkeypatch.setattr("palatable.drafting.TRIES", 1)
    assert len(schedule(exams).unplaced) == 1


def test_sample_files():
    assert problems(sample_exams(halls=11)) == []


def test_course_that_shares_no_student():
    students = {"sara": {"art", "biology"}, "omar": {"drama"}}
    exams = Exams({"art": 1, "biology": 1, "drama": 1}, students, days=2, slots=3)

    assert problems(exams) == []


def test_full_slot_is_passed_over():
    students = {"sara": {"art", "biology"}, "omar": {"chemistry", "drama"}}
    courses = {"art": 1, "biology": 2, "chemistry": 1, "drama": 2}

    assert problems(Exams(courses, students, days=2, slots=3, halls=2)) == []


def test_course_may_fill_a_slot_exactly():
    students = {"sara": {"art", "biology"}}
    exams = Exams({"art": 2, "biology": 2}, students, days=2, slots=3, halls=2)

    assert problems(exams) == []


def test_halls_are_not_days():
    students = {"sara": {"art", "biology"}}
    exams = Exams({"art": 2, "biology": 2}, students, days=1, slots=3, halls=3)

    assert problems(exams) == []


def test_second_run_in_one_process():
    students = {"sara": {"art", "biology"}}
    exams = Exams({"art": 1, "biology": 1}, students, days=3, slots=3)

    first, second = schedule(exams), schedule(exams)

    assert check(exams, first) == check(exams, second) == []
    assert first == second


def test_nothing_to_schedule():
    timetable = run(Exams({}, {}, days=2, slots=2))

    assert timetable.placed == timetable.unplaced == timetable.moved == ()
    assert timetable.crowding == 0


def test_course_with_no_students():
    assert problems(Exams({"art": 1}, {}, days=1, slots=1)) == []


def test_back_to_back_only_when_allowed():
    exams = Exams({"a": 1, "b": 1}, {"sara": {"a", "b"}}, days=1, slots=2)

    assert len(schedule(exams).unplaced) == 1
    assert problems(replace(exams, back_to_back=True)) == []


def test_every_slot_blocked():
    blocked = frozenset({(0, 0), (0, 1)})
    exams = Exams({"a": 1, "b": 1}, {}, days=1, slots=2, blocked=blocked)

    assert schedule(exams) == Timetable(placed=[], unplaced=["a", "b"])


RULES = {
    "shared_student": " at once",
    "back_to_back": " back to back",
    "exams_in_a_day": " exams on day ",
    "halls": " halls",
    "blocked": " blocked slot",
}


def random_exams(seed):
    """A few courses with halls, blocked slots and fixed exams mixed."""
    rng = random.Random(seed)
    days, slots = rng.randint(1, 4), rng.randint(1, 4)
    every_slot = [(day, slot) for day in range(days) for slot in range(slots)]
    names = [f"c{number}" for number in range(rng.randint(1, 12))]
    return Exams(
        courses={name: rng.choice([0, 1, 1, 1, 2, 3]) for name in names},
        students={
            f"s{number}": set(rng.sample(names, rng.randint(0, min(5, len(names)))))
            for number in range(rng.randint(0, 10))
        },
        days=days,
        slots=slots,
        halls=rng.choice([None, 1, 2, 3, 5]),
        exams_in_a_day=rng.randint(1, 3),
        back_to_back=rng.random() < 0.3,
        fixed={n: rng.choice(every_slot) for n in names if rng.random() < 0.4},
        blocked=frozenset(s for s in every_slot if rng.random() < 0.15),
    )


@pytest.mark.parametrize("seed", range(500))
def test_random_exams(seed):
    exams = random_exams(seed)
    timetable = schedule(exams)

    assert check(exams, timetable) == []
    assert schedule(exams) == timetable
    for left in run(exams).unplaced:
        # Try the course in every slot, and let the checker say what it breaks.
        counted = dict.fromkeys(RULES, 0)
        for day in range(exams.days):
            for slot in range(exams.slots):
                trial = Timetable([*timetable.placed, (left.course, (day, slot))])
                found = [
                    problem
                    for problem in check(replace(exams, fixed={}), trial)
                    if not problem.endswith("is missing")
                ]
                assert found, "the course had a slot left"
                for rule, words in RULES.items():
                    counted[rule] += any(words in problem for problem in found)
        assert left.excluded == counted
