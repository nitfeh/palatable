from dataclasses import replace
from datetime import date

import pytest

from palatable import (
    Clash,
    Course,
    Exam,
    Exams,
    Fixed,
    InputError,
    Period,
    Unplaced,
    read_exams,
    schedule,
)


def fixed_exams(students, courses, **changes):
    """Exams fixed at a day and slot, over 2 days of 3 slots."""
    return replace(
        Exams(
            courses=tuple(Course(c, fixed=Fixed(*at)) for c, at in courses.items()),
            students={s: tuple(taken.split()) for s, taken in students.items()},
            days=2,
            slots=3,
        ),
        **changes,
    )


def moves(timetable):
    return {moved.course: moved.clashes for moved in timetable.moved}


def test_fixed_exams_that_do_not_clash_stay():
    exams = fixed_exams({"sara": "art bio"}, {"art": (1, 3), "bio": (1, 1)})
    timetable = schedule(exams)

    assert timetable.placed == (Exam("bio", 1, 1), Exam("art", 1, 3))
    assert timetable.moved == ()


@pytest.mark.parametrize(
    ("slot", "rule"), [((1, 1), "shared_student"), ((1, 2), "back_to_back")]
)
def test_exam_with_fewer_students_moves(slot, rule):
    students = {"sara": "art bio", "omar": "bio"}
    timetable = schedule(fixed_exams(students, {"art": (1, 1), "bio": slot}))

    (moved,) = timetable.moved
    assert moved.course == "art"
    assert moved.asked == Fixed(1, 1)
    assert moved.clashes == (Clash(rule, ("bio",)),)
    assert moved.given in timetable.placed


def test_later_id_moves_when_students_are_equal():
    exams = fixed_exams({"sara": "art bio"}, {"art": (1, 1), "bio": (1, 1)})

    assert moves(schedule(exams)) == {"bio": (Clash("shared_student", ("art",)),)}


def test_exam_in_the_most_clashes_moves_alone():
    # Bio clashes with both others, which don't clash with each other.
    students = {"sara": "art bio", "omar": "bio chem", "lina": "bio"}
    at = dict.fromkeys(["art", "bio", "chem"], (1, 1))

    assert moves(schedule(fixed_exams(students, at))) == {
        "bio": (Clash("shared_student", ("art", "chem")),)
    }


def test_exam_stays_when_a_later_move_made_room():
    # Of 6 halls with 3 to give, art moves first, then bio. Then art fits again.
    courses = {"art": 1, "bio": 3, "chem": 2}
    exams = Exams(
        tuple(Course(c, halls=n, fixed=Fixed(1, 1)) for c, n in courses.items()),
        {"sara": ("bio",), "omar": ("chem",), "lina": ("chem",)},
        days=1,
        slots=2,
    )
    timetable = schedule(exams, halls=3)

    assert moves(timetable) == {"bio": (Clash("halls", ("art", "chem")),)}
    assert timetable.halls_used == ((3, 3),)


def test_too_many_fixed_exams_in_a_day():
    at = {"art": (1, 1), "bio": (1, 3), "chem": (1, 5)}
    exams = fixed_exams({"sara": "art bio chem"}, at, slots=5)

    assert moves(schedule(exams)) == {
        "chem": (Clash("exams_in_a_day", ("art", "bio")),)
    }


def test_fixed_exam_in_a_blocked_slot():
    timetable = schedule(fixed_exams({}, {"art": (1, 1)}), blocked=[(1, 1)])

    assert moves(timetable) == {"art": (Clash("blocked"),)}
    assert timetable.moved[0].given == Exam("art", 1, 2)


def test_moved_exam_that_fits_nowhere():
    exams = fixed_exams({}, {"art": (1, 2)}, days=1)
    timetable = schedule(exams, blocked=[(1, 1), (1, 2), (1, 3)])

    assert timetable.moved[0].given is None
    assert [left.course for left in timetable.unplaced] == ["art"]


def test_course_that_needs_more_halls_than_exist():
    exams = Exams((Course("art", halls=3),), {}, days=2, slots=2)
    (left,) = schedule(exams, halls=2).unplaced

    assert left == Unplaced(
        "art",
        {
            "shared_student": 0,
            "back_to_back": 0,
            "exams_in_a_day": 0,
            "halls": 4,
            "blocked": 0,
        },
    )


