from datetime import date

import pytest

from palatable import InputError, Period, read_exams


def dates(days):
    """The exam days as day-of-May numbers. 16 May 2027 is a Sunday."""
    exams = read_exams("", days=days)
    assert exams.days == len(exams.dates)
    assert {(day.year, day.month) for day in exams.dates} == {(2027, 5)}
    return [day.day for day in exams.dates]


def codes(days):
    with pytest.raises(InputError) as error:
        read_exams("", days=days)
    assert {problem.source for problem in error.value.problems} == {"days"}
    return [problem.code for problem in error.value.problems]


def test_number_of_days():
    exams = read_exams("", days=7)

    assert (exams.days, exams.dates) == (7, None)


@pytest.mark.parametrize(
    ("skip", "expected"),
    [
        ([], [16, 17, 18, 19, 20, 21, 22, 23]),
        (["fri", "sat"], [16, 17, 18, 19, 20, 23]),
        (["Saturday", " SUN "], [17, 18, 19, 20, 21]),
        (["fri", "sat", "2027-05-18", date(2027, 5, 19)], [16, 17, 20, 23]),
        (["2027-06-01"], [16, 17, 18, 19, 20, 21, 22, 23]),
    ],
)
def test_first_and_last_date(skip, expected):
    assert dates(Period("2027-05-16", "2027-05-23", skip=skip)) == expected


def test_number_of_exam_days_does_not_count_the_days_left_out():
    period = Period("2027-05-16", days=10, skip=["fri", "sat"])

    assert dates(period) == [16, 17, 18, 19, 20, 23, 24, 25, 26, 27]


def test_one_day():
    assert dates(Period("2027-05-16", "2027-05-16")) == [16]
    assert dates(Period(date(2027, 5, 16), days=1)) == [16]


def test_list_of_dates():
    assert dates(["2027-05-20", date(2027, 5, 16), "2027-05-20"]) == [16, 20]


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        (0, ["bad_days"]),
        (-3, ["bad_days"]),
        ([], ["no_days_left"]),
        (["2027-05-16", "16/05/2027"], ["bad_date"]),
        (Period("2027-02-30", days=3), ["bad_date"]),
        (Period("2027-05-16"), ["last_or_days"]),
        (Period("2027-05-16", "2027-05-20", days=3), ["last_or_days"]),
        (Period("2027-05-16", days=0), ["bad_days"]),
        (Period("2027-05-16", "2027-05-15"), ["last_before_first"]),
        (Period("2027-05-21", "2027-05-22", skip=["fri", "sat"]), ["no_days_left"]),
        (
            Period("2027-05-16", days=3, skip="mon tue wed thu fri sat sun".split()),
            ["no_days_left"],
        ),
        (
            Period("20270516", "soon", skip=["fry"]),
            ["bad_date", "bad_date", "bad_skip"],
        ),
    ],
)
def test_wrong_days(days, expected):
    assert codes(days) == expected
