"""pytest reads this file by itself. Every test can ask for the tabs below."""

import pytest

import config
import model
from pretend_sheet import PretendTab, use_tabs


@pytest.fixture
def tabs(monkeypatch):
    """Three pretend tabs: the task types are filled in, the other two are empty."""
    tabs = {name: PretendTab(columns) for name, columns in model.TABLES.items()}
    tabs["task_types"].rows = config.TASK_TYPES
    use_tabs(monkeypatch, tabs)
    return tabs
