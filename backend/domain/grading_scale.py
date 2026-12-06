"""Convert an anchor-relative logit to the gym's bounded V-scale."""

from math import floor

# The gym's demo policy uses a one-logit step per V-scale designation.
LOGIT_PER_GRADE = 1.0

# Consensus tie-breaking for adjacent grades in the experience class.  The coach
# is afraid a newcomer will struggle if a line is under-labeled (shown easier
# than it climbs); over-labeling only costs a practice line.  Used with the
# replication counts when adjacent grades tie on occurrence.
UNDER_LABEL_PENALTY = 2
OVER_LABEL_PENALTY = 1


def proposed_grade(anchor_grade, difficulty):
    return min(12, max(0, floor(anchor_grade + difficulty / LOGIT_PER_GRADE + 0.5)))


def mislabel_penalty(chosen, replicated):
    """Cost of displaying ``chosen`` when a replication produced ``replicated``."""
    if chosen == replicated:
        return 0
    return UNDER_LABEL_PENALTY if chosen < replicated else OVER_LABEL_PENALTY
