"""Deterministic ranking and tie-breaking engine.

Rule: Pure Python with zero OpenAI/LLM dependencies.
Sorts candidates by:
  1. final_score (descending)
  2. skill_score (descending)
  3. semantic_score (descending)
  4. candidate_name (ascending)
Then assigns 1-based sequential ranks.
"""

from typing import List
from src.models import CandidateResult


def rank_candidates(candidates: List[CandidateResult]) -> List[CandidateResult]:
    """Sort candidates using multi-tier deterministic tie-breaking and assign 1-based ranks.

    Tie-breaking order:
      1. final_score descending
      2. skill_score descending
      3. semantic_score descending
      4. candidate_name ascending (alphabetical)

    Args:
        candidates: List of unranked CandidateResult objects.

    Returns:
        New list of ranked CandidateResult objects with sequential 1-based ranks.
    """
    if not candidates:
        return []

    # Sort key:
    # - (-final_score) for descending
    # - (-skill_score) for descending
    # - (-semantic_score) for descending
    # - candidate_name.lower() for ascending
    sorted_candidates = sorted(
        candidates,
        key=lambda c: (
            -c.final_score,
            -c.skill_score,
            -c.semantic_score,
            c.candidate_name.lower(),
        ),
    )

    ranked_results: List[CandidateResult] = []
    for idx, cand in enumerate(sorted_candidates, start=1):
        # Create a new copy with rank assigned
        updated_cand = cand.model_copy(update={"rank": idx})
        ranked_results.append(updated_cand)

    return ranked_results
