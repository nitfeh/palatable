import random
from datetime import date

import pytest

from palatable import Course, Fixed, InputError, Period, read_exams
from palatable.problems import TEXTS
from tests.samples import ROOT

MAY = Period("2027-05-16", "2027-05-27", skip=["fri", "sat"])


def problems(enrolments="", courses=None, **options):
    """Each problem's code, row, course and value, leaving out what is not given."""
    with pytest.raises(InputError) as error:
        read_exams(enrolments, courses, **options)
    found = error.value.problems
    assert str(error.value).count("\n") == len(found) - 1
    return [
        tuple(x for x in (p.code, p.row, p.course, p.value) if x is not None)
        for p in found
    ]


def notices(exams):
    return [(notice.code, notice.source) for notice in exams.notices]


@pytest.mark.parametrize("separator", [",", ";", "\t"])
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_enrolments(separator, newline, encoding):
    rows = [
        ["Student", "first", "second", "third"],
        ["007", " MATH 1 ", "", "CS"],
        ["ليلى", "فيزياء", "MATH 1", ""],
        ["", "", "", ""],
        ["007", "CS", "ART", ""],
    ]
    text = newline.join(separator.join(row) for row in rows)

    for enrolments in (text.encode(encoding), text, "\ufeff" + text):
        exams = read_exams(enrolments)

        assert exams.students == {
            "007": ("MATH 1", "CS", "ART"),
            "ليلى": ("فيزياء", "MATH 1"),
        }
        assert exams.courses == tuple(map(Course, ["MATH 1", "CS", "فيزياء", "ART"]))
        assert exams.notices == ()


@pytest.mark.parametrize("separator", [",", ";"])
def test_enrolments_without_a_header(separator):
    exams = read_exams(f"1{separator}MATH 1\n2{separator}CS")

    assert exams.students == {"1": ("MATH 1",), "2": ("CS",)}


def test_header_alone_in_its_column():
    assert read_exams("student\n1\tMATH 1").students == {"1": ("MATH 1",)}
    assert read_exams("student\n1;MATH 1").students == {"1": ("MATH 1",)}


def test_separator_is_the_one_in_the_first_row():
    exams = read_exams('student;course\n1;"Intro; part 1"\n2;a, b, c, d')

    assert exams.students == {"1": ("Intro; part 1",), "2": ("a, b, c, d",)}


def test_course_list():
    exams = read_exams(
        "student,course\n1,CS\n1,MATH",
        "Halls,day,COURSE,name,slot\n,,MATH,رياضيات,\n٣,2,CS,Computing,1\n,,ART",
        days=3,
        slots=2,
    )

    assert exams.courses == (
        Course("MATH", "رياضيات"),
        Course("CS", "Computing", halls=3, fixed=Fixed(2, 1)),
        Course("ART"),
    )
    assert exams.students == {"1": ("CS", "MATH")}
    assert (exams.days, exams.slots) == (3, 2)


def test_course_that_is_not_listed():
    exams = read_exams("1,MATH,OLD\n2,OLD,NEW", "course\nMATH")

    assert exams.courses == (Course("MATH"),)
    assert exams.students == {"1": ("MATH",), "2": ()}
    assert [(n.code, n.row, n.course) for n in exams.notices] == [
        ("course_not_listed", 1, "OLD"),
        ("course_not_listed", 2, "NEW"),
    ]


def test_column_that_is_not_used():
    exams = read_exams("", "course,hall,halls,Halls\nMATH,9,2,7")

    assert exams.courses == (Course("MATH", halls=2),)
    assert [(n.code, n.value) for n in exams.notices] == [
        ("column_not_used", "hall"),
        ("column_not_used", "Halls"),
    ]


@pytest.mark.parametrize("empty", ["", b"", " \n\n", "\ufeff"])
def test_nothing_to_schedule(empty):
    exams = read_exams(empty, empty)

    assert (exams.courses, exams.students, exams.notices) == ((), {}, ())


def test_old_sample_files_read_like_their_csv():
    def read(kind):
        files = [ROOT / "files" / f"{name}.{kind}" for name in ("schedule", "courses")]
        return read_exams(*(file.read_bytes() for file in files))

    old, new = read("txt"), read("csv")

    assert old.courses == new.courses
    assert old.students == new.students
    assert len(old.courses) == 12
    assert old.courses[0] == Course("1901204", "LogicDesign", halls=3)
    assert notices(old) == [("old_format", "enrolments"), ("old_format", "courses")]
    assert notices(new) == []


def test_old_files():
    exams = read_exams(
        "# Student, courses\n007 \t CS  MATH\n\n007 ART",
        "# ID, name\nCS Computing 2 0\nMATH a,b -1 2\nART Art 1 1",
    )

    assert exams.students == {"007": ("CS", "MATH", "ART")}
    assert [course.halls for course in exams.courses] == [0, 2, 1]


def test_old_enrolments_with_a_header():
    exams = read_exams("student course course\n1 CS MATH")

    assert exams.students == {"1": ("CS", "MATH")}
    assert notices(exams) == [("old_format", "enrolments")]


def test_student_ids_that_start_with_a_hash():
    assert read_exams("#1,CS\n#2,ART").students == {"#1": ("CS",), "#2": ("ART",)}


