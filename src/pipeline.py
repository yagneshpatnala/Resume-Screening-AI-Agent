"""Batch pipeline orchestration with isolated error handling and result generation."""

import json
import logging
from pathlib import Path
from typing import Callable, List, Optional, Tuple
import pandas as pd

from src.config import (
    DEFAULT_JD_PATH,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_RESUME_DIR,
    EMBEDDING_MODEL_NAME,
    OPENAI_MODEL,
    WEIGHTS_DICT,
)
from src.embeddings import EmbeddingEngine
from src.jd_processor import JDProcessor
from src.llm_client import LLMClient
from src.models import (
    CandidateResult,
    ErrorStage,
    ProcessingError,
    ResultsEnvelope,
    RunConfigMetadata,
    RunCounts,
)
from src.parsers import extract_text
from src.ranker import rank_candidates
from src.scorer import score_candidate

logger = logging.getLogger(__name__)


class BatchPipeline:
    """End-to-end resume screening batch pipeline."""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        embedding_engine: Optional[EmbeddingEngine] = None,
    ):
        self.llm_client = llm_client or LLMClient()
        self.embedding_engine = embedding_engine or EmbeddingEngine()
        self.jd_processor = JDProcessor(self.llm_client)

    def run(
        self,
        jd_path: Path | str = DEFAULT_JD_PATH,
        resume_dir: Path | str = DEFAULT_RESUME_DIR,
        output_dir: Path | str = DEFAULT_OUTPUT_DIR,
        progress_callback: Optional[Callable[[int, int, str, Optional[float], Optional[str]], None]] = None,
    ) -> Tuple[List[CandidateResult], List[ProcessingError], Path, Path]:
        """Execute the screening pipeline over all resumes in resume_dir.

        Args:
            jd_path: Path to the Job Description file.
            resume_dir: Directory containing resume files.
            output_dir: Directory where results.json and results.csv will be saved.
            progress_callback: Optional callback(index, total, filename, score_or_none, error_or_none).

        Returns:
            Tuple of (ranked_results, errors, json_path, csv_path).
        """
        jd_path = Path(jd_path)
        resume_dir = Path(resume_dir)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        logger.info("Starting Batch Pipeline with JD: %s and Resumes: %s", jd_path, resume_dir)

        # 1. Process JD
        jd_requirements, jd_text = self.jd_processor.process(jd_path)

        # 2. Compute JD Embeddings (Full & Targeted)
        targeted_jd_text = "\n".join(
            jd_requirements.required_skills + jd_requirements.responsibilities
        )
        full_jd_emb = self.embedding_engine.embed_document(jd_text)
        targeted_jd_emb = self.embedding_engine.embed_document(targeted_jd_text)

        # 3. Discover resume files
        supported_extensions = {".pdf", ".docx", ".txt"}
        resume_files = sorted(
            [f for f in resume_dir.iterdir() if f.is_file() and f.suffix.lower() in supported_extensions],
            key=lambda p: p.name.lower(),
        )

        total_files = len(resume_files)
        logger.info("Found %d candidate resume(s) in %s", total_files, resume_dir)

        succeeded_results: List[CandidateResult] = []
        errors: List[ProcessingError] = []

        # 4. Process each resume with isolated error boundaries
        for idx, file_path in enumerate(resume_files, start=1):
            stage: ErrorStage = "parse"
            try:
                # Stage 1: Parse & Clean
                stage = "parse"
                resume_text = extract_text(file_path)

                # Stage 2: Extract Profile
                stage = "extract_profile"
                profile = self.llm_client.extract_candidate(resume_text)

                # Stage 3: Semantic Embeddings
                stage = "scoring"
                targeted_resume_text = "\n".join(
                    profile.skills + profile.experience + profile.projects
                )
                semantic_score = self.embedding_engine.compute_semantic_score(
                    full_jd_embedding=full_jd_emb,
                    targeted_jd_embedding=targeted_jd_emb,
                    full_resume_text=resume_text,
                    targeted_resume_text=targeted_resume_text,
                )

                # Stage 4: LLM Review
                stage = "llm_review"
                review = self.llm_client.evaluate_candidate(
                    jd_text=jd_text,
                    profile=profile,
                    resume_text=resume_text,
                )

                # Stage 5: Deterministic Scoring
                stage = "scoring"
                result = score_candidate(
                    source_file=file_path.name,
                    jd=jd_requirements,
                    profile=profile,
                    review=review,
                    semantic_score=semantic_score,
                )

                succeeded_results.append(result)
                logger.info("[%d/%d] %s OK — Score: %.2f", idx, total_files, file_path.name, result.final_score)

                if progress_callback:
                    progress_callback(idx, total_files, file_path.name, result.final_score, None)

            except Exception as e:
                err_msg = str(e)
                logger.error("[%d/%d] %s FAILED in stage '%s': %s", idx, total_files, file_path.name, stage, err_msg)
                proc_error = ProcessingError(
                    source_file=file_path.name,
                    stage=stage,
                    error=err_msg,
                )
                errors.append(proc_error)

                if progress_callback:
                    progress_callback(idx, total_files, file_path.name, None, f"{stage}: {err_msg}")

        # 5. Deterministic Ranking
        ranked_results = rank_candidates(succeeded_results)

        # 6. Save outputs
        json_path = output_dir / "results.json"
        csv_path = output_dir / "results.csv"
        excel_path = output_dir / "results.xlsx"

        self._save_json(
            job_title=jd_requirements.role_title,
            ranked_results=ranked_results,
            errors=errors,
            total_processed=total_files,
            json_path=json_path,
        )

        self._save_csv(
            ranked_results=ranked_results,
            csv_path=csv_path,
        )

        self._save_excel(
            ranked_results=ranked_results,
            excel_path=excel_path,
        )

        logger.info(
            "Batch execution complete: %d processed, %d succeeded, %d failed",
            total_files,
            len(ranked_results),
            len(errors),
        )

        return ranked_results, errors, json_path, csv_path

    def _save_json(
        self,
        job_title: str,
        ranked_results: List[CandidateResult],
        errors: List[ProcessingError],
        total_processed: int,
        json_path: Path,
    ) -> None:
        """Write structured results envelope to JSON file."""
        model_name = getattr(self.llm_client, "model", OPENAI_MODEL)
        emb_name = getattr(self.embedding_engine, "model_name", EMBEDDING_MODEL_NAME)

        envelope = ResultsEnvelope(
            job_title=job_title,
            config=RunConfigMetadata(
                llm_model=model_name,
                embedding_model=emb_name,
                weights=WEIGHTS_DICT,
            ),
            counts=RunCounts(
                processed=total_processed,
                succeeded=len(ranked_results),
                failed=len(errors),
            ),
            results=ranked_results,
            errors=errors,
        )

        with open(json_path, "w", encoding="utf-8") as f:
            f.write(envelope.model_dump_json(indent=2))

    def _save_csv(
        self,
        ranked_results: List[CandidateResult],
        csv_path: Path,
    ) -> None:
        """Write tabular results to CSV file with '; '-joined lists."""
        rows = self._build_tabular_rows(ranked_results)
        df = pd.DataFrame(rows)
        df.to_csv(csv_path, index=False, encoding="utf-8")

    def _save_excel(
        self,
        ranked_results: List[CandidateResult],
        excel_path: Path,
    ) -> None:
        """Write formatted tabular results to Excel (.xlsx) file."""
        rows = self._build_tabular_rows(ranked_results)
        df = pd.DataFrame(rows)
        try:
            df.to_excel(excel_path, index=False, engine="openpyxl")
        except Exception:
            try:
                df.to_excel(excel_path, index=False)
            except Exception as e:
                logger.warning("Failed to save Excel output: %s", e)

    def _build_tabular_rows(self, ranked_results: List[CandidateResult]) -> List[dict]:
        """Convert CandidateResult objects into flat dictionary rows."""
        rows = []
        for r in ranked_results:
            rows.append({
                "rank": r.rank,
                "candidate_name": r.candidate_name,
                "source_file": r.source_file,
                "semantic_score": r.semantic_score,
                "skill_score": r.skill_score,
                "experience_score": r.experience_score,
                "education_score": r.education_score,
                "llm_score": r.llm_score,
                "mandatory_penalty": r.mandatory_penalty,
                "final_score": r.final_score,
                "recommendation": r.recommendation,
                "matched_skills": "; ".join(r.matched_skills),
                "missing_skills": "; ".join(r.missing_skills),
                "strengths": "; ".join(r.strengths),
                "concerns": "; ".join(r.concerns),
            })
        return rows
