import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property
from typing import Literal

from palatable.days import parse_date
from palatable.problems import InputError, Problem
from palatable.reading import Exams

Rule = Literal[
    "shared_student",
    "back_to_back",
    "exams_in_a_day",
    "halls",
    "blocked",
    "day_left_out",
]
Blocked = Iterable[tuple[int | dt.date | str, int]]


@dataclass(frozen=True)
class Rules:
    """The rules in force. Slots are numbered from 0 across all the days.

    A set of slots is a whole number with one bit for each slot.
    """

    days: int
    slots: int
    halls: int | None
    exams_in_a_day: int
    back_to_back: bool
    blocked: int

    @cached_property
    def same_day(self) -> list[int]:
        """For each day, its slots."""
        day = (1 << self.slots) - 1
        return [day << self.slots * number for number in range(self.days)]

    @cached_property
    def neighbours(self) -> list[int]:
        """For each slot, the ones right before and after it in the same day."""
        return [
            ((1 << slot + 1) | (1 << slot >> 1)) & self.same_day[slot // self.slots]
            for slot in range(self.days * self.slots)
        ]

    @cached_property
    def too_close(self) -> list[int]:
        """For each slot, the ones its students can't sit another exam in."""
        return [
            1 << slot if self.back_to_back else 1 << slot | neighbours
            for slot, neighbours in enumerate(self.neighbours)
        ]


def resolve_rules(
    exams: Exams,
    halls: int | None,
    exams_in_a_day: int,
    back_to_back: bool,
    blocked: Blocked,
) -> Rules:
    problems: list[Problem] = []
    if halls is not None and halls < 1:
        problems.append(Problem("bad_hall_limit", "rules", value=str(halls)))
    if exams_in_a_day < 1:
        problems.append(Problem("bad_day_limit", "rules", value=str(exams_in_a_day)))
    blocked_slots = 0
    for day, slot in blocked:
        blocked_slots |= _blocked_slot(exams, day, slot, problems)
    if problems:
        raise InputError(problems)
    return Rules(
        days=exams.days,
        slots=exams.slots,
        halls=halls,
        exams_in_a_day=exams_in_a_day,
        back_to_back=back_to_back,
        blocked=blocked_slots,
    )


def _blocked_slot(
    exams: Exams, day: int | dt.date | str, slot: int, problems: list[Problem]
) -> int:
    number, dates = day, exams.dates or ()
    if not isinstance(day, int):
        date = parse_date(day)
        if date is None:
            problems.append(Problem("bad_date", "rules", value=str(day)))
            return 0
        if date in dates:
            number = dates.index(date) + 1
        elif dates and dates[0] < date < dates[-1] and 1 <= slot <= exams.slots:
            return 0  # The whole day is left out already.
        else:
            number = 0
    if not (1 <= number <= exams.days and 1 <= slot <= exams.slots):
        problems.append(
            Problem("blocked_outside", "rules", value=f"{day}, slot {slot}")
        )
        return 0
    return 1 << (number - 1) * exams.slots + slot - 1