def test_each_rule_counts_the_slots_it_takes():
    # Art and bio fill Sara's day 1. On day 2, drama has the only hall, then 2 blocked.
    at = {"art": (1, 1), "bio": (1, 3), "drama": (2, 1)}
    exams = fixed_exams({"sara": "art bio chem"}, at)
    exams = replace(exams, courses=(*exams.courses, Course("chem")))
    (left,) = schedule(exams, halls=1, blocked=[(2, 2), (2, 3)]).unplaced

    assert left.course == "chem"
    assert left.excluded == {
        "shared_student": 2,
        "back_to_back": 1,
        "exams_in_a_day": 3,
        "halls": 3,
        "blocked": 2,
    }


def test_crowding_and_students_with_exams_in_one_day():
    # Sara sits slots 1, 3 and 6: gaps of 2, 3 and 5 add 8 + 4 + 1. Omar adds none.
    students = {"sara": "art bio chem", "omar": "art", "lina": ""}
    at = {"art": (1, 1), "bio": (1, 3), "chem": (2, 3)}
    timetable = schedule(fixed_exams(students, at))

    assert timetable.crowding == 13 / 2
    assert timetable.same_day_students == 1
    assert timetable.halls_used == ((1, 0, 1), (0, 0, 1))


def test_unplaced_courses_add_no_crowding():
    exams = fixed_exams({"sara": "art bio"}, {"art": (1, 1), "bio": (1, 1)}, days=1)
    timetable = schedule(exams, blocked=[(1, 3)])

    assert len(timetable.unplaced) == 1
    assert timetable.crowding == 0


@pytest.mark.parametrize(("skip", "crowding"), [([], 16), (["fri", "sat"], 4)])
def test_a_free_weekend_counts_as_rest(skip, crowding):
    # With 1 slot a day, Thursday to Friday is 1 slot apart and to Sunday 3.
    exams = read_exams(
        "student\nsara,art,bio",
        "course,day,slot\nart,1,1\nbio,2,1",
        days=Period("2027-05-20", days=2, skip=skip),
        slots=1,
    )

    assert schedule(exams).crowding == crowding


def test_dates_in_the_result_and_the_rules():
    exams = read_exams(
        "student\nsara,art",
        "course,day,slot\nart,2027-05-21,1\nbio,2027-05-20,1",
        days=Period("2027-05-20", "2027-05-23", skip=["fri", "sat"]),
        slots=1,
    )
    timetable = schedule(exams, blocked=[("2027-05-20", 1), (date(2027, 5, 21), 1)])

    sunday = date(2027, 5, 23)
    assert timetable.placed == (Exam("art", 2, 1, sunday), Exam("bio", 2, 1, sunday))
    assert moves(timetable) == {
        "art": (Clash("day_left_out"),),
        "bio": (Clash("blocked"),),
    }


def test_notices_reach_the_result():
    timetable = schedule(read_exams("student,x\nsara,art,bio", "course\nart"))

    assert [(n.code, n.course) for n in timetable.notices] == [
        ("course_not_listed", "bio")
    ]


def test_every_wrong_rule_is_reported():
    exams = Exams((), {}, days=2, slots=3, dates=(date(2027, 5, 20), date(2027, 5, 23)))
    blocked = [(3, 1), (1, 0), ("20 May", 1), ("2027-05-24", 1), ("2027-05-21", 4)]
    with pytest.raises(InputError) as error:
        schedule(exams, halls=0, exams_in_a_day=0, blocked=blocked)

    assert [(p.code, p.value) for p in error.value.problems] == [
        ("bad_hall_limit", "0"),
        ("bad_day_limit", "0"),
        ("blocked_outside", "3, slot 1"),
        ("blocked_outside", "1, slot 0"),
        ("bad_date", "20 May"),
        ("blocked_outside", "2027-05-24, slot 1"),
        ("blocked_outside", "2027-05-21, slot 4"),
    ]
    assert str(error.value).startswith("rules: the number of halls is 0")
