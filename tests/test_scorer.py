"""Unit tests for deterministic scoring engine and ranker."""

import pytest
from src.models import (
    CandidateProfile,
    CandidateResult,
    JobRequirements,
    LLMReview,
)
from src.ranker import rank_candidates
from src.scorer import (
    compute_education_score,
    compute_experience_score,
    compute_final_score,
    compute_llm_score,
    compute_skill_score,
    normalize_skill,
    score_candidate,
)


def test_normalize_skill():
    """Verify skill normalization, casing, whitespace, and alias mapping."""
    assert normalize_skill("  PyTorch Framework  ") == "pytorch"
    assert normalize_skill("Scikit Learn") == "scikit-learn"
    assert normalize_skill("AWS") == "amazon web services"
    assert normalize_skill("NLP") == "natural language processing"
    assert normalize_skill("") == ""


def test_compute_skill_score_exact_and_partial():
    """Verify 5/5 -> 100, 3/5 -> 60, 0/5 -> 0."""
    required = ["Python", "PyTorch", "NLP", "Docker", "SQL"]
    mandatory = ["Python", "PyTorch", "NLP"]

    # 5/5 match
    candidate_5 = ["Python", "PyTorch", "NLP", "Docker", "SQL"]
    score, matched, missing, missing_mand = compute_skill_score(candidate_5, required, mandatory)
    assert score == 100.0
    assert len(matched) == 5
    assert len(missing) == 0
    assert missing_mand == 0

    # 3/5 match (missing Docker & SQL)
    candidate_3 = ["Python", "PyTorch", "NLP"]
    score, matched, missing, missing_mand = compute_skill_score(candidate_3, required, mandatory)
    assert score == 60.0
    assert matched == ["Python", "PyTorch", "NLP"]
    assert missing == ["Docker", "SQL"]
    assert missing_mand == 0

    # 0/5 match
    candidate_0 = ["Java", "C++", "HTML"]
    score, matched, missing, missing_mand = compute_skill_score(candidate_0, required, mandatory)
    assert score == 0.0
    assert len(matched) == 0
    assert len(missing) == 5
    assert missing_mand == 3  # All 3 mandatory missing


def test_compute_skill_score_alias_and_casing():
    """Verify alias mapping and case insensitivity in skill matching."""
    required = ["PyTorch", "Scikit-Learn", "AWS"]
    mandatory = ["PyTorch"]
    candidate = ["pytorch framework", "sklearn", "amazon web services"]

    score, matched, missing, missing_mand = compute_skill_score(candidate, required, mandatory)
    assert score == 100.0
    assert matched == ["PyTorch", "Scikit-Learn", "AWS"]
    assert missing == []
    assert missing_mand == 0


def test_compute_skill_score_no_jd_requirements():
    """Verify neutral default of 70 when JD lists no required skills."""
    score, matched, missing, missing_mand = compute_skill_score(["Python"], [], [])
    assert score == 70.0
    assert matched == []
    assert missing == []
    assert missing_mand == 0


def test_compute_experience_score_meets_exceeds_partial():
    """Verify experience scoring formulas."""
    # Meets/exceeds: 5 yrs vs 3 yrs min -> 100
    score, concern = compute_experience_score(5.0, 3.0)
    assert score == 100.0
    assert concern is None

    # Partial: 1 yr vs 3 yrs min -> 33.33
    score, concern = compute_experience_score(1.0, 3.0)
    assert score == 33.33
    assert concern is None

    # Exact: 3 yrs vs 3 yrs min -> 100
    score, concern = compute_experience_score(3.0, 3.0)
    assert score == 100.0
    assert concern is None


def test_compute_experience_score_edge_cases():
    """Verify neutral defaults for missing JD requirement and missing candidate years."""
    # JD lists no min years -> 70
    score, concern = compute_experience_score(2.0, None)
    assert score == 70.0
    assert concern is None

    score, concern = compute_experience_score(2.0, 0.0)
    assert score == 70.0
    assert concern is None

    # Candidate years unverified -> 50 + concern flagged
    score, concern = compute_experience_score(None, 3.0)
    assert score == 50.0
    assert concern == "Experience duration unverified in resume"


def test_compute_education_score():
    """Verify education score mappings and neutral default."""
    assert compute_education_score("meets", True) == 100.0
    assert compute_education_score("related", True) == 70.0
    assert compute_education_score("not_met", True) == 30.0
    assert compute_education_score("unknown", True) == 50.0

    # JD silent on education -> 70.0 regardless of enum
    assert compute_education_score("not_met", False) == 70.0
    assert compute_education_score("meets", False) == 70.0


