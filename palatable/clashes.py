from collections import Counter, defaultdict
from collections.abc import Sequence
from itertools import combinations

from palatable.enrolment import Enrolment
from palatable.rules import Rule, Rules


def keep_fixed(
    enrolment: Enrolment, rules: Rules, fixed: dict[int, int], ids: Sequence[str]
) -> dict[int, int]:
    """Gives the fixed exams that can all keep their slots.

    Takes out the exam that clashes with the most others, then the one with fewer
    students, then the later ID, until nothing clashes.
    """
    kept = {
        course: slot
        for course, slot in fixed.items()
        if not find_clashes(enrolment, rules, {}, course, slot)
    }
    groups = _find_groups(enrolment, rules, kept)
    others = _find_others(enrolment, rules, kept, groups)
    groups_of = defaultdict(list)
    for group in groups:
        for course in group.needs:
            groups_of[course].append(group)

    moved = []
    while clashing := [course for course in kept if others[course]]:
        course = max(
            clashing,
            key=lambda c: (len(others[c]), -len(enrolment.students[c]), ids[c]),
        )
        del kept[course]
        moved.append(course)
        for other in others.pop(course):
            del others[other][course]
        for group in groups_of[course]:
            group.take_out(course, others)

    # Moving a later one can make room for an earlier one.
    for course in reversed(moved):
        if not find_clashes(enrolment, rules, kept, course, fixed[course]):
            kept[course] = fixed[course]
    return kept


def find_clashes(
    enrolment: Enrolment, rules: Rules, placed: dict[int, int], course: int, slot: int
) -> dict[Rule, list[int]]:
    """Gives each rule the course would break in the slot, and with which courses."""
    near = [other for other in enrolment.shared[course] if other in placed]
    found: dict[Rule, list[int]] = {
        "shared_student": [other for other in near if placed[other] == slot]
    }
    if not rules.back_to_back:
        neighbours = rules.neighbours[slot]
        found["back_to_back"] = [o for o in near if neighbours >> placed[o] & 1]

    day = slot // rules.slots
    same_day = {other for other in near if placed[other] // rules.slots == day}
    full_days: set[int] = set()
    for student in enrolment.students[course]:
        taken = same_day.intersection(enrolment.courses[student])
        if len(taken) >= rules.exams_in_a_day:
            full_days |= taken
    found["exams_in_a_day"] = sorted(full_days)
    found = {rule: sorted(courses) for rule, courses in found.items() if courses}

    halls = enrolment.halls
    if rules.halls is not None and halls[course]:
        beside = [o for o, other in placed.items() if other == slot and halls[o]]
        if sum(halls[other] for other in beside) + halls[course] > rules.halls:
            found["halls"] = sorted(beside)
    if rules.blocked >> slot & 1:
        found["blocked"] = []
    return found


class _Group:
    """Exams that break a limit together: one student's day, or one slot's halls."""

    def __init__(self, needs: dict[int, int], limit: int) -> None:
        self.needs = needs
        self.over = sum(needs.values()) - limit

    def take_out(self, course: int, others: dict[int, Counter[int]]) -> None:
        if self.over <= 0:
            return
        self.over -= self.needs.pop(course)
        if self.over <= 0:
            for one, other in combinations(self.needs, 2):
                _forget(others[one], other)
                _forget(others[other], one)


def _forget(clashes: Counter[int], other: int) -> None:
    clashes[other] -= 1
    if not clashes[other]:
        del clashes[other]


def _find_groups(
    enrolment: Enrolment, rules: Rules, kept: dict[int, int]
) -> list[_Group]:
    groups = []
    for taken in enrolment.courses:
        days: defaultdict[int, dict[int, int]] = defaultdict(dict)
        for course in taken:
            if course in kept:
                days[kept[course] // rules.slots][course] = 1
        groups += [_Group(needs, rules.exams_in_a_day) for needs in days.values()]
    if rules.halls is not None:
        slots: defaultdict[int, dict[int, int]] = defaultdict(dict)
        for course, slot in kept.items():
            if enrolment.halls[course]:
                slots[slot][course] = enrolment.halls[course]
        groups += [_Group(needs, rules.halls) for needs in slots.values()]
    return [group for group in groups if group.over > 0]


def _find_others(
    enrolment: Enrolment, rules: Rules, kept: dict[int, int], groups: list[_Group]
) -> dict[int, Counter[int]]:
    """For each course, the ones it clashes with and in how many ways."""
    others: dict[int, Counter[int]] = {}
    for course, slot in kept.items():
        too_close = rules.too_close[slot]
        others[course] = Counter(
            other
            for other in enrolment.shared[course]
            if other in kept and too_close >> kept[other] & 1
        )
    for group in groups:
        for one, other in combinations(group.needs, 2):
            others[one][other] += 1
            others[other][one] += 1
    return others
