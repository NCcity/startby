"""A pretend Google Sheet for the tests, so they never touch the real one."""

import model


class PretendTab:
    """Works like one tab of a Google Sheet, but only in memory."""

    def __init__(self, columns, rows=()):
        self.columns = columns
        self.rows = [list(row) for row in rows]

    def get_all_records(self, **options):
        return [dict(zip(self.columns, row)) for row in self.rows]

    def append_row(self, cells, **options):
        self.rows.append(cells)


class BrokenTab:
    """A tab that can't be reached."""

    def get_all_records(self, **options):
        raise ConnectionError("no internet")

    def append_row(self, cells, **options):
        raise ConnectionError("no internet")


def use_tabs(monkeypatch, tabs):
    """Make the model use these tabs instead of the real sheet."""
    def open_tabs():
        return tabs
    open_tabs.clear = lambda: None
    monkeypatch.setattr(model, "open_tabs", open_tabs)
    model.load_task_types.clear()
    model.load_plans.clear()
    model.load_reports.clear()
