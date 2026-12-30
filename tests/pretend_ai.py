"""Pretend answers of the AI for the tests, so they never ask the real one."""


def make_question(level="easy", **changes):
    """One question the way the AI describes it. The changes replace some of its fields."""
    question = {"name": "1", "work": "Find the price", "steps": "Solve it", "level": level,
                "words_to_read": 0, "lecturer_minutes": 0, "words_to_write": 0,
                "text": "short answer"}
    return {**question, **changes}


# Two questions, for 4 hours together
QUESTIONS = [
    make_question("easy", lecturer_minutes=45),  # a student needs 2 times as long: 90 minutes
    make_question("medium", lecturer_minutes=50, name="2", work="Draw the graph"),  # 3 times: 150
]
