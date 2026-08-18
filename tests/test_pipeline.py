"""Integration tests for the batch pipeline and error resilience."""

import json
from pathlib import Path
import pytest
from src.llm_client import MockLLMClient
from src.models import ResultsEnvelope
from src.pipeline import BatchPipeline

FIXTURES_DIR = Path("tests/fixtures")


class FastMockEmbeddingEngine:
    """Mock embedding engine returning fast fixed numpy vectors for tests."""

    def __init__(self, *args, **kwargs):
        self.model_name = "mock-embedding"

    def embed_document(self, text: str):
        import numpy as np
        # Return deterministic unit vector based on length
        vec = np.ones(384, dtype=np.float32)
        if "python" in text.lower():
            vec[0] = 5.0
        return vec / np.linalg.norm(vec)

    def compute_semantic_score(
        self,
        full_jd_embedding,
        targeted_jd_embedding,
        full_resume_text: str,
        targeted_resume_text: str,
    ) -> float:
        return 85.0


def test_pipeline_integration_with_fixtures(tmp_path):
    """Verify end-to-end execution on fixture resumes producing valid JSON and CSV."""
    # Prepare test input directory with valid sample files
    test_resumes_dir = tmp_path / "resumes"
    test_resumes_dir.mkdir()

    # Copy fixture files
    (test_resumes_dir / "sample.txt").write_text((FIXTURES_DIR / "sample.txt").read_text(encoding="utf-8"), encoding="utf-8")
    (test_resumes_dir / "sample.pdf").write_bytes((FIXTURES_DIR / "sample.pdf").read_bytes())
    (test_resumes_dir / "sample.docx").write_bytes((FIXTURES_DIR / "sample.docx").read_bytes())

    # Create dummy JD
    jd_file = tmp_path / "job_description.txt"
    jd_file.write_text(
        "Job Title: Machine Learning Engineer\nRequired Skills: Python, PyTorch\nExperience: 3 years",
        encoding="utf-8",
    )

    output_dir = tmp_path / "results"

    pipeline = BatchPipeline(
        llm_client=MockLLMClient(),
        embedding_engine=FastMockEmbeddingEngine(),
    )

    ranked, errors, json_path, csv_path = pipeline.run(
        jd_path=jd_file,
        resume_dir=test_resumes_dir,
        output_dir=output_dir,
    )

    assert len(ranked) == 3
    assert len(errors) == 0
    assert json_path.exists()
    assert csv_path.exists()

    # Validate JSON envelope schema
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    envelope = ResultsEnvelope.model_validate(data)
    assert envelope.job_title == "Machine Learning Engineer"
    assert envelope.counts.processed == 3
    assert envelope.counts.succeeded == 3
    assert envelope.counts.failed == 0
    assert len(envelope.results) == 3
    assert envelope.results[0].rank == 1


def test_pipeline_error_isolation(tmp_path):
    """Verify that a corrupted or empty file does not crash the run and is recorded in errors."""
    test_resumes_dir = tmp_path / "resumes"
    test_resumes_dir.mkdir()

    # 1 good file
    (test_resumes_dir / "good.txt").write_text("Jane Doe\nSkills: Python, PyTorch\nExperience: 3 years", encoding="utf-8")
    # 1 corrupt file
    (test_resumes_dir / "corrupted.pdf").write_bytes((FIXTURES_DIR / "corrupted.pdf").read_bytes())
    # 1 empty file
    (test_resumes_dir / "empty.txt").write_text("", encoding="utf-8")

    jd_file = tmp_path / "job_description.txt"
    jd_file.write_text("Job Title: ML Engineer\nRequired: Python", encoding="utf-8")
    output_dir = tmp_path / "results"

    pipeline = BatchPipeline(
        llm_client=MockLLMClient(),
        embedding_engine=FastMockEmbeddingEngine(),
    )

    ranked, errors, json_path, csv_path = pipeline.run(
        jd_path=jd_file,
        resume_dir=test_resumes_dir,
        output_dir=output_dir,
    )

    assert len(ranked) == 1
    assert len(errors) == 2
    assert ranked[0].source_file == "good.txt"

    error_files = [e.source_file for e in errors]
    assert "corrupted.pdf" in error_files
    assert "empty.txt" in error_files

    # Validate JSON reflects counts correctly
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    envelope = ResultsEnvelope.model_validate(data)
    assert envelope.counts.processed == 3
    assert envelope.counts.succeeded == 1
    assert envelope.counts.failed == 2
    assert len(envelope.errors) == 2
