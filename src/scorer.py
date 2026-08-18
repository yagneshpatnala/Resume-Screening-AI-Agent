"""Deterministic scoring engine for candidate evaluations.

Rule: Pure Python with zero OpenAI/LLM dependencies.
Calculates all sub-scores, weights, penalties, and neutral defaults.
"""

import re
from typing import List, Optional, Set, Tuple

from src.config import (
    EDUCATION_SCORE_MAP,
    LLM_RECOMMENDATION_SCORE_MAP,
    MANDATORY_SKILL_PENALTY,
    NEUTRAL_DEFAULT_CANDIDATE_MISSING,
    NEUTRAL_DEFAULT_JD,
    PENALTY_CAP,
    SKILL_ALIASES,
    WEIGHT_EDUCATION,
    WEIGHT_EXPERIENCE,
    WEIGHT_LLM,
    WEIGHT_SEMANTIC,
    WEIGHT_SKILL,
)
from src.models import (
    CandidateProfile,
    CandidateResult,
    EducationMatch,
    JobRequirements,
    LLMReview,
    Recommendation,
)


def normalize_skill(skill: str) -> str:
    """Normalize a skill string: lowercase, strip, collapse whitespace, and map through aliases."""
    if not skill:
        return ""
    # Lowercase & strip
    cleaned = skill.lower().strip()
    # Collapse whitespace runs
    cleaned = re.sub(r"\s+", " ", cleaned)
    # Map alias if available
    return SKILL_ALIASES.get(cleaned, cleaned)


def is_skill_matched(required_skill: str, candidate_skills: List[str]) -> bool:
    """Check if a required skill is matched by any candidate skill.

    Handles:
      1. Exact normalized & alias-mapped match
      2. Multi-token splitting (e.g., 'Natural Language Processing / NLP' matches 'NLP' or 'NLP / LLM')
      3. Substring containment for meaningful tokens (length >= 3)
    """
    if not required_skill:
        return False

    norm_req = normalize_skill(required_skill)
    req_parts = [normalize_skill(p) for p in re.split(r"[/,&|+]", required_skill) if p.strip()]

    for cand in candidate_skills:
        if not cand:
            continue
        norm_cand = normalize_skill(cand)
        cand_parts = [normalize_skill(p) for p in re.split(r"[/,&|+]", cand) if p.strip()]

        # 1. Exact or alias equality
        if norm_req == norm_cand:
            return True

        # 2. Part-wise exact match
        for rp in req_parts:
            for cp in cand_parts:
                if rp == cp:
                    return True
                # Meaningful token containment (e.g. 'pytorch' in 'pytorch framework' or 'deep learning' in 'deep learning architectures')
                if len(cp) >= 3 and len(rp) >= 3:
                    if cp in rp or rp in cp:
                        return True

        # 3. Whole phrase containment
        if len(norm_cand) >= 3 and len(norm_req) >= 3:
            if norm_cand in norm_req or norm_req in norm_cand:
                return True

    return False


def compute_skill_score(
    candidate_skills: List[str],
    required_skills: List[str],
    mandatory_skills: List[str],
) -> Tuple[float, List[str], List[str], int]:
    """Compute explicit skill score, matched skills, missing skills, and missing mandatory count.

    - Uses robust token and alias normalization.
    - Preserves JD original casing for returned matched and missing lists.
    - If JD lists no required skills, returns neutral default (70.0).

    Returns:
        Tuple of (skill_score, matched_skills, missing_skills, missing_mandatory_count).
    """
    if not required_skills:
        return NEUTRAL_DEFAULT_JD, [], [], 0

    matched: List[str] = []
    missing: List[str] = []

    for req in required_skills:
        if is_skill_matched(req, candidate_skills):
            matched.append(req)
        else:
            missing.append(req)

    # Missing mandatory skills count
    missing_mandatory_count = 0
    for mand in mandatory_skills:
        if not is_skill_matched(mand, candidate_skills):
            missing_mandatory_count += 1

    score = (len(matched) / len(required_skills)) * 100.0
    return round(score, 2), matched, missing, missing_mandatory_count


