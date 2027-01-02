from dataclasses import dataclass

from palatable.reading import Exams


@dataclass(frozen=True)
class Enrolment:
    """Who takes what. Courses and students are numbered as they are listed."""

    halls: list[int]  # the halls each course needs
    students: list[list[int]]  # the students of each course
    courses: list[list[int]]  # the courses of each student
    shared: list[dict[int, int]]  # the students each course shares with others


def enrolment_of(exams: Exams) -> Enrolment:
    numbers = {course.id: number for number, course in enumerate(exams.courses)}
    courses = [
        [numbers[course] for course in dict.fromkeys(taken) if course in numbers]
        for taken in exams.students.values()
    ]
    students: list[list[int]] = [[] for _ in numbers]
    shared: list[dict[int, int]] = [{} for _ in numbers]
    for student, taken in enumerate(courses):
        for course in taken:
            students[course].append(student)
            others = shared[course]
            for other in taken:
                if other != course:
                    others[other] = others.get(other, 0) + 1
    return Enrolment(
        halls=[course.halls for course in exams.courses],
        students=students,
        courses=courses,
        shared=shared,
    )