def test_compute_llm_score():
    """Verify LLM recommendation score mapping."""
    assert compute_llm_score("strong_match") == 100.0
    assert compute_llm_score("potential_match") == 70.0
    assert compute_llm_score("weak_match") == 40.0


def test_compute_final_score_weights_and_worked_example():
    """Verify PRD §9 worked example and weights."""
    # PRD worked example: semantic 91.40, skill 92.00, experience 100, education 100, llm 100
    # base = 0.40*91.40 + 0.25*92.00 + 0.15*100 + 0.10*100 + 0.10*100 = 36.56 + 23.00 + 15.00 + 10.00 + 10.00 = 94.56
    final, penalty = compute_final_score(
        semantic_score=91.40,
        skill_score=92.00,
        experience_score=100.0,
        education_score=100.0,
        llm_score=100.0,
        missing_mandatory_count=0,
    )
    assert final == 94.56
    assert penalty == 0.0

    # If 1 missing mandatory skill -> penalty = 5 -> final = 89.56
    final, penalty = compute_final_score(
        semantic_score=91.40,
        skill_score=92.00,
        experience_score=100.0,
        education_score=100.0,
        llm_score=100.0,
        missing_mandatory_count=1,
    )
    assert final == 89.56
    assert penalty == 5.0


def test_compute_final_score_penalty_cap_and_floor():
    """Verify penalty is capped at 15 and final score cannot drop below 0."""
    # 4 missing mandatory skills -> 4 * 5 = 20, but capped at 15
    final, penalty = compute_final_score(
        semantic_score=50.0,
        skill_score=50.0,
        experience_score=50.0,
        education_score=50.0,
        llm_score=50.0,
        missing_mandatory_count=4,
    )
    assert penalty == 15.0
    assert final == 35.0  # 50.0 base - 15.0 penalty

    # Floor at 0.0
    final, penalty = compute_final_score(
        semantic_score=10.0,
        skill_score=0.0,
        experience_score=0.0,
        education_score=0.0,
        llm_score=0.0,
        missing_mandatory_count=3,
    )
    # base = 0.40 * 10 = 4.0; penalty = 15 -> max(0, 4 - 15) = 0.0
    assert final == 0.0
    assert penalty == 15.0


def test_deterministic_ranking_and_tie_breaking():
    """Verify multi-tier deterministic tie breaking and rank assignment."""
    cand_a = CandidateResult(
        rank=0,
        candidate_name="Alice Chen",
        source_file="a.pdf",
        semantic_score=85.0,
        skill_score=90.0,
        experience_score=100.0,
        education_score=100.0,
        llm_score=100.0,
        mandatory_penalty=0.0,
        final_score=90.0,
        matched_skills=[],
        missing_skills=[],
        strengths=[],
        concerns=[],
        recommendation="strong_match",
    )

    # cand_b has same final_score as cand_c, but higher skill_score
    cand_b = cand_a.model_copy(update={"candidate_name": "Bob Smith", "final_score": 80.0, "skill_score": 85.0})
    cand_c = cand_a.model_copy(update={"candidate_name": "Carol White", "final_score": 80.0, "skill_score": 75.0})

    # cand_d and cand_e have same final_score & skill_score, but d has higher semantic_score
    cand_d = cand_a.model_copy(update={"candidate_name": "David", "final_score": 70.0, "skill_score": 60.0, "semantic_score": 80.0})
    cand_e = cand_a.model_copy(update={"candidate_name": "Edward", "final_score": 70.0, "skill_score": 60.0, "semantic_score": 70.0})

    # cand_f and cand_g have exact same scores -> tie broken alphabetically by candidate_name
    cand_f = cand_a.model_copy(update={"candidate_name": "Frank", "final_score": 60.0, "skill_score": 50.0, "semantic_score": 50.0})
    cand_g = cand_a.model_copy(update={"candidate_name": "George", "final_score": 60.0, "skill_score": 50.0, "semantic_score": 50.0})

    ranked = rank_candidates([cand_g, cand_e, cand_c, cand_a, cand_f, cand_d, cand_b])

    # Expected order: Alice Chen (90), Bob (80/85), Carol (80/75), David (70/60/80), Edward (70/60/70), Frank (60/50/50/Frank), George (60/50/50/George)
    names = [r.candidate_name for r in ranked]
    ranks = [r.rank for r in ranked]

    assert names == ["Alice Chen", "Bob Smith", "Carol White", "David", "Edward", "Frank", "George"]
    assert ranks == [1, 2, 3, 4, 5, 6, 7]
