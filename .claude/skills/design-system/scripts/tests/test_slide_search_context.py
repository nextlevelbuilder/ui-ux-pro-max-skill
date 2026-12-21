"""search_with_context must infer every slide goal that slide-layout-logic.csv knows."""

import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from slide_search_core import DATA_DIR, search_with_context  # noqa: E402

with open(DATA_DIR / "slide-layout-logic.csv", newline="", encoding="utf-8") as f:
    LAYOUTS = {row["goal"]: row for row in csv.DictReader(f)}


def context(query):
    return search_with_context(query)["context"]


@pytest.mark.parametrize("goal", sorted(LAYOUTS))
def test_every_goal_in_the_layout_csv_can_be_named(goal):
    ctx = context(f"{goal} slide")
    assert ctx["inferred_goal"] == goal
    assert ctx["recommended_layout"] == LAYOUTS[goal]["layout_pattern"]


@pytest.mark.parametrize("query, goal", [
    ("call to action", "cta"),
    ("Call-to-action slide", "cta"),
    ("two calls to action", "cta"),
    ("call to actions", "cta"),
    ("title slide", "hook"),
    ("key metrics", "traction"),
    ("our teams", "team"),
])
def test_other_words_for_a_goal(query, goal):
    assert context(query)["inferred_goal"] == goal


@pytest.mark.parametrize("query, goal", [
    ("problem-solution slide", "problem"),
    ("cta-button", "cta"),
    ("pricing_table", "pricing"),
])
def test_hyphens_and_underscores_split_words(query, goal):
    assert context(query)["inferred_goal"] == goal


@pytest.mark.parametrize("query", [
    "investor expectations",   # "cta" is inside "expectations"
    "subtitle for the deck",   # "title" is inside "subtitle"
    "problematic churn",       # "problem" is inside "problematic"
])
def test_a_goal_inside_another_word_does_not_count(query):
    ctx = context(query)
    assert ctx["inferred_goal"] == "features"
    assert ctx["recommended_layout"] == LAYOUTS["features"]["layout_pattern"]


def test_a_query_that_names_no_goal_gets_the_features_row():
    ctx = context("investor pitch")
    assert ctx["inferred_goal"] == "features"
    assert ctx["recommended_layout"] == LAYOUTS["features"]["layout_pattern"]


# The five goals the search always knew keep their order, ahead of the rest
FIRST = ["problem", "solution", "cta", "hook", "traction"]
REST = [goal for goal in LAYOUTS if goal not in FIRST]


@pytest.mark.parametrize("earlier, later", [(a, b) for i, a in enumerate(FIRST) for b in FIRST[i + 1:] + REST[:1]])
def test_the_first_five_goals_keep_their_order(earlier, later):
    assert context(f"{later} and {earlier}")["inferred_goal"] == earlier


@pytest.mark.parametrize("earlier, later", list(zip(REST, REST[1:])))
def test_the_other_goals_follow_the_csv_order(earlier, later):
    assert context(f"{later} and {earlier}")["inferred_goal"] == earlier
