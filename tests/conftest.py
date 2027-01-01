"""pytest reads this file by itself. Every test can ask for the tabs below."""

import pytest

import model
from pretend_ai import QUESTIONS, make_details
from pretend_sheet import PretendTab, use_tabs


@pytest.fixture
def tabs(monkeypatch):
    """Pretend tabs: the one with the task types is filled in, and the others are empty."""
    tabs = {name: PretendTab([columns] + model.FIRST_ROWS.get(name, []))
            for name, columns in model.TABLES.items()}
    use_tabs(monkeypatch, tabs)
    return tabs


@pytest.fixture(autouse=True)
def no_real_ai(monkeypatch):
    """The tests never ask the real AI. The pretend one always finds 2 questions, for 4 hours, and
    does not know the deadline, the course or the kind of task."""
    monkeypatch.setattr(model, "read_assignment", lambda **assignment: QUESTIONS)
    monkeypatch.setattr(model, "find_details", lambda **assignment: make_details())
