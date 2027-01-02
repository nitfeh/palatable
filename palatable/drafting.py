from collections import Counter

from palatable.enrolment import Enrolment
from palatable.rules import Rules

TRIES = 10


class Draft:
    """A timetable being filled, and the slots still open to each course."""

    def __init__(self, enrolment: Enrolment, rules: Rules) -> None:
        self.enrolment = enrolment
        self.rules = rules
        self.slots: dict[int, int] = {}  # the slot each placed course has
        every_slot = (1 << rules.days * rules.slots) - 1
        self.open = [every_slot & ~rules.blocked] * len(enrolment.halls)
        self.sittings: Counter[tuple[int, int]] = Counter()  # by student and day
        self.halls_left = [rules.halls or 0] * (rules.days * rules.slots)
        if rules.halls is not None:
            for course, halls in enumerate(enrolment.halls):
                if halls > rules.halls:
                    self.open[course] = 0

    def copy(self) -> "Draft":
        copy = object.__new__(Draft)
        copy.enrolment, copy.rules = self.enrolment, self.rules
        copy.slots, copy.open = self.slots.copy(), self.open.copy()
        copy.sittings, copy.halls_left = self.sittings.copy(), self.halls_left.copy()
        return copy

    def place(self, course: int, slot: int) -> None:
        enrolment, rules, open_slots = self.enrolment, self.rules, self.open
        self.slots[course] = slot

        keep = ~rules.too_close[slot]
        for other in enrolment.shared[course]:
            open_slots[other] &= keep

        day = slot // rules.slots
        keep = ~rules.same_day[day]
        for student in enrolment.students[course]:
            self.sittings[student, day] += 1
            if self.sittings[student, day] == rules.exams_in_a_day:
                for other in enrolment.courses[student]:
                    open_slots[other] &= keep

        if rules.halls is not None and enrolment.halls[course]:
            self.halls_left[slot] -= enrolment.halls[course]
            left, keep = self.halls_left[slot], ~(1 << slot)
            for other, halls in enumerate(enrolment.halls):
                if halls > left:
                    open_slots[other] &= keep


def make_draft(
    enrolment: Enrolment, rules: Rules, kept: dict[int, int]
) -> dict[int, int]:
    """Gives each course a slot, where it finds one. `kept` holds the fixed exams.

    When courses are left over, tries again with those courses sooner, and keeps
    the try that leaves the fewest.
    """
    start = Draft(enrolment, rules)
    for course, slot in kept.items():
        start.place(course, slot)
    # A course with no open slot by now has none in any order.
    courses = [c for c, slots in enumerate(start.open) if c not in kept and slots]

    missed: Counter[int] = Counter()
    best, fewest = start.slots, len(courses)
    for _ in range(TRIES):
        draft = start.copy()
        left_over = _fill(draft, courses, missed)
        if len(left_over) < fewest:
            best, fewest = draft.slots, len(left_over)
        if not left_over:
            break
        missed.update(left_over)
    return best


def _fill(draft: Draft, courses: list[int], missed: Counter[int]) -> list[int]:
    """Places the course with the fewest open slots next, in the earliest one.

    Each earlier try that missed a course counts as one open slot fewer.
    """
    open_slots, shared = draft.open, draft.enrolment.shared
    waiting = set(courses)
    left_over = []
    while waiting:
        course = min(
            waiting,
            key=lambda c: (open_slots[c].bit_count() - missed[c], -len(shared[c]), c),
        )
        waiting.remove(course)
        slots = open_slots[course]
        if slots:
            draft.place(course, (slots & -slots).bit_length() - 1)
        else:
            left_over.append(course)
    return left_over
