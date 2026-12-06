"""Convert an anchor-relative logit to the gym's bounded V-scale."""

from math import floor

# The gym's demo policy uses a one-logit step per V-scale designation.
LOGIT_PER_GRADE = 1.0


def proposed_grade(anchor_grade, difficulty):
    return min(12, max(0, floor(anchor_grade + difficulty / LOGIT_PER_GRADE + 0.5)))
