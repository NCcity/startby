"""A pretend Google Sheet for the tests, so they never touch the real one."""

import model


class PretendSheet:
    """All the tabs together. Like Google, it gives us all of them in one answer."""

    def __init__(self, tabs):
        self.tabs = tabs

    def values_batch_get(self, names, options):
        return {"valueRanges": [{"values": self.tabs[name.strip("'")].values()} for name in names]}


class PretendTab:
    """Works like one tab of a Google Sheet, but only in memory. The first row is the headings."""

    def __init__(self, rows):
        self.all_rows = [list(row) for row in rows]
        self.col_count = len(rows[0])

    @property
    def rows(self):
        """All the rows without the headings."""
        return self.all_rows[1:]

    @property
    def records(self):
        """The same rows as dictionaries of field name and value."""
        return [dict(zip(self.all_rows[0], row)) for row in self.rows]

    def values(self):
        """All the rows the way Google sends them: without the empty cells at the end of a row."""
        rows = [list(row) for row in self.all_rows]
        for row in rows:
            while row and row[-1] == "":
                row.pop()
        return rows

    def append_row(self, cells, **options):
        self.all_rows.append(cells)

    def row_values(self, number):
        return self.all_rows[number - 1]

    def resize(self, cols):
        self.col_count = cols

    def update(self, values, first_cell):
        """Only what the model needs: add new headings at the end of the first row."""
        self.updated_cell = first_cell
        self.all_rows[0].extend(values[0])


class BrokenTab:
    """A tab that can't be reached."""

    def values(self):
        raise ConnectionError("no internet")

    def append_row(self, cells, **options):
        raise ConnectionError("no internet")


def use_tabs(monkeypatch, tabs):
    """Make the model use these tabs instead of the real sheet."""
    def open_tabs(tables):
        for tab in tabs.values():
            tab.spreadsheet = PretendSheet(tabs)
        return tabs
    open_tabs.clear = lambda: None
    monkeypatch.setattr(model, "open_tabs", open_tabs)
    model.read_tables.clear()
