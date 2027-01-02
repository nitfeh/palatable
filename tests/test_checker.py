from dataclasses import replace

import pytest

from tests.checker import Exams, Timetable, check

# Sara takes art, biology and chemistry; Omar takes art and drama.
EXAMS = Exams(
    courses={"art": 1, "biology": 1, "chemistry": 2, "drama": 1},
    students={"sara": {"art", "biology", "chemistry"}, "omar": {"art", "drama"}},
    days=2,
    slots=3,
    halls=3,
)
SOUND = {"art": (0, 0), "biology": (0, 2), "chemistry": (1, 0), "drama": (1, 0)}


def timetable(**changes):
    return Timetable(placed=list((SOUND | changes).items()))


def test_sound_timetable():
    # Chemistry and drama fill day 1 slot 0 to exactly 3 halls.
    assert check(EXAMS, timetable()) == []


def test_last_slot_and_next_morning_are_not_back_to_back():
    exams = Exams({"a": 1, "b": 1}, {"sara": {"a", "b"}}, days=2, slots=2)

    assert check(exams, Timetable([("a", (0, 1)), ("b", (1, 0))])) == []


def test_enrolment_in_a_course_that_is_not_scheduled_is_ignored():
    exams = replace(EXAMS, students={**EXAMS.students, "lina": {"art", "history"}})

    assert check(exams, timetable()) == []


@pytest.mark.parametrize(
    ("changes", "wrong"),
    [
        ({"biology": (0, 0)}, "sara has art and biology at once"),
        ({"biology": (0, 1)}, "sara has art and biology back to back"),
        ({"drama": (2, 0)}, "drama is outside the exam days"),
        ({"drama": (1, 3)}, "drama is outside the exam days"),
        ({"drama": (-1, 0)}, "drama is outside the exam days"),
    ],
)
def test_broken_rule(changes, wrong):
    assert check(EXAMS, timetable(**changes)) == [wrong]


def test_back_to_back_allowed():
    exams = replace(EXAMS, back_to_back=True)

    assert check(exams, timetable(biology=(0, 1))) == []


def test_too_many_exams_in_a_day():
    exams = replace(EXAMS, exams_in_a_day=1)

    assert check(exams, timetable()) == ["sara has 2 exams on day 0"]


def test_too_few_halls():
    assert check(replace(EXAMS, halls=2), timetable()) == ["day 1 slot 0 needs 3 halls"]
    assert check(replace(EXAMS, halls=None), timetable()) == []


def test_blocked_slot():
    exams = replace(EXAMS, blocked=frozenset({(0, 2)}))

    assert check(exams, timetable()) == ["biology is in a blocked slot"]


def test_every_course_is_listed_once():
    placed = list(SOUND.items())

    assert check(EXAMS, Timetable(placed[:3])) == ["drama is missing"]
    assert check(EXAMS, Timetable(placed[:3], unplaced=["drama"])) == []
    assert check(EXAMS, Timetable(placed, unplaced=["drama"])) == [
        "drama is listed 2 times"
    ]
    assert check(EXAMS, Timetable(placed, unplaced=["history"])) == [
        "history was never asked for"
    ]


def test_fixed_exam_that_stays():
    assert check(replace(EXAMS, fixed={"art": (0, 0)}), timetable()) == []


def test_fixed_exam_moved_without_saying_so():
    exams = replace(EXAMS, fixed={"art": (1, 2)})

    assert check(exams, timetable()) == [
        "art left its fixed slot and is not listed as moved"
    ]


def test_fixed_exam_moved_out_of_a_clash():
    exams = replace(EXAMS, fixed={"art": (0, 0), "biology": (0, 1)})
    placed = list(SOUND.items())

    assert check(exams, Timetable(placed, moved=["biology"])) == []


def test_fixed_exam_moved_out_of_a_blocked_slot():
    exams = replace(EXAMS, fixed={"art": (0, 1)}, blocked=frozenset({(0, 1)}))

    assert check(exams, Timetable(list(SOUND.items()), moved=["art"])) == []


def test_fixed_exam_that_could_have_stayed():
    exams = replace(EXAMS, fixed={"art": (0, 0), "biology": (1, 2)})

    assert check(exams, Timetable(list(SOUND.items()), moved=["biology"])) == [
        "biology was moved but could have stayed"
    ]


def test_moved_exam_that_fits_nowhere():
    exams = replace(EXAMS, fixed={"art": (0, 0), "biology": (0, 1)})
    placed = [(c, slot) for c, slot in SOUND.items() if c != "biology"]

    moved = Timetable(placed, unplaced=["biology"], moved=["biology"])
    assert check(exams, moved) == []
    assert check(exams, replace(moved, moved=[])) == [
        "biology left its fixed slot and is not listed as moved"
    ]


def test_moved_list_names_only_fixed_exams_that_moved():
    exams = replace(EXAMS, fixed={"art": (0, 0)})
    placed = list(SOUND.items())

    assert check(exams, Timetable(placed, moved=["drama"])) == [
        "drama is listed as moved but was not fixed"
    ]
    assert check(exams, Timetable(placed, moved=["art"])) == [
        "art is listed as moved but kept its slot"
    ]
