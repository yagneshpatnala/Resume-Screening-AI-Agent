"""FastAPI server and API routes for the interactive Resume Screening AI Agent."""

import json
import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from src.config import (
    DEFAULT_JD_PATH,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_RESUME_DIR,
    GROQ_API_KEY,
    GROQ_MODEL,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)
from src.embeddings import EmbeddingEngine
from src.llm_client import GroqLLMClient, LLMClient, MockLLMClient
from src.pipeline import BatchPipeline

logger = logging.getLogger("screening_server")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Resume Screening AI Agent API")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
STATIC_DIR = WEB_DIR

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Shared embedding engine instance (instantiated once)
embedding_engine_instance: Optional[EmbeddingEngine] = None


def get_embedding_engine() -> EmbeddingEngine:
    """Lazy singleton getter for SentenceTransformer embedding engine."""
    global embedding_engine_instance
    if embedding_engine_instance is None:
        logger.info("Initializing EmbeddingEngine for web server...")
        embedding_engine_instance = EmbeddingEngine()
    return embedding_engine_instance


@app.get("/", response_class=HTMLResponse)
async def serve_index():
    """Serve single-page frontend application."""
    index_path = WEB_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found")
    return index_path.read_text(encoding="utf-8")


@app.get("/api/health")
async def health_check():
    """Check API and LLM provider status."""
    return {
        "status": "healthy",
        "provider": "Groq" if GROQ_API_KEY else "OpenAI" if OPENAI_API_KEY else "Mock",
        "model": GROQ_MODEL if GROQ_API_KEY else OPENAI_MODEL,
    }


@app.get("/api/sample-data")
async def get_sample_data():
    """Return default Job Description text and list of sample resumes."""
    jd_text = ""
    if DEFAULT_JD_PATH.exists():
        jd_text = DEFAULT_JD_PATH.read_text(encoding="utf-8")

    sample_resumes = []
    if DEFAULT_RESUME_DIR.exists():
        supported = {".pdf", ".docx", ".txt"}
        sample_resumes = sorted(
            [f.name for f in DEFAULT_RESUME_DIR.iterdir() if f.is_file() and f.suffix.lower() in supported]
        )

    return {
        "job_description": jd_text,
        "resumes": sample_resumes,
    }


@app.post("/api/screen")
async def run_screening_endpoint(
    jd_text: str = Form(...),
    use_sample_resumes: bool = Form(True),
    llm_mode: str = Form("groq"),
    files: Optional[List[UploadFile]] = File(None),
):
    """Execute resume screening pipeline on sample dataset or uploaded files."""
    if not jd_text.strip():
        raise HTTPException(status_code=400, detail="Job Description cannot be empty.")

    # Select LLM Client
    if llm_mode == "mock":
        llm_client = MockLLMClient()
    elif llm_mode == "groq" and GROQ_API_KEY:
        llm_client = GroqLLMClient(api_key=GROQ_API_KEY, model=GROQ_MODEL)
    elif OPENAI_API_KEY:
        llm_client = LLMClient()
    else:
        llm_client = MockLLMClient()

    engine = get_embedding_engine()
    pipeline = BatchPipeline(llm_client=llm_client, embedding_engine=engine)

    temp_dir = None
    try:
        if use_sample_resumes:
            target_resumes_dir = DEFAULT_RESUME_DIR
            target_jd_path = DEFAULT_JD_PATH
            # If user modified the sample JD in textarea, write to a temp file
            if DEFAULT_JD_PATH.exists() and jd_text.strip() != DEFAULT_JD_PATH.read_text(encoding="utf-8").strip():
                temp_dir = tempfile.mkdtemp(prefix="resume_screening_")
                target_jd_path = Path(temp_dir) / "job_description.txt"
                target_jd_path.write_text(jd_text, encoding="utf-8")
        else:
            if not files or len(files) == 0:
                raise HTTPException(status_code=400, detail="No resume files uploaded.")

            temp_dir = tempfile.mkdtemp(prefix="resume_screening_")
            target_resumes_dir = Path(temp_dir) / "resumes"
            target_resumes_dir.mkdir()

            target_jd_path = Path(temp_dir) / "job_description.txt"
            target_jd_path.write_text(jd_text, encoding="utf-8")

            # Save uploaded files
            for upload in files:
                file_dest = target_resumes_dir / upload.filename
                with open(file_dest, "wb") as f:
                    shutil.copyfileobj(upload.file, f)

        # Run pipeline
        output_dir = DEFAULT_OUTPUT_DIR
        ranked_results, errors, json_path, csv_path = pipeline.run(
            jd_path=target_jd_path,
            resume_dir=target_resumes_dir,
            output_dir=output_dir,
        )

        if not json_path.exists():
            raise HTTPException(status_code=500, detail="Results JSON was not generated.")

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        return data

    except Exception as e:
        logger.error("Error executing screening pipeline: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


@app.get("/api/results/csv")
async def download_csv_endpoint():
    """Download the latest generated results.csv."""
    csv_path = DEFAULT_OUTPUT_DIR / "results.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="No results.csv found. Run screening first.")
    return FileResponse(
        path=str(csv_path),
        filename="screening_results.csv",
        media_type="text/csv",
    )


@app.get("/api/results/excel")
async def download_excel_endpoint():
    """Download the latest generated results.xlsx."""
    excel_path = DEFAULT_OUTPUT_DIR / "results.xlsx"
    if not excel_path.exists():
        raise HTTPException(status_code=404, detail="No results.xlsx found. Run screening first.")
    return FileResponse(
        path=str(excel_path),
        filename="screening_results.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
