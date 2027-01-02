from palatable.clashes import find_clashes, keep_fixed
from palatable.drafting import make_draft
from palatable.enrolment import Enrolment, enrolment_of
from palatable.reading import Exams
from palatable.rules import Blocked, Rule, Rules, resolve_rules
from palatable.timetable import Clash, Exam, Moved, Timetable, Unplaced


def schedule(
    exams: Exams,
    *,
    halls: int | None = None,
    exams_in_a_day: int = 2,
    back_to_back: bool = False,
    blocked: Blocked = (),
) -> Timetable:
    """Gives each exam a slot, and reports the ones that fit nowhere.

    `halls` is the number in each slot, unlimited when None. `exams_in_a_day` is the
    most a student may have, and `back_to_back` allows two in a row. `blocked` holds
    the day and slot of each slot to leave empty. Raises an InputError for a rule that
    makes no sense.
    """
    rules = resolve_rules(exams, halls, exams_in_a_day, back_to_back, blocked)
    enrolment = enrolment_of(exams)
    fixed = {
        number: (course.fixed.day - 1) * exams.slots + course.fixed.slot - 1
        for number, course in enumerate(exams.courses)
        if course.fixed and course.fixed.day is not None
    }
    kept = keep_fixed(enrolment, rules, fixed, [course.id for course in exams.courses])
    slots = make_draft(enrolment, rules, kept)
    return _report(exams, enrolment, rules, fixed, kept, slots)


def _report(
    exams: Exams,
    enrolment: Enrolment,
    rules: Rules,
    fixed: dict[int, int],
    kept: dict[int, int],
    slots: dict[int, int],
) -> Timetable:
    placed = {
        number: _exam(exams, number, slot)
        for number, slot in sorted(slots.items(), key=lambda item: (item[1], item[0]))
    }
    unplaced, moved = [], []
    for number, course in enumerate(exams.courses):
        if number not in slots:
            excluded = _count_excluded(enrolment, rules, slots, number)
            unplaced.append(Unplaced(course.id, excluded))
        if course.fixed and number not in kept:
            clashes = (Clash("day_left_out"),)
            if number in fixed:
                found = find_clashes(enrolment, rules, kept, number, fixed[number])
                clashes = tuple(
                    Clash(rule, tuple(exams.courses[other].id for other in others))
                    for rule, others in found.items()
                )
            moved.append(Moved(course.id, course.fixed, placed.get(number), clashes))

    halls_used = [[0] * exams.slots for _ in range(exams.days)]
    for number, slot in slots.items():
        halls_used[slot // exams.slots][slot % exams.slots] += enrolment.halls[number]
    crowding, same_day_students = _measure_students(exams, enrolment, slots)
    return Timetable(
        placed=tuple(placed.values()),
        unplaced=tuple(unplaced),
        moved=tuple(moved),
        crowding=crowding,
        same_day_students=same_day_students,
        halls_used=tuple(map(tuple, halls_used)),
        notices=exams.notices,
    )


def _exam(exams: Exams, number: int, slot: int) -> Exam:
    day, slot = divmod(slot, exams.slots)
    date = exams.dates[day] if exams.dates else None
    return Exam(exams.courses[number].id, day + 1, slot + 1, date)


def _count_excluded(
    enrolment: Enrolment, rules: Rules, slots: dict[int, int], course: int
) -> dict[Rule, int]:
    """Counts the slots each rule takes from a course. Two rules may share a slot."""
    same_slot = neighbours = full_days = full_slots = 0
    for other in enrolment.shared[course]:
        if other in slots:
            same_slot |= 1 << slots[other]
            neighbours |= rules.neighbours[slots[other]]

    for student in enrolment.students[course]:
        days = [
            slots[o] // rules.slots for o in enrolment.courses[student] if o in slots
        ]
        for day in set(days):
            if days.count(day) >= rules.exams_in_a_day:
                full_days |= rules.same_day[day]

    halls = enrolment.halls
    if rules.halls is not None and halls[course]:
        left = [rules.halls - halls[course]] * (rules.days * rules.slots)
        for other, slot in slots.items():
            left[slot] -= halls[other]
        full_slots = sum(1 << slot for slot, free in enumerate(left) if free < 0)

    return {
        "shared_student": same_slot.bit_count(),
        "back_to_back": 0 if rules.back_to_back else neighbours.bit_count(),
        "exams_in_a_day": full_days.bit_count(),
        "halls": full_slots.bit_count(),
        "blocked": rules.blocked.bit_count(),
    }


def _measure_students(
    exams: Exams, enrolment: Enrolment, slots: dict[int, int]
) -> tuple[float, int]:
    """Gives the crowding score and the students with more than one exam in a day.

    Two exams of a student that are 1 to 5 slots apart add 16, 8, 4, 2 or 1. A date
    left out still counts as the slots it would have had.
    """
    days = list(range(exams.days))
    if exams.dates:
        days = [(date - exams.dates[0]).days for date in exams.dates]
    total = same_day = 0
    for taken in enrolment.courses:
        times = sorted(slots[course] for course in taken if course in slots)
        sat = [time // exams.slots for time in times]
        same_day += len(set(sat)) < len(sat)
        times = [
            days[day] * exams.slots + time % exams.slots
            for day, time in zip(sat, times, strict=True)
        ]
        for index, time in enumerate(times):
            for later in times[index + 1 : index + 6]:
                total += 32 >> later - time
    students = sum(1 for taken in enrolment.courses if taken)
    return total / students if students else 0.0, same_day
