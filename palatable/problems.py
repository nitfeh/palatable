from dataclasses import dataclass
from typing import Literal

Source = Literal["enrolments", "courses", "days", "rules"]

TEXTS = {
    # Errors in either list
    "not_utf8": "this is not UTF-8 text. Save the file as UTF-8",
    "broken_quotes": "the quotation marks do not pair up",
    # Errors in the enrolments
    "no_student": "the student is missing",
    # Errors in the course list
    "no_course": "the course is missing",
    "no_course_header": "the first row must name the columns: course, name, halls, "
    "day, slot",
    "not_four_values": "{value!r} is not an ID, a name, a level and a number of "
    "sections",
    "bad_level": "the level of {course} is {value!r}, not a whole number",
    "bad_halls": "the halls of {course} are {value!r}, not a whole number from 1",
    "course_twice": "{course} is already in row {first_row}",
    "day_without_slot": "{course} has a day but no slot",
    "slot_without_day": "{course} has a slot but no day",
    "bad_day": "the day of {course} is {value!r}, not a day number or a date like "
    "2027-05-16",
    "bad_slot": "the slot of {course} is {value!r}, not a whole number from 1",
    "day_outside": "the day of {course} is {value}, outside the exam days",
    "slot_outside": "the slot of {course} is {value}, more than there are in a day",
    "date_without_dates": "the day of {course} is {value}, but the exam days have no "
    "dates",
    # Errors in the exam days
    "bad_days": "the number of days is {value}, not a whole number from 1",
    "bad_slots": "the number of slots is {value}, not a whole number from 1",
    "bad_date": "{value!r} is not a date. Write dates like 2027-05-16",
    "bad_skip": "{value!r} is not a weekday like fri, or a date like 2027-05-16",
    "last_or_days": "give the last date or the number of days, one of them",
    "last_before_first": "the last date, {value}, is before the first",
    "no_days_left": "every date is left out",
    # Errors in the rules
    "bad_hall_limit": "the number of halls is {value}, not a whole number from 1",
    "bad_day_limit": "the most exams in a day is {value}, not a whole number from 1",
    "blocked_outside": "the blocked slot, day {value}, is outside the exam days",
    # Notices
    "old_format": "read as a list separated by spaces, so an ID with a space in it "
    "counts as two",
    "course_not_listed": "{course} is not in the course list and is left out",
    "column_not_used": "the column {value!r} is not used",
}


@dataclass(frozen=True)
class Problem:
    """Something wrong in the input, or worth knowing about it.

    `code` is a key of `TEXTS`. `row` counts from 1, as a spreadsheet does.
    """

    code: str
    source: Source
    row: int | None = None
    course: str | None = None
    value: str | None = None
    first_row: int | None = None

    def __str__(self) -> str:
        where = self.source if self.row is None else f"{self.source}, row {self.row}"
        return f"{where}: {TEXTS[self.code].format(**vars(self))}"


class InputError(ValueError):
    """Raised with every problem in the input, not only the first."""

    def __init__(self, problems: list[Problem]) -> None:
        super().__init__("\n".join(map(str, problems)))
        self.problems = tuple(problems)
