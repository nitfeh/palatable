import csv
import datetime as dt
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from io import StringIO

from palatable.days import ExamDays, Period, parse_date, resolve_days
from palatable.problems import InputError, Problem, Source

COLUMNS = ("course", "name", "halls", "day", "slot")

# A row's number and its cells, without the blank rows.
Row = tuple[int, list[str]]


@dataclass(frozen=True)
class Fixed:
    """The day and slot asked for, both counted from 1.

    `day` is None when `date` falls inside the exam period but is left out of it.
    """

    day: int | None
    slot: int
    date: dt.date | None = None


@dataclass(frozen=True)
class Course:
    id: str
    name: str = ""
    halls: int = 1
    fixed: Fixed | None = None


@dataclass(frozen=True)
class Exams:
    """The exams to schedule, and the days to do it in."""

    courses: tuple[Course, ...]
    students: dict[str, tuple[str, ...]]
    days: int
    slots: int
    dates: tuple[dt.date, ...] | None = None
    notices: tuple[Problem, ...] = ()


def read_exams(
    enrolments: str | bytes,
    courses: str | bytes | None = None,
    *,
    days: int | Period | Iterable[dt.date | str] = 5,
    slots: int = 5,
) -> Exams:
    """Reads the lists. Raises an InputError that holds everything wrong with them.

    With no course list, every enrolled course is scheduled, in one hall.
    """
    problems: list[Problem] = []
    notices: list[Problem] = []

    exam_days = resolve_days(days, problems)
    if slots < 1:
        problems.append(Problem("bad_slots", "days", value=str(slots)))
    students, enrolled = _read_enrolments(
        _decode(enrolments, "enrolments", problems), problems, notices
    )
    course_list = _decode(courses or "", "courses", problems)
    if course_list.strip():
        listed = _read_courses(course_list, exam_days, slots, problems, notices)
    else:
        listed = [Course(course) for course in enrolled]
    if problems:
        raise InputError(sorted(problems, key=_place))

    ids = {course.id for course in listed}
    for course, row in enrolled.items():
        if course not in ids:
            notices.append(
                Problem("course_not_listed", "enrolments", row=row, course=course)
            )
    return Exams(
        courses=tuple(listed),
        students={
            student: tuple(course for course in taken if course in ids)
            for student, taken in students.items()
        },
        days=exam_days.count,
        slots=slots,
        dates=exam_days.dates,
        notices=tuple(notices),
    )


def _place(problem: Problem) -> tuple[int, int]:
    sources = ("days", "enrolments", "courses")
    return sources.index(problem.source), problem.row or 0


def _decode(data: str | bytes, source: Source, problems: list[Problem]) -> str:
    try:
        text = data if isinstance(data, str) else data.decode()
    except UnicodeDecodeError:
        problems.append(Problem("not_utf8", source))
        return ""
    return text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def _read_enrolments(
    text: str, problems: list[Problem], notices: list[Problem]
) -> tuple[dict[str, list[str]], dict[str, int]]:
    """Gives each student's courses, and the row each course is first seen in."""
    separator = _enrolments_separator(text)
    if separator:
        rows = list(_split_csv(text, separator, "enrolments", problems))
    else:
        rows = list(_split_old(text, "enrolments", notices))
    if rows and rows[0][1][0].casefold() == "student":
        del rows[0]

    students: dict[str, list[str]] = {}
    enrolled: dict[str, int] = {}
    for row, (student, *cells) in rows:
        if not student:
            problems.append(Problem("no_student", "enrolments", row=row))
            continue
        taken = students.setdefault(student, [])
        for course in filter(None, cells):
            enrolled.setdefault(course, row)
            if course not in taken:
                taken.append(course)
    return students, enrolled


def _enrolments_separator(text: str) -> str | None:
    """Finds what separates the cells. None means the spaces of an old file."""
    lines = [line for line in text.split("\n") if line.strip()]
    if not lines:
        return None
    for separator in ",;\t":
        cells = _first_cells(lines[0], separator)
        if len(cells) > 1 and cells[0] == "student":
            return separator

    # A comma in a comment of an old file separates nothing.
    lines = [line for line in lines if not line.startswith("#")] or lines
    for part in (lines[0], "\n".join(lines)):
        separator = max(",;", key=part.count)
        if separator in part:
            return separator
    has_header = _first_cells(lines[0], "\t") == ["student"]
    return "\t" if has_header and "\t" in "".join(lines) else None


