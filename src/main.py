"""Command Line Interface (CLI) for Resume Screening AI Agent."""

import argparse
import logging
import sys
from pathlib import Path

from src.config import (
    DEFAULT_JD_PATH,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_RESUME_DIR,
    OPENAI_API_KEY,
)
from src.embeddings import EmbeddingEngine
from src.llm_client import LLMClient, MockLLMClient, get_default_llm_client
from src.pipeline import BatchPipeline


def setup_logging(verbose: bool = False) -> None:
    """Configure root logger format and level."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    # Silence noisy third-party loggers unless verbose
    if not verbose:
        for lib in ["sentence_transformers", "transformers", "urllib3", "httpx", "openai"]:
            logging.getLogger(lib).setLevel(logging.WARNING)


def progress_printer(index: int, total: int, filename: str, score: float | None, error: str | None) -> None:
    """Format and print real-time candidate processing status to stdout."""
    if error is not None:
        print(f"[{index}/{total}] {filename:<32} FAILED -- {error}")
    else:
        print(f"[{index}/{total}] {filename:<32} ok -- {score:.2f}")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Resume Screening AI Agent — deterministic scoring and ranking CLI",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--job-description",
        "-j",
        type=str,
        default=str(DEFAULT_JD_PATH),
        help="Path to the Job Description file (.txt, .pdf, .docx)",
    )
    parser.add_argument(
        "--resume-dir",
        "-r",
        type=str,
        default=str(DEFAULT_RESUME_DIR),
        help="Path to folder containing resumes (.pdf, .docx, .txt)",
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        type=str,
        default=str(DEFAULT_OUTPUT_DIR),
        help="Path to directory for results.json and results.csv",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable debug logging output",
    )
    parser.add_argument(
        "--mock-llm",
        action="store_true",
        help="Use offline MockLLMClient instead of OpenAI API",
    )
    return parser.parse_args()


def main() -> int:
    """Main CLI execution flow."""
    args = parse_args()
    setup_logging(verbose=args.verbose)

    jd_path = Path(args.job_description)
    resume_dir = Path(args.resume_dir)
    output_dir = Path(args.output_dir)

    if not jd_path.exists():
        print(f"Error: Job description file not found at: {jd_path}", file=sys.stderr)
        return 1

    if not resume_dir.exists():
        print(f"Error: Resume directory not found at: {resume_dir}", file=sys.stderr)
        return 1

    # Select LLM Client
    if args.mock_llm:
        print("[Mode: Offline Mock LLM]")
        llm_client = MockLLMClient()
    else:
        llm_client = get_default_llm_client()
        client_type = type(llm_client).__name__
        model_name = getattr(llm_client, "model", "default")
        print(f"[LLM Provider: {client_type} | Model: {model_name}]")

    embedding_engine = EmbeddingEngine()
    pipeline = BatchPipeline(llm_client=llm_client, embedding_engine=embedding_engine)

    # Initial Header
    print("Resume Screening Agent")
    print("======================")

    # Load JD role title first for display
    try:
        jd_req, _ = pipeline.jd_processor.process(jd_path)
        print(f"Job: {jd_req.role_title}")
    except Exception as e:
        print(f"Error parsing job description: {e}", file=sys.stderr)
        return 1

    supported_exts = {".pdf", ".docx", ".txt"}
    resumes_count = len([f for f in resume_dir.iterdir() if f.is_file() and f.suffix.lower() in supported_exts])
    print(f"Resumes found: {resumes_count}\n")

    if resumes_count == 0:
        print("No valid resumes (.pdf, .docx, .txt) found in directory.")
        return 1

    # Run pipeline
    ranked_results, errors, json_path, csv_path = pipeline.run(
        jd_path=jd_path,
        resume_dir=resume_dir,
        output_dir=output_dir,
        progress_callback=progress_printer,
    )

    print(f"\nRanking complete -- {len(ranked_results)} succeeded, {len(errors)} failed")
    for r in ranked_results:
        print(f" {r.rank:>2}. {r.candidate_name:<20} {r.final_score:>6.2f}   {r.recommendation}")

    print(f"\nResults written: {json_path.as_posix()}, {csv_path.as_posix()}")

    # Return 0 if at least one candidate was ranked, non-zero otherwise
    return 0 if len(ranked_results) > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
