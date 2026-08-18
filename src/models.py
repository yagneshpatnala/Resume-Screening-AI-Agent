"""Data models and schemas for the Resume Screening AI Agent."""

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field

EducationMatch = Literal["meets", "related", "not_met", "unknown"]
Recommendation = Literal["strong_match", "potential_match", "weak_match"]
ErrorStage = Literal["parse", "extract_profile", "llm_review", "scoring"]


class JobRequirements(BaseModel):
    """Structured requirements extracted from a Job Description."""

    role_title: str = Field(description="Title of the role")
    required_skills: list[str] = Field(
        default_factory=list,
        description="Core skills strictly required for the role",
    )
    preferred_skills: list[str] = Field(
        default_factory=list,
        description="Good-to-have / preferred skills",
    )
    mandatory_skills: list[str] = Field(
        default_factory=list,
        description="Skills explicitly marked as mandatory, non-negotiable, or must-have",
    )
    responsibilities: list[str] = Field(
        default_factory=list,
        description="Key job responsibilities and duties",
    )
    education_requirements: list[str] = Field(
        default_factory=list,
        description="Degrees or academic requirements listed in JD",
    )
    experience_requirements: list[str] = Field(
        default_factory=list,
        description="Experience requirements mentioned in JD",
    )
    min_years_experience: float | None = Field(
        default=None,
        description="Minimum years of experience required (null if not specified)",
    )


class CandidateProfile(BaseModel):
    """Structured profile extracted from a candidate's resume."""

    candidate_name: str = Field(description="Full name of candidate")
    email: str | None = Field(default=None, description="Candidate contact email")
    phone: str | None = Field(default=None, description="Candidate phone number")
    education: list[str] = Field(
        default_factory=list,
        description="Degrees, institutions, fields of study",
    )
    skills: list[str] = Field(
        default_factory=list,
        description="Explicit technical and professional skills mentioned",
    )
    experience: list[str] = Field(
        default_factory=list,
        description="Work experience items and roles held",
    )
    years_of_experience: float | None = Field(
        default=None,
        description="Total relevant professional experience in years",
    )
    certifications: list[str] = Field(
        default_factory=list,
        description="Professional certifications and credentials",
    )
    projects: list[str] = Field(
        default_factory=list,
        description="Key projects mentioned in resume",
    )


class LLMReview(BaseModel):
    """Qualitative review and evaluation produced by LLM."""

    strengths: list[str] = Field(
        default_factory=list,
        description="Key candidate strengths relevant to the JD",
    )
    matched_requirements: list[str] = Field(
        default_factory=list,
        description="Specific JD requirements the candidate satisfies",
    )
    missing_requirements: list[str] = Field(
        default_factory=list,
        description="Specific JD requirements the candidate lacks",
    )
    relevant_experience: list[str] = Field(
        default_factory=list,
        description="Evidence of relevant experience from resume",
    )
    concerns: list[str] = Field(
        default_factory=list,
        description="Potential gaps, missing evidence, or concerns",
    )
    education_match: EducationMatch = Field(
        description="Degree match classification: meets, related, not_met, unknown"
    )
    recommendation: Recommendation = Field(
        description="Overall qualitative recommendation: strong_match, potential_match, weak_match"
    )


class CandidateResult(BaseModel):
    """Scored and ranked candidate evaluation result."""

    rank: int = Field(description="Final ranking position (1-based)")
    candidate_name: str = Field(description="Candidate name")
    source_file: str = Field(description="Filename of the resume")
    semantic_score: float = Field(description="Semantic similarity score (0-100)")
    skill_score: float = Field(description="Explicit skill match score (0-100)")
    experience_score: float = Field(description="Experience score (0-100)")
    education_score: float = Field(description="Education match score (0-100)")
    llm_score: float = Field(description="LLM qualitative recommendation score (0-100)")
    mandatory_penalty: float = Field(description="Penalty applied for missing mandatory skills")
    final_score: float = Field(description="Deterministic final weighted score (0-100)")
    matched_skills: list[str] = Field(
        default_factory=list,
        description="Required skills matched by candidate",
    )
    missing_skills: list[str] = Field(
        default_factory=list,
        description="Required skills missing from candidate",
    )
    strengths: list[str] = Field(
        default_factory=list,
        description="Key strengths",
    )
    concerns: list[str] = Field(
        default_factory=list,
        description="Key concerns or unverified items",
    )
    recommendation: Recommendation = Field(
        description="Recommendation classification"
    )


class ProcessingError(BaseModel):
    """Error encountered during processing of a specific resume."""

    source_file: str = Field(description="Filename that failed")
    stage: ErrorStage = Field(
        description="Stage where failure occurred: parse, extract_profile, llm_review, scoring"
    )
    error: str = Field(description="Error message or exception details")


class RunConfigMetadata(BaseModel):
    """Configuration metadata saved with results."""

    llm_model: str
    embedding_model: str
    weights: dict[str, float]


class RunCounts(BaseModel):
    """Run count statistics."""

    processed: int
    succeeded: int
    failed: int


class ResultsEnvelope(BaseModel):
    """Top-level JSON output structure."""

    job_title: str
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    config: RunConfigMetadata
    counts: RunCounts
    results: list[CandidateResult]
    errors: list[ProcessingError]