def compute_experience_score(
    candidate_years: Optional[float],
    min_years_required: Optional[float],
) -> Tuple[float, Optional[str]]:
    """Compute experience sub-score (0-100) and optional unverified concern.

    - JD states no requirement -> 70.0 (NEUTRAL_DEFAULT_JD)
    - Candidate years is None -> 50.0 (NEUTRAL_DEFAULT_CANDIDATE_MISSING) + flag concern
    - Otherwise -> 100 * min(1.0, candidate_years / min_years_required)
    """
    if min_years_required is None or min_years_required <= 0:
        return NEUTRAL_DEFAULT_JD, None

    if candidate_years is None:
        return NEUTRAL_DEFAULT_CANDIDATE_MISSING, "Experience duration unverified in resume"

    # Candidate has explicit years
    score = 100.0 * min(1.0, max(0.0, candidate_years) / min_years_required)
    return round(score, 2), None


def compute_education_score(
    education_match: EducationMatch,
    has_jd_education_requirement: bool,
) -> float:
    """Compute education sub-score (0-100).

    - If JD has no education requirement -> 70.0 (NEUTRAL_DEFAULT_JD)
    - Otherwise -> maps meets (100), related (70), not_met (30), unknown (50)
    """
    if not has_jd_education_requirement:
        return NEUTRAL_DEFAULT_JD

    return EDUCATION_SCORE_MAP.get(education_match, NEUTRAL_DEFAULT_JD)


def compute_llm_score(recommendation: Recommendation) -> float:
    """Compute LLM qualitative recommendation sub-score (0-100).

    - strong_match -> 100.0
    - potential_match -> 70.0
    - weak_match -> 40.0
    """
    return LLM_RECOMMENDATION_SCORE_MAP.get(recommendation, 40.0)


def compute_final_score(
    semantic_score: float,
    skill_score: float,
    experience_score: float,
    education_score: float,
    llm_score: float,
    missing_mandatory_count: int,
) -> Tuple[float, float]:
    """Calculate deterministic final weighted score and mandatory skill penalty.

    base = 0.40*semantic + 0.25*skill + 0.15*experience + 0.10*education + 0.10*llm
    penalty = min(PENALTY_CAP, missing_mandatory_count * MANDATORY_SKILL_PENALTY)
    final_score = round(max(0.0, base - penalty), 2)

    Returns:
        Tuple of (final_score, penalty).
    """
    base = (
        WEIGHT_SEMANTIC * semantic_score
        + WEIGHT_SKILL * skill_score
        + WEIGHT_EXPERIENCE * experience_score
        + WEIGHT_EDUCATION * education_score
        + WEIGHT_LLM * llm_score
    )

    penalty = min(PENALTY_CAP, missing_mandatory_count * MANDATORY_SKILL_PENALTY)
    final_score = round(max(0.0, base - penalty), 2)
    return final_score, penalty


def score_candidate(
    source_file: str,
    jd: JobRequirements,
    profile: CandidateProfile,
    review: LLMReview,
    semantic_score: float,
) -> CandidateResult:
    """Evaluate candidate across all sub-scores and return an unranked CandidateResult."""
    # 1. Skill score
    skill_score, matched_skills, missing_skills, missing_mandatory = compute_skill_score(
        candidate_skills=profile.skills,
        required_skills=jd.required_skills,
        mandatory_skills=jd.mandatory_skills,
    )

    # 2. Experience score
    exp_score, exp_concern = compute_experience_score(
        candidate_years=profile.years_of_experience,
        min_years_required=jd.min_years_experience,
    )

    # 3. Education score
    has_edu_req = bool(jd.education_requirements and len(jd.education_requirements) > 0)
    edu_score = compute_education_score(review.education_match, has_edu_req)

    # 4. LLM score
    llm_score = compute_llm_score(review.recommendation)

    # 5. Final weighted score with penalty
    final_score, penalty = compute_final_score(
        semantic_score=semantic_score,
        skill_score=skill_score,
        experience_score=exp_score,
        education_score=edu_score,
        llm_score=llm_score,
        missing_mandatory_count=missing_mandatory,
    )

    # Consolidate concerns (including neutral policy flags)
    concerns = list(review.concerns)
    if exp_concern and exp_concern not in concerns:
        concerns.append(exp_concern)

    return CandidateResult(
        rank=0,  # Rank will be assigned deterministically by ranker.py
        candidate_name=profile.candidate_name,
        source_file=source_file,
        semantic_score=round(semantic_score, 2),
        skill_score=skill_score,
        experience_score=exp_score,
        education_score=edu_score,
        llm_score=llm_score,
        mandatory_penalty=penalty,
        final_score=final_score,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        strengths=review.strengths,
        concerns=concerns,
        recommendation=review.recommendation,
    )
