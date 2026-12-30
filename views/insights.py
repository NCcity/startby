"""VIEW: what the reports say."""

import altair as alt
import streamlit as st

import config
import controller
import model
from views import common

task_types = common.get_task_types()

try:
    tasks = common.finished_tasks()
except model.SheetError as error:
    st.error(str(error))
    st.stop()

st.title("What the reports say")

if len(tasks) < config.MIN_INSIGHT_REPORTS:
    st.write(f"We have {common.count(len(tasks), 'report')} so far. "
             f"The chart appears when there are {config.MIN_INSIGHT_REPORTS}. "
             "You can add one under **Report time**.")
    st.stop()

st.metric("Reports", len(tasks))

summary = controller.summary_by_type(tasks, task_types)
summary = summary.rename(columns={
    "name": "Task type", "report_count": "Reports",
    "estimated_hours": "Estimated", "actual_hours": "Actual"})

# The chart needs one row for each bar: Estimated and Actual under each other.
bars = summary.melt(id_vars=["Task type", "Reports"], value_vars=["Estimated", "Actual"],
                    var_name="Hours", value_name="Average")
bars["Label"] = bars["Task type"] + "|" + bars["Reports"].map(
    lambda reports: common.count(reports, "report"))

chart = alt.Chart(bars).mark_bar(cornerRadiusEnd=4).encode(
    # The | in a label starts a new line, so the names fit on a phone.
    y=alt.Y("Label", sort=None, title=None,
            axis=alt.Axis(labelExpr="split(datum.label, '|')", labelLimit=170)),
    yOffset=alt.YOffset("Hours", sort=["Estimated", "Actual"]),
    x=alt.X("Average", title="Average hours"),
    color=alt.Color("Hours", title=None, legend=alt.Legend(orient="top"), scale=alt.Scale(
        domain=["Estimated", "Actual"], range=[config.ESTIMATE_COLOR, config.ACTUAL_COLOR])),
    tooltip=["Task type", "Hours", alt.Tooltip("Average", format=".1f"), "Reports"],
).properties(height=alt.Step(20))

st.subheader("Average hours by task type")
st.altair_chart(chart)
st.caption("With only a few reports, an average can change a lot.")

one_decimal = st.column_config.NumberColumn(format="%.1f")
st.dataframe(summary[["Task type", "Estimated", "Actual"]], hide_index=True,
             column_config={"Estimated": one_decimal, "Actual": one_decimal})
