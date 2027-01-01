"""VIEW: what the reports say."""

import altair as alt
import streamlit as st

import config
import controller
import model
from views import common
from views.common import count, say

state = st.session_state

BY_TYPE = "By task type"
BY_COURSE = "By course"


def show_insights(tasks):
    """The number of reports, and the average hours as a chart and as a table."""
    st.metric(say("Reports"), len(tasks))
    st.subheader(say("Average hours"))
    choice = st.segmented_control(say("How do you want to group them?"), [BY_TYPE, BY_COURSE],
                                  default=BY_TYPE, format_func=say, size="large", required=True,
                                  label_visibility="collapsed")
    if choice == BY_TYPE:
        summary = controller.summary_by("type_id", tasks)
        summary["Name"] = summary["type_id"].map(common.type_names())
    else:
        summary = controller.summary_by("course_id", tasks)
        names = common.course_names(common.courses_in_my_language())
        summary["Name"] = summary["course_id"].map(names)
        is_other_language = summary["Name"].isna()
        others = summary[is_other_language]["report_count"].sum()
        summary = summary[~is_other_language]
        if others:
            st.caption(say("{reports} about courses in the other language.",
                           reports=count(others, "report")))
        if summary.empty:
            return  # all of them are, so there is nothing to draw

    estimated, actual = say("Estimated"), say("Actual")
    summary = summary.rename(columns={"estimated_hours": estimated, "actual_hours": actual})
    show_chart(summary, choice, estimated, actual)
    st.caption(say("With only a few reports, an average can change a lot."))

    table = summary[["Name", estimated, actual]].rename(columns={"Name": say(choice)})
    st.table(table.style.format("{:.1f}", subset=[estimated, actual]), border="horizontal",
             hide_index=True)


def show_chart(summary, choice, estimated, actual):
    """Two bars for each row of the summary. estimated and actual are the names of its columns."""
    # The chart needs one row for each bar: Estimated and Actual under each other.
    bars = summary.melt(id_vars=["Name", "report_count"], value_vars=[estimated, actual],
                        var_name="Hours", value_name="Average")
    bars["Reports"] = bars["report_count"].map(lambda reports: count(reports, "report"))
    mark = "\u200f" if state.hebrew else ""  # invisible, keeps signs and numbers in their place
    bars["Label"] = bars["Name"] + mark + "|" + mark + bars["Reports"]

    chart = alt.Chart(bars).mark_bar(cornerRadiusEnd=4).encode(
        # The | in a label starts a new line, so the names fit on a phone.
        y=alt.Y("Label", sort=None, title=None,
                axis=alt.Axis(labelExpr="split(datum.label, '|')", labelLimit=170)),
        yOffset=alt.YOffset("Hours", sort=[estimated, actual]),
        x=alt.X("Average", title=say("Average hours"), axis=alt.Axis(tickMinStep=1)),
        color=alt.Color("Hours", title=None, legend=alt.Legend(orient="top", columns=1),
                        scale=alt.Scale(domain=[estimated, actual],
                                        range=[config.ESTIMATE_COLOR, config.ACTUAL_COLOR])),
        tooltip=[alt.Tooltip("Name", title=say(choice)), alt.Tooltip("Hours", title=say("Hours")),
                 alt.Tooltip("Average", title=say("Average hours"), format=".1f"),
                 alt.Tooltip("report_count", title=say("Reports"))],
    ).properties(height=alt.Step(20), padding={"right": 10})  # or the last number is cut off
    st.altair_chart(chart)


common.load_types()
try:
    finished = common.finished_tasks()
except model.SheetError as error:
    st.error(say(str(error)))
    st.stop()

common.banner("insights", say("What the reports say"))
with common.card("insights"):
    if len(finished) >= config.MIN_INSIGHT_REPORTS:
        show_insights(finished)
    else:
        st.write(say("We have {reports} so far. The chart appears when there are {needed}. "
                     "You can add one under **Report time**.",
                     reports=count(len(finished), "report"), needed=config.MIN_INSIGHT_REPORTS))