def _read_courses(
    text: str,
    exam_days: ExamDays | None,
    slots: int,
    problems: list[Problem],
    notices: list[Problem],
) -> list[Course]:
    first_line = next(line for line in text.split("\n") if line.strip())
    separators = [s for s in ",;\t" if "course" in _first_cells(first_line, s)]
    if not separators:
        return _read_old_courses(text, problems, notices)

    rows = list(_split_csv(text, separators[0], "courses", problems))
    if not rows:
        return []  # The header itself could not be read.
    (header_row, header), *rows = rows
    columns: dict[str, int] = {}
    for index, cell in enumerate(header):
        if cell.casefold() in COLUMNS and cell.casefold() not in columns:
            columns[cell.casefold()] = index
        elif cell:
            notices.append(
                Problem("column_not_used", "courses", row=header_row, value=cell)
            )

    courses = []
    for row, cells in rows:
        course, name, halls, day, slot = (
            cells[columns[c]] if columns.get(c, len(cells)) < len(cells) else ""
            for c in COLUMNS
        )
        if not course:
            problems.append(Problem("no_course", "courses", row=row))
            continue
        halls_needed = _whole(halls or "1")
        if not halls_needed:
            problems.append(Problem("bad_halls", "courses", row, course, halls))
        fixed = _read_fixed(row, course, day, slot, exam_days, slots, problems)
        courses.append((row, Course(course, name, halls_needed or 1, fixed)))
    return _each_once(courses, problems)


def _read_old_courses(
    text: str, problems: list[Problem], notices: list[Problem]
) -> list[Course]:
    """Reads an ID, a name, a level and a number of sections from each line."""
    rows = list(_split_old(text, "courses", notices))
    if rows and len(rows[0][1]) != 4 and re.search("[,;]", "".join(rows[0][1])):
        problems.append(Problem("no_course_header", "courses", row=rows[0][0]))
        return []

    courses = []
    for row, cells in rows:
        if len(cells) != 4:
            problems.append(
                Problem("not_four_values", "courses", row, value=" ".join(cells))
            )
            continue
        course, name, level, sections = cells
        # 0.1.2 reads a course with no sections: it needs no hall.
        halls = _whole(sections)
        if _whole(level.removeprefix("-")) is None:
            problems.append(Problem("bad_level", "courses", row, course, level))
        if halls is None:
            problems.append(Problem("bad_halls", "courses", row, course, sections))
        courses.append((row, Course(course, name, halls or 0)))
    return _each_once(courses, problems)


def _each_once(
    courses: list[tuple[int, Course]], problems: list[Problem]
) -> list[Course]:
    first_rows: dict[str, int] = {}
    for row, course in courses:
        first_row = first_rows.setdefault(course.id, row)
        if first_row != row:
            problems.append(
                Problem("course_twice", "courses", row, course.id, first_row=first_row)
            )
    return [course for _, course in courses]


def _read_fixed(
    row: int,
    course: str,
    day: str,
    slot: str,
    exam_days: ExamDays | None,
    slots: int,
    problems: list[Problem],
) -> Fixed | None:
    def problem(code: str, value: str | None = None) -> None:
        problems.append(Problem(code, "courses", row, course, value))

    if not day and not slot:
        return None
    if not day or not slot:
        problem("day_without_slot" if day else "slot_without_day")
        return None

    slot_number = _whole(slot)
    if not slot_number:
        problem("bad_slot", slot)
    elif slots >= 1 and slot_number > slots:
        problem("slot_outside", slot)

    if exam_days is None and (_whole(day) or parse_date(day)):
        return None  # Nothing to compare the day with: the exam days are wrong.
    day_number, day_date, code = _find_day(day, exam_days)
    if code:
        problem(code, day)
    return Fixed(day_number, slot_number or 0, day_date)


def _find_day(
    text: str, exam_days: ExamDays | None
) -> tuple[int | None, dt.date | None, str | None]:
    """Gives the day's number and date, or the code of what is wrong with it."""
    number, day = _whole(text), parse_date(text)
    if exam_days is None or (number is None and day is None):
        return None, None, "bad_day"
    dates = exam_days.dates
    if day is None:
        if not 1 <= number <= exam_days.count:
            return None, None, "day_outside"
        return number, dates[number - 1] if dates else None, None
    if dates is None:
        return None, None, "date_without_dates"
    if not exam_days.first <= day <= exam_days.last:
        return None, None, "day_outside"
    return dates.index(day) + 1 if day in dates else None, day, None


def _split_csv(
    text: str, separator: str, source: Source, problems: list[Problem]
) -> Iterator[Row]:
    reader = csv.reader(
        StringIO(text, newline=""),
        delimiter=separator,
        skipinitialspace=True,
        strict=True,
    )
    row = 0
    try:
        for row, cells in enumerate(reader, 1):
            cells = [cell.strip() for cell in cells]
            if any(cells):
                yield row, cells
    except csv.Error:
        problems.append(Problem("broken_quotes", source, row=row + 1))


def _split_old(text: str, source: Source, notices: list[Problem]) -> Iterator[Row]:
    lines = enumerate(text.split("\n"), 1)
    rows = [(row, line.split()) for row, line in lines if not line.startswith("#")]
    if any(cells for _, cells in rows):
        notices.append(Problem("old_format", source))
    yield from ((row, cells) for row, cells in rows if cells)


def _first_cells(line: str, separator: str) -> list[str]:
    # csv refuses a cell of more than 131,072 characters.
    line = line[:100_000]
    cells = next(csv.reader([line], delimiter=separator, skipinitialspace=True))
    return [cell.strip().casefold() for cell in cells]


def _whole(text: str) -> int | None:
    """Reads digits, in Arabic or Latin numerals. The longest number has nine."""
    return int(text) if re.fullmatch(r"\d{1,9}", text) else None
