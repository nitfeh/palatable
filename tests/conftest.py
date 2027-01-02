import pytest

from palatable.course import Course
from palatable.student import Student


@pytest.fixture(autouse=True)
def forget_earlier_tests(monkeypatch):
    """0.1.2 remembers every course and student it has seen."""
    monkeypatch.setattr(Course, "_all_courses", {})
    monkeypatch.setattr(Student, "_all_students", set())
