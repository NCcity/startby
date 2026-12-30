"""pytest reads this file by itself. Every test can ask for the tabs below."""

import pytest

import model
from pretend_sheet import PretendTab, use_tabs


@pytest.fixture
def tabs(monkeypatch):
    """Four pretend tabs: the task types and subjects are filled in, the other two are empty."""
    tabs = {name: PretendTab([columns] + model.FIRST_ROWS.get(name, []))
            for name, columns in model.TABLES.items()}
    use_tabs(monkeypatch, tabs)
    return tabs


@pytest.fixture(autouse=True)
def no_real_ai(monkeypatch):
    """The tests never ask the real AI, even on a computer that has a key."""
    monkeypatch.setattr(model, "ai_is_ready", lambda: False)
