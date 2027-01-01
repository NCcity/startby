"""Pretend answers of the AI for the tests, so they never ask the real one."""


def make_question(minutes=0, **changes):
    """One question the way the AI describes it. The changes replace some of its fields."""
    question = {"name": "1", "work": "Find the price", "level": "easy",
                "steps": [{"step": "Solve it", "minutes": minutes}], "trial_and_error": 0}
    return {**question, **changes}


# Two questions, for 4 hours together
QUESTIONS = [
    make_question(60, trial_and_error=30),
    make_question(110, trial_and_error=40, name="2", work="Draw the graph", level="medium"),
]


def make_details(deadline=None, course_id="", type_id=""):
    """What the AI sees in an assignment. At first, it sees nothing."""
    return {"deadline": deadline, "course_id": course_id, "type_id": type_id}
