"""Pretend answers of the AI for the tests, so they never ask the real one."""


def make_question(look_up=0, solve=0, mistakes=0, write=0, **texts):
    """One question the way the AI describes it. The numbers are minutes."""
    return {"name": "1", "work": "Find the price", "steps": "Solve it", **texts,
            "look_up": look_up, "solve": solve, "mistakes": mistakes, "write": write}


# Two questions, for 4 hours together
QUESTIONS = [
    make_question(look_up=10, solve=40, mistakes=30, write=10),
    make_question(look_up=20, solve=70, mistakes=45, write=15, name="2", work="Draw the graph"),
]
