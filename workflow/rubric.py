"""
Deterministic confidence weighting (Part 3, "Confidence Rubric").

This is deliberately the smallest possible module: one pure function, no
LLM calls, no I/O. That's the point - "a small deterministic function
(in code, not left to the LLM) computes the weighted total" is a literal
requirement, and putting it here means it can be unit-tested in
isolation and is trivially auditable by anyone asking "how exactly is
confidence computed?"
"""

from models.common import ConfidenceSubScores

COMPLETENESS_WEIGHT = 0.40
CONSISTENCY_WEIGHT = 0.30
SPECIFICITY_WEIGHT = 0.20
GROUNDING_WEIGHT = 0.10

assert (
    abs(
        (COMPLETENESS_WEIGHT + CONSISTENCY_WEIGHT + SPECIFICITY_WEIGHT + GROUNDING_WEIGHT) - 1.0
    )
    < 1e-9
), "Confidence rubric weights must sum to 1.0"


def compute_confidence(sub_scores: ConfidenceSubScores) -> float:
    """
    Compute the authoritative weighted confidence score from the judge's
    four sub-scores. This is the ONLY place this calculation happens -
    the judge's LLM call never produces this number itself.
    """
    total = (
        sub_scores.completeness * COMPLETENESS_WEIGHT
        + sub_scores.consistency * CONSISTENCY_WEIGHT
        + sub_scores.specificity * SPECIFICITY_WEIGHT
        + sub_scores.grounding * GROUNDING_WEIGHT
    )
    return round(total, 4)