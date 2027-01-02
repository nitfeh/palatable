import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date, datetime

from palatable.problems import Problem

NAMES = "monday tuesday wednesday thursday friday saturday sunday".split()
WEEKDAYS = {name: day for day, full in enumerate(NAMES) for name in (full, full[:3])}


@dataclass(frozen=True)
class Period:
    """Exam days by date: from `first`, to `last` or for a number of `days`.

    `skip` holds the weekdays (`fri` or `friday`) and the dates left out.
    """

    first: date | str
    last: date | str | None = None
    days: int | None = None
    skip: Iterable[date | str] = ()


@dataclass(frozen=True)
class ExamDays:
    count: int
    dates: tuple[date, ...] | None = None
    # The period the dates come from. It may start or end on a date left out.
    first: date | None = None
    last: date | None = None


def resolve_days(
    days: int | Period | Iterable[date | str], problems: list[Problem]
) -> ExamDays | None:
    """Works out the exam days. Adds to `problems` and returns None when it can't."""
    if isinstance(days, int):
        if days >= 1:
            return ExamDays(days)
        problems.append(Problem("bad_days", "days", value=str(days)))
        return None
    if isinstance(days, Period):
        return _resolve_period(days, problems)

    found = {_read_date(day, problems) for day in days}
    if None in found:
        return None
    return _dated(sorted(found), problems)


def parse_date(value: date | str) -> date | None:
    """Reads a date written as 2027-05-16."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    parts = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value.strip())
    try:
        return date(*map(int, parts.groups())) if parts else None
    except ValueError:
        return None


def _resolve_period(period: Period, problems: list[Problem]) -> ExamDays | None:
    before = len(problems)
    first = _read_date(period.first, problems)
    last = None if period.last is None else _read_date(period.last, problems)
    weekdays, dates = _read_skip(period.skip, problems)

    if (period.last is None) == (period.days is None):
        problems.append(Problem("last_or_days", "days"))
    elif period.days is not None and period.days < 1:
        problems.append(Problem("bad_days", "days", value=str(period.days)))
    elif first and last and last < first:
        problems.append(Problem("last_before_first", "days", value=str(last)))
    if len(problems) > before:
        return None

    exam_dates = list(_exam_dates(first, last, period.days, weekdays, dates))
    return _dated(exam_dates, problems, first, last)


def _exam_dates(
    first: date,
    last: date | None,
    days: int | None,
    weekdays: set[int],
    dates: set[date],
) -> Iterator[date]:
    """The dates that stay, up to the last one or until there are enough of them."""
    if len(weekdays) == 7:
        return
    final = (last or date.max).toordinal()
    found = 0
    for ordinal in range(first.toordinal(), final + 1):
        day = date.fromordinal(ordinal)
        if day.weekday() not in weekdays and day not in dates:
            yield day
            found += 1
            if found == days:
                return


def _dated(
    dates: list[date],
    problems: list[Problem],
    first: date | None = None,
    last: date | None = None,
) -> ExamDays | None:
    if not dates:
        problems.append(Problem("no_days_left", "days"))
        return None
    return ExamDays(len(dates), tuple(dates), first or dates[0], last or dates[-1])


def _read_date(value: date | str, problems: list[Problem]) -> date | None:
    found = parse_date(value)
    if found is None:
        problems.append(Problem("bad_date", "days", value=str(value)))
    return found


def _read_skip(
    skip: Iterable[date | str], problems: list[Problem]
) -> tuple[set[int], set[date]]:
    weekdays, dates = set(), set()
    for value in skip:
        name = value.strip().lower() if isinstance(value, str) else ""
        found = parse_date(value)
        if found:
            dates.add(found)
        elif name in WEEKDAYS:
            weekdays.add(WEEKDAYS[name])
        else:
            problems.append(Problem("bad_skip", "days", value=str(value)))
    return weekdays, dates
