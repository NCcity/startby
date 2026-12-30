"""Tests that use the screens the way a person does. All the numbers are invented.

They use a pretend sheet, so they never touch the real one.
"""

from datetime import timedelta

import pytest
from streamlit.testing.v1 import AppTest

import model
from pretend_sheet import BrokenTab


def open_app(test_mode=False):
    app = AppTest.from_file("../app.py", default_timeout=10)
    if test_mode:
        app.query_params["test"] = "1"
    return app.run()


def open_report_screen():
    app = AppTest.from_file("../views/report.py", default_timeout=10)
    app.session_state["test_mode"] = False
    return app.run()


def fill_in_plan(app, days_until_deadline=30, estimate=4, hours_per_day=1.5):
    today = model.current_time().date()
    app.pills(key="plan_type").select("T1")
    app.number_input(key="plan_estimate").set_value(estimate)
    app.date_input(key="plan_deadline").set_value(today + timedelta(days=days_until_deadline))
    app.number_input(key="plan_hours_per_day").set_value(hours_per_day)
    return app.button[0].click().run()


def all_text(app):
    return " ".join(part.value for part in [*app.title, *app.markdown, *app.error])


def test_planning_a_task_shows_a_start_date_and_a_code(tabs):
    app = fill_in_plan(open_app())
    assert app.title[0].value.startswith("Start by")
    assert app.code[0].value == tabs["plans"].rows[0][0]
    assert "just your own estimate" in all_text(app)


def test_a_late_start_shows_the_hours_per_day(tabs):
    app = fill_in_plan(open_app(), days_until_deadline=2, estimate=6)
    assert app.title[0].value == "Start :primary[today]"
    assert "3 hours a day" in all_text(app)


def test_a_task_that_does_not_fit(tabs):
    app = fill_in_plan(open_app(), days_until_deadline=2, estimate=30)
    assert app.title[0].value == "This does not fit"
    assert "15 hours a day" in all_text(app)


def test_a_past_deadline_gets_a_message_and_is_not_saved(tabs):
    app = fill_in_plan(open_app(), days_until_deadline=-1)
    assert "already passed" in all_text(app)
    assert app.number_input(key="plan_estimate").value == 4
    assert tabs["plans"].rows == []


def test_if_saving_fails_the_answers_stay_on_the_screen(tabs):
    app = open_app()
    tabs["plans"] = BrokenTab()
    app = fill_in_plan(app)
    assert "try again" in all_text(app)
    assert app.number_input(key="plan_estimate").value == 4


@pytest.mark.parametrize("test_mode, source", [(False, "web"), (True, "test")])
def test_rows_are_marked_with_their_source(tabs, test_mode, source):
    fill_in_plan(open_app(test_mode))
    assert tabs["plans"].rows[0][-1] == source


@pytest.mark.parametrize("test_mode, ending", [(False, ""), (True, "test=1")])
def test_the_links_between_the_screens_keep_test_mode(tabs, test_mode, ending):
    links = open_app(test_mode).get("page_link")
    assert [link.proto.query_string for link in links] == [ending] * 3


def test_reporting_with_a_plan_code(tabs):
    code = model.save_plan("T1", 4, 1.0, 4.0)
    app = open_report_screen()
    app.text_input(key="report_code").input(code.lower())
    app.number_input(key="report_actual").set_value(6)
    app.pills(key="report_on_time").select(True)
    app.button[0].click().run()
    assert app.title[0].value == "Saved, thank you"
    assert [metric.value for metric in app.metric] == ["4 h", "6 h"]
    assert tabs["reports"].rows[0][2] == code


def test_reporting_a_past_task_saves_a_plan_and_a_report(tabs):
    app = open_report_screen()
    app.segmented_control(key="report_choice").select("I already finished a task").run()
    app.pills(key="report_type").select("T4")
    app.number_input(key="report_estimate").set_value(2)
    app.number_input(key="report_actual").set_value(3)
    app.pills(key="report_on_time").select(False)
    app.button[0].click().run()
    assert app.title[0].value == "Saved, thank you"
    plan = dict(zip(model.TABLES["plans"], tabs["plans"].rows[0]))
    assert plan["is_retro"]
    assert plan["type_id"] == "T4"
    assert tabs["reports"].rows[0][2] == plan["plan_code"]


def open_insights(report_count):
    for _ in range(report_count):
        model.save_past_task("T1", 2, 1.0, 2.0, actual_hours=4, on_time=True)
    app = AppTest.from_file("../views/insights.py", default_timeout=10)
    app.session_state["test_mode"] = False
    return app.run()


def test_four_reports_are_not_enough_for_a_chart(tabs):
    assert "We have 4 reports so far" in all_text(open_insights(4))


def test_five_reports_show_the_averages(tabs):
    app = open_insights(5)
    assert app.metric[0].value == "5"
    table = app.dataframe[0].value
    assert table.to_dict("records") == [
        {"Task type": "Programming assignment", "Estimated": 2.0, "Actual": 4.0}]