def test_fixed_exams():
    def fixed(day, days):
        exams = read_exams("", f"course,day,slot\nCS,{day},2", days=days)
        return exams.courses[0].fixed

    assert fixed("3", 5) == Fixed(3, 2)
    # Friday 21 and Saturday 22 May are left out, so Sunday 23 is the sixth day.
    assert fixed("2027-05-23", MAY) == Fixed(6, 2, date(2027, 5, 23))
    assert fixed("6", MAY) == Fixed(6, 2, date(2027, 5, 23))
    assert fixed("2027-05-21", MAY) == Fixed(None, 2, date(2027, 5, 21))
    # The period starts on a Friday that is left out.
    friday = Period("2027-05-14", days=3, skip=["fri", "sat"])
    assert fixed("2027-05-14", friday) == Fixed(None, 2, date(2027, 5, 14))


@pytest.mark.parametrize(
    ("cells", "days", "expected"),
    [
        ("CS,0,,", 5, ("bad_halls", 2, "CS", "0")),
        ("CS,1.5,,", 5, ("bad_halls", 2, "CS", "1.5")),
        ("CS,-1,,", 5, ("bad_halls", 2, "CS", "-1")),
        (",2,,", 5, ("no_course", 2)),
        ("CS,1,2,", 5, ("day_without_slot", 2, "CS")),
        ("CS,1,,2", 5, ("slot_without_day", 2, "CS")),
        ("CS,1,monday,2", 5, ("bad_day", 2, "CS", "monday")),
        ("CS,1,16/05/2027,2", MAY, ("bad_day", 2, "CS", "16/05/2027")),
        ("CS,1,2027-02-30,2", MAY, ("bad_day", 2, "CS", "2027-02-30")),
        ("CS,1,0,2", 5, ("day_outside", 2, "CS", "0")),
        ("CS,1,6,2", 5, ("day_outside", 2, "CS", "6")),
        ("CS,1,2027-05-15,2", MAY, ("day_outside", 2, "CS", "2027-05-15")),
        ("CS,1,2027-05-28,2", MAY, ("day_outside", 2, "CS", "2027-05-28")),
        ("CS,1,2027-05-16,2", 5, ("date_without_dates", 2, "CS", "2027-05-16")),
        ("CS,1,1,0", 5, ("bad_slot", 2, "CS", "0")),
        ("CS,1,1,6", 5, ("slot_outside", 2, "CS", "6")),
    ],
)
def test_wrong_course(cells, days, expected):
    assert problems("", f"course,halls,day,slot\n{cells}", days=days) == [expected]


def test_wrong_old_course():
    assert problems("", "CS Computing 1\nART Art x 1\nMATH Maths 1 -1") == [
        ("not_four_values", 1, "CS Computing 1"),
        ("bad_level", 2, "ART", "x"),
        ("bad_halls", 3, "MATH", "-1"),
    ]


def test_csv_course_list_without_a_header():
    assert problems("", "CS,Computing\nART,Art") == [("no_course_header", 1)]


def test_course_listed_twice():
    with pytest.raises(InputError) as error:
        read_exams("", "course\nCS\n\nART\nCS")

    (problem,) = error.value.problems
    assert (problem.code, problem.row, problem.first_row) == ("course_twice", 5, 2)


def test_quotation_mark_that_never_closes():
    assert problems("", 'course,"halls\nCS,1') == [("broken_quotes", 1)]


def test_wrong_enrolments():
    assert problems("student,course\n,CS\n1,CS") == [("no_student", 2)]
    assert problems('1,CS\n2,"ART\n3,CS\n') == [("broken_quotes", 2)]
    assert problems("1,رياضيات".encode("cp1256")) == [("not_utf8",)]
    assert problems("1\tCS".encode("utf-16")) == [("not_utf8",)]


def test_every_problem_is_reported_together():
    found = problems(
        ",CS\n1,CS",
        "course,halls,day,slot\nCS,x,2027-05-16,9\nART,1,9,1\nCS,1,never,1",
        days=Period("2027-05-20", "2027-05-16"),
        slots=3,
    )

    assert found == [
        ("last_before_first", "2027-05-16"),
        ("no_student", 1),
        ("bad_halls", 2, "CS", "x"),
        ("slot_outside", 2, "CS", "9"),
        ("bad_day", 4, "CS", "never"),
        ("course_twice", 4, "CS"),
    ]
    assert problems("", slots=0) == [("bad_slots", "0")]


def test_problem_in_words():
    with pytest.raises(InputError, match=r"courses, row 2: the halls of CS are 'x'"):
        read_exams("", "course,halls\nCS,x")
    assert all(text == text.strip(". ") for text in TEXTS.values())


def test_any_text_is_read_or_refused_with_reasons():
    pieces = ["student", "course", "halls", "day", "slot", "1", "CS", "٣", "2027-05-16"]
    pieces += [
        ",",
        ",",
        ";",
        "\t",
        " ",
        "\n",
        "\n",
        '"',
        "#",
        "\ufeff",
        "\r",
        "\0",
        "-",
    ]
    chance = random.Random(1)
    for _ in range(5000):
        texts = ["".join(chance.choices(pieces, k=chance.randrange(25))) for _ in "ab"]
        try:
            exams = read_exams(*texts, days=chance.choice([3, MAY]))
        except InputError as error:
            assert error.problems and str(error)
        else:
            ids = [course.id for course in exams.courses]
            assert len(ids) == len(set(ids))
            assert all(set(taken) <= set(ids) for taken in exams.students.values())
