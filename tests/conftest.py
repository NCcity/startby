"""pytest reads this file by itself. Every test can ask for the tabs below."""

import pytest

import model
from pretend_sheet import PretendTab, use_tabs

QUESTIONS = [
    {"name": "1", "work": "Find the price", "steps": "solve it (90 min)", "minutes": 90},
    {"name": "2", "work": "Draw the graph", "steps": "draw it (150 min)", "minutes": 150},
]


@pytest.fixture
def tabs(monkeypatch):
    """Three pretend tabs: the task types are filled in, and the other two are empty."""
    tabs = {name: PretendTab([columns] + model.FIRST_ROWS.get(name, []))
            for name, columns in model.TABLES.items()}
    use_tabs(monkeypatch, tabs)
    return tabs


@pytest.fixture(autouse=True)
def no_real_ai(monkeypatch):
    """The tests never ask the real AI. The pretend one always finds 2 questions, for 4 hours."""
    monkeypatch.setattr(model, "read_assignment", lambda **assignment: QUESTIONS)
