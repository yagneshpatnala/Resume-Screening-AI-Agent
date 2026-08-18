"""LLM client for structured extraction and candidate review.

Supports Groq (default high-speed inference), OpenAI, and offline MockLLMClient.
"""

import json
import logging
import time
from typing import Optional, Type, TypeVar
from pydantic import BaseModel

from src.config import (
    BACKOFF_BASE_SECONDS,
    EVALUATION_SYSTEM_PROMPT,
    EXTRACTION_HONESTY_RULE,
    GROQ_API_KEY,
    GROQ_MODEL,
    MAX_RESUME_CHARS,
    MAX_RETRIES,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)
from src.models import (
    CandidateProfile,
    JobRequirements,
    LLMReview,
)

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GroqLLMClient:
    """High-speed Groq inference client using JSON schema structured outputs and backoff retries."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        import groq

        self.api_key = api_key or GROQ_API_KEY
        if not self.api_key:
            raise ValueError(
                "GROQ_API_KEY is not set. Please set it in your environment or .env file."
            )
        self.model = model or GROQ_MODEL
        self.client = groq.Groq(api_key=self.api_key)

    def _call_with_retries(
        self,
        schema: Type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> T:
        """Call Groq API with JSON mode, retry backoff, and Pydantic validation."""
        last_exception = None
        schema_def = json.dumps(schema.model_json_schema())
        augmented_system = (
            f"{system_prompt}\n\n"
            f"You MUST return a strictly valid JSON object conforming to this JSON Schema:\n{schema_def}"
        )

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": augmented_system},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.0,
                )
                content = response.choices[0].message.content
                if not content:
                    raise ValueError("Received empty response from Groq API")

                return schema.model_validate_json(content)

            except Exception as e:
                last_exception = e
                logger.warning(
                    "Groq API call attempt %d/%d failed: %s",
                    attempt,
                    MAX_RETRIES,
                    type(e).__name__,
                )
                if attempt < MAX_RETRIES:
                    sleep_time = BACKOFF_BASE_SECONDS * (2 ** (attempt - 1))
                    time.sleep(sleep_time)

        raise RuntimeError(
            f"Groq API call failed after {MAX_RETRIES} attempts: {last_exception}"
        ) from last_exception

    def extract_jd(self, jd_text: str) -> JobRequirements:
        """Extract structured JobRequirements from raw Job Description text."""
        system_prompt = (
            "You are an expert HR analyst. Extract structured requirements from the provided job description.\n"
            f"{EXTRACTION_HONESTY_RULE}\n"
            "CRITICAL SKILL EXTRACTION RULE: For 'required_skills', 'preferred_skills', and 'mandatory_skills', "
            "extract clean, atomic technical skills, tools, and frameworks as individual concise keywords "
            "(e.g., ['Python', 'PyTorch', 'NLP', 'Machine Learning', 'Docker', 'SQL', 'Git']) rather than full descriptive sentences.\n"
            "Identify mandatory skills (explicitly required/must-have) vs preferred skills vs general required skills. "
            "Extract minimum years of experience as a float if stated; if none stated, return null."
        )
        user_prompt = f"Job Description:\n{jd_text}"

        return self._call_with_retries(JobRequirements, system_prompt, user_prompt)

    def extract_candidate(self, resume_text: str) -> CandidateProfile:
        """Extract structured CandidateProfile from cleaned resume text."""
        system_prompt = (
            "You are an expert resume parsing analyst. Extract the candidate's profile from the resume.\n"
            f"{EXTRACTION_HONESTY_RULE}\n"
            "Extract candidate_name (full real name, e.g. 'Grace Hopper' or 'Alice Chen'), email, phone, education, "
            "skills (as a clean list of individual technical skills, languages, frameworks, tools), "
            "experience, years_of_experience (as a float, or null if unstated), certifications, and projects."
        )
        truncated_text = resume_text[:MAX_RESUME_CHARS]
        user_prompt = f"Resume Content:\n{truncated_text}"

        return self._call_with_retries(CandidateProfile, system_prompt, user_prompt)

    def evaluate_candidate(
        self,
        jd_text: str,
        profile: CandidateProfile,
        resume_text: str,
    ) -> LLMReview:
        """Evaluate candidate fit against JD and produce qualitative review."""
        truncated_text = resume_text[:MAX_RESUME_CHARS]
        profile_json = profile.model_dump_json(indent=2)

        user_prompt = (
            f"Job Description:\n{jd_text}\n\n"
            f"Extracted Candidate Profile:\n{profile_json}\n\n"
            f"Candidate Resume Text (truncated if long):\n{truncated_text}\n\n"
            "Provide an objective, evidence-based review with:\n"
            "- strengths (list of strings)\n"
            "- matched_requirements (list of strings)\n"
            "- missing_requirements (list of strings)\n"
            "- relevant_experience (list of strings)\n"
            "- concerns (list of strings)\n"
            "- education_match ('meets' | 'related' | 'not_met' | 'unknown')\n"
            "- recommendation ('strong_match' | 'potential_match' | 'weak_match')"
        )

        return self._call_with_retries(LLMReview, EVALUATION_SYSTEM_PROMPT, user_prompt)


class LLMClient:
    """Production OpenAI client using structured outputs and exponential backoff retries."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        import openai
        from openai import OpenAI

        self.api_key = api_key or OPENAI_API_KEY
        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY is not set. Please set it in your environment or .env file."
            )
        self.model = model or OPENAI_MODEL
        self.client = OpenAI(api_key=self.api_key)

    def _call_with_retries(
        self,
        schema: Type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> T:
        """Call OpenAI structured outputs with retry and exponential backoff."""
        last_exception = None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                completion = self.client.beta.chat.completions.parse(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format=schema,
                    temperature=0.0,
                )
                message = completion.choices[0].message
                if message.parsed:
                    return message.parsed
                elif message.content:
                    return schema.model_validate_json(message.content)
                else:
                    raise ValueError("Received empty structured response from OpenAI API")

            except Exception as e:
                last_exception = e
                logger.warning(
                    "OpenAI API call attempt %d/%d failed: %s",
                    attempt,
                    MAX_RETRIES,
                    type(e).__name__,
                )
                if attempt < MAX_RETRIES:
                    sleep_time = BACKOFF_BASE_SECONDS * (2 ** (attempt - 1))
                    time.sleep(sleep_time)

        raise RuntimeError(
            f"OpenAI API call failed after {MAX_RETRIES} attempts: {last_exception}"
        ) from last_exception

    def extract_jd(self, jd_text: str) -> JobRequirements:
        """Extract structured JobRequirements from raw Job Description text."""
        system_prompt = (
            "You are an expert HR analyst. Extract structured requirements from the provided job description.\n"
            f"{EXTRACTION_HONESTY_RULE}\n"
            "Identify mandatory skills (explicitly required/must-have) vs preferred skills vs general required skills. "
            "Extract minimum years of experience as a number if stated; if none stated, return null."
        )
        user_prompt = f"Job Description:\n{jd_text}"

        return self._call_with_retries(JobRequirements, system_prompt, user_prompt)

    def extract_candidate(self, resume_text: str) -> CandidateProfile:
        """Extract structured CandidateProfile from cleaned resume text."""
        system_prompt = (
            "You are an expert resume parsing analyst. Extract the candidate's profile from the resume.\n"
            f"{EXTRACTION_HONESTY_RULE}\n"
            "Extract total years of experience as a floating point number if explicitly stated or clearly calculable. "
            "If years of experience is not mentioned or ambiguous, return null."
        )
        truncated_text = resume_text[:MAX_RESUME_CHARS]
        user_prompt = f"Resume Content:\n{truncated_text}"

        return self._call_with_retries(CandidateProfile, system_prompt, user_prompt)

    def evaluate_candidate(
        self,
        jd_text: str,
        profile: CandidateProfile,
        resume_text: str,
    ) -> LLMReview:
        """Evaluate candidate fit against JD and produce qualitative review."""
        truncated_text = resume_text[:MAX_RESUME_CHARS]
        profile_json = profile.model_dump_json(indent=2)

        user_prompt = (
            f"Job Description:\n{jd_text}\n\n"
            f"Extracted Candidate Profile:\n{profile_json}\n\n"
            f"Candidate Resume Text (truncated if long):\n{truncated_text}\n\n"
            "Provide an objective, evidence-based review with matched/missing requirements, strengths, concerns, "
            "education match ('meets' | 'related' | 'not_met' | 'unknown'), and overall recommendation "
            "('strong_match' | 'potential_match' | 'weak_match')."
        )

        return self._call_with_retries(LLMReview, EVALUATION_SYSTEM_PROMPT, user_prompt)


class MockLLMClient:
    """Deterministic Mock LLM Client for offline testing and verification."""

    def __init__(self, *args, **kwargs):
        self.model = "mock-llm"

    def extract_jd(self, jd_text: str) -> JobRequirements:
        """Return deterministic JobRequirements based on keywords in JD text."""
        return JobRequirements(
            role_title="Machine Learning Engineer",
            required_skills=["Python", "PyTorch", "NLP", "Machine Learning", "Docker"],
            preferred_skills=["Kubernetes", "AWS", "MLflow"],
            mandatory_skills=["Python", "PyTorch", "NLP"],
            responsibilities=[
                "Build and deploy scalable machine learning models.",
                "Design and train NLP and transformer architectures.",
                "Collaborate with engineering teams to integrate models into production.",
            ],
            education_requirements=["Bachelor's or Master's in Computer Science or related field"],
            experience_requirements=["3+ years of professional experience in machine learning"],
            min_years_experience=3.0,
        )

    def extract_candidate(self, resume_text: str) -> CandidateProfile:
        """Return deterministic CandidateProfile extracted heuristically from text."""
        text_lower = resume_text.lower()
        skills = []
        for s in [
            "Python", "PyTorch", "NLP", "Machine Learning", "Docker", "Kubernetes",
            "AWS", "Scikit-Learn", "TensorFlow", "SQL", "CI/CD", "FastAPI",
            "Transformers", "Deep Learning", "MLOps", "MLflow"
        ]:
            if s.lower() in text_lower:
                skills.append(s)

        # Extract candidate name from first line or header
        lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
        candidate_name = "Candidate"
        for line in lines[:3]:
            cleaned_line = line.replace("## ", "").strip()
            if "fictional candidate" in cleaned_line.lower() or "resume" in cleaned_line.lower():
                continue
            if " - " in cleaned_line:
                candidate_name = cleaned_line.split(" - ")[0].strip()
                break
            elif "|" in cleaned_line:
                candidate_name = cleaned_line.split("|")[0].strip()
                break
            elif len(cleaned_line) < 40 and not cleaned_line.startswith("http"):
                candidate_name = cleaned_line
                break

        years = None
        if "6.0 years" in text_lower or "6 years" in text_lower:
            years = 6.0
        elif "5.5 years" in text_lower:
            years = 5.5
        elif "5.0 years" in text_lower or "5 years" in text_lower:
            years = 5.0
        elif "4.5 years" in text_lower:
            years = 4.5
        elif "4.0 years" in text_lower or "4 years" in text_lower:
            years = 4.0
        elif "3.5 years" in text_lower:
            years = 3.5
        elif "3.0 years" in text_lower or "3 years" in text_lower:
            years = 3.0
        elif "2.0 years" in text_lower or "2 years" in text_lower:
            years = 2.0
        elif "1.0 year" in text_lower or "1 year" in text_lower:
            years = 1.0
        elif "0.5 years" in text_lower or "6 months" in text_lower:
            years = 0.5

        # Extract education
        education = []
        for line in lines:
            if "education:" in line.lower() or "degree" in line.lower() or "ph.d." in line.lower() or "m.s." in line.lower() or "b.s." in line.lower() or "b.a." in line.lower():
                education.append(line.replace("Education:", "").strip())
        if not education:
            education = ["B.S. in Computer Science, State University"]

        return CandidateProfile(
            candidate_name=candidate_name,
            email=f"{candidate_name.lower().replace(' ', '.')}@example.com",
            phone="555-0199",
            education=education,
            skills=skills,
            experience=["Software / ML Engineer with industry experience"],
            years_of_experience=years,
            certifications=["AWS Certified Machine Learning Specialist"] if "aws" in text_lower else [],
            projects=["End-to-end NLP classifier deployment"],
        )

    def evaluate_candidate(
        self,
        jd_text: str,
        profile: CandidateProfile,
        resume_text: str,
    ) -> LLMReview:
        """Return deterministic LLMReview based on profile skill match and years."""
        matched = [s for s in profile.skills if s in ["Python", "PyTorch", "NLP", "Machine Learning", "Docker"]]
        missing = [s for s in ["Python", "PyTorch", "NLP", "Machine Learning", "Docker"] if s not in profile.skills]

        years = profile.years_of_experience or 0.0
        edu_text = " ".join(profile.education).lower()
        if any(deg in edu_text for deg in ["computer science", "artificial intelligence", "computer engineering", "ph.d.", "m.s."]):
            edu = "meets"
        elif any(deg in edu_text for deg in ["statistics", "economics", "software engineering", "mathematics"]):
            edu = "related"
        else:
            edu = "not_met"

        if len(matched) >= 4 and years >= 3.0 and edu in ["meets", "related"]:
            rec = "strong_match"
        elif len(matched) >= 2 or years >= 2.0:
            rec = "potential_match"
        else:
            rec = "weak_match"

        concerns = []
        if missing:
            concerns.append(f"Missing required skills: {', '.join(missing)}")
        if profile.years_of_experience is None:
            concerns.append("Experience duration unverified in resume")
        elif profile.years_of_experience < 3.0:
            concerns.append(f"Experience ({profile.years_of_experience} yrs) is below the 3.0 year requirement")
        if edu == "not_met":
            concerns.append("Education does not meet technical degree requirement")

        return LLMReview(
            strengths=[f"Strong background in {s}" for s in matched[:3]],
            matched_requirements=matched,
            missing_requirements=missing,
            relevant_experience=profile.experience,
            concerns=concerns,
            education_match=edu,
            recommendation=rec,
        )


def get_default_llm_client(force_mock: bool = False):
    """Factory helper to obtain the preferred configured LLM client."""
    if force_mock:
        return MockLLMClient()
    if GROQ_API_KEY:
        return GroqLLMClient()
    if OPENAI_API_KEY:
        return LLMClient()
    return MockLLMClient()
