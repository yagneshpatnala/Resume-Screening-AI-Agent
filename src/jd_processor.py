"""Job Description processor for extracting and caching structured JobRequirements."""

import logging
from pathlib import Path
from typing import Optional

from src.models import JobRequirements
from src.parsers import extract_text

logger = logging.getLogger(__name__)


class JDProcessor:
    """Processes a Job Description document, extracting and caching structured requirements."""

    def __init__(self, llm_client):
        self.llm_client = llm_client
        self._cached_requirements: Optional[JobRequirements] = None
        self._cached_raw_text: Optional[str] = None

    def process(self, jd_path: Path | str, force_reload: bool = False) -> tuple[JobRequirements, str]:
        """Load, parse, and extract structured JobRequirements from the given file.

        Results are cached in memory for subsequent calls.

        Args:
            jd_path: Path to the Job Description file (.txt, .pdf, or .docx).
            force_reload: If True, bypasses the in-memory cache.

        Returns:
            Tuple of (JobRequirements, cleaned_jd_text).
        """
        if not force_reload and self._cached_requirements is not None and self._cached_raw_text is not None:
            logger.info("Using cached JobRequirements for role: %s", self._cached_requirements.role_title)
            return self._cached_requirements, self._cached_raw_text

        path = Path(jd_path)
        logger.info("Reading and parsing Job Description from: %s", path)
        jd_text = extract_text(path)

        logger.info("Extracting structured JobRequirements via LLM...")
        requirements = self.llm_client.extract_jd(jd_text)

        self._cached_requirements = requirements
        self._cached_raw_text = jd_text

        logger.info(
            "Extracted JD Requirements successfully: Role='%s', Required Skills=%d, Mandatory Skills=%d, Min Years=%s",
            requirements.role_title,
            len(requirements.required_skills),
            len(requirements.mandatory_skills),
            requirements.min_years_experience,
        )

        return requirements, jd_text
