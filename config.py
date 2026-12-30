"""All the numbers and names the app uses. Change them here, not in the code."""

# The correction factor
PRIOR_STRENGTH = 5  # the starting factor counts as much as this many reports
MIN_NOTEBOOK_REPORTS = 3  # use a factor from our notebook only if it has at least this many reports

# The start date
BUFFER_DAYS = 1  # spare days kept free before the deadline
MAX_HOURS_PER_DAY = 12  # more than this in one day does not fit

# How sure we are, by number of reports
MEDIUM_EVIDENCE_REPORTS = 5  # from this many reports the evidence is Medium, below it is Low
HIGH_EVIDENCE_REPORTS = 15  # from this many reports the evidence is High

# The Insights screen
MIN_INSIGHT_REPORTS = 5  # with fewer reports in total, we don't draw a chart
ESTIMATE_COLOR = "#8a94a0"  # grey, for what students estimated
ACTUAL_COLOR = "#0f766e"  # the app's accent colour, for the hours it really took

# What a user may enter
MIN_ESTIMATED_HOURS = 0.5  # smallest estimate we accept
MAX_ESTIMATED_HOURS = 100  # largest estimate we accept
MIN_ACTUAL_HOURS = 0.5  # smallest actual time we accept
MAX_ACTUAL_HOURS = 200  # largest actual time we accept
MIN_HOURS_PER_DAY = 0.5  # smallest number of free hours per day we accept

# Where a row came from
SOURCE_WEB = "web"  # a real entry
SOURCE_TEST = "test"  # an entry made in test mode

# Calculations
ROUNDING_DIGITS = 6  # hides tiny computer errors, such as 5.000000000000001 instead of 5

# The data
TIMEZONE = "Asia/Jerusalem"  # all times are Israel time, wherever the server runs
CACHE_SECONDS = 60  # how long we remember the sheet before reading it again
WAIT_SECONDS = 10  # how long we wait for Google before showing an error
CODE_CHARACTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0, O, 1 or I, because they look alike
CODE_LENGTH = 5  # characters in a plan code
FACTORS_FILE = "data/factors.csv"  # the results of our notebook

# The task types we start with: type_id, name, start_factor
TASK_TYPES = [
    ["T1", "Programming assignment", 1.0],
    ["T2", "Problem set", 1.0],
    ["T3", "Essay or report", 1.0],
    ["T4", "Presentation", 1.0],
    ["T5", "Reading and summary", 1.0],
]
