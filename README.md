# Resume Screening AI Agent (v2 · Optimized)

A deterministic, production-grade CLI tool that evaluates and ranks batches of candidate resumes against a Job Description (JD) using structured LLM reasoning, local sentence-transformer embeddings, and transparent, evidence-based scoring.

---

## 1. Project Overview

The **Resume Screening AI Agent** takes a single Job Description and a folder of resumes (PDF, DOCX, or TXT format) and produces a transparently scored, ranked shortlist accompanied by evidence-based explanations of candidate strengths, skill gaps, and concerns.

### Product Statement
> *"The agent takes a job description and a collection of resumes and produces a scored, ranked shortlist with evidence-based explanations."*

### Design Priorities
```
Simple → Correct → Tested → Reproducible → Explainable → (only then) Sophisticated
```

---

## 2. Features

* **Multi-Format Ingestion**: Parses `.pdf` (pypdf), `.docx` (python-docx), and `.txt` (UTF-8) files, normalizing whitespace and structure while keeping raw text available for audit.
* **Structured Extraction**: Extracts validated schemas via Groq LLaMA-3.3-70B / OpenAI Structured Outputs (`JobRequirements` and `CandidateProfile`) with strict anti-hallucination guarantees.
* **Hybrid Semantic & Skill Matching**: Combines local `all-MiniLM-L6-v2` dense vector similarity (chunk-mean 200-word windows) with multi-token keyword, alias dictionary, and delimiter-aware skill matching.
* **Deterministic Core Scoring**: 100% pure Python scoring engine (`scorer.py` and `ranker.py`) with zero external API dependencies in the math pipeline.
* **Transparent Penalties & Neutral Defaults**: Missing mandatory skills apply explicit penalties (capped at 15 points); missing JD or candidate data follows predictable neutral policies.
* **Batch Isolation & Reliability**: Failures on corrupt or unextractable resumes are logged as `ProcessingError` objects without interrupting the remaining batch.
* **Triple Export**: Outputs full ranked evaluations with sub-scores, strengths, and concerns to `results/results.json`, `results/results.csv`, and formatted Excel `results/results.xlsx`.
* **Interactive Web UI**: Modern glassmorphic web dashboard (`http://127.0.0.1:8080`) with real-time KPI metrics, search, filtering, and candidate audit modals.
* **Offline Mock Mode**: Built-in `--mock-llm` flag allows full end-to-end execution and testing without network access or external API keys.

---

## 3. Architecture

```
   job_description.txt                       data/resumes/
          │                                       │
   jd_processor (LLM, 1 call,              parsers (pypdf / python-docx
          │ cached)                          / utf-8) → clean_text
   JobRequirements                                  │
          │                          llm_client.extract_profile (1 call/resume)
          │                                       │
          │                          CandidateProfile + raw text
          │                                       │
          ├──────────►  embeddings  ◄─────────────┤
          │    (MiniLM, loaded once,              │
          │     chunk-mean, cosine)               │
          │              │                        │
          └──────► llm_client.evaluate ◄──────────┘
                     (1 call/resume)
                          │
                   scorer.py — all sub-scores,
                   weights, penalties (pure Python)
                          │
                   ranker.py — sort, ties, ranks
                          │
            ┌─────────────┼──────────────┐
      results.json   results.csv   terminal summary
```

### Module Responsibilities (Single Responsibility Principle)

| Module | Sole Responsibility |
|---|---|
| [`src/main.py`](file:///d:/Projects/temp/src/main.py) | CLI parsing (`argparse`), console output formatting, exit codes. |
| [`src/config.py`](file:///d:/Projects/temp/src/config.py) | Centralized constants, weights, score mappings, prompts, env loading. |
| [`src/models.py`](file:///d:/Projects/temp/src/models.py) | Pydantic v2 schemas and enums (`JobRequirements`, `CandidateProfile`, `LLMReview`, `CandidateResult`, `ProcessingError`). |
| [`src/parsers.py`](file:///d:/Projects/temp/src/parsers.py) | Multi-format file extraction (PDF, DOCX, TXT) and text cleaning. |
| [`src/embeddings.py`](file:///d:/Projects/temp/src/embeddings.py) | SentenceTransformers wrapper, 200-word chunk-mean pooling, cosine similarity. |
| [`src/llm_client.py`](file:///d:/Projects/temp/src/llm_client.py) | OpenAI structured API client with exponential backoff and offline `MockLLMClient`. **The only file importing `openai`**. |
| [`src/jd_processor.py`](file:///d:/Projects/temp/src/jd_processor.py) | Job Description extraction and in-memory caching. |
| [`src/scorer.py`](file:///d:/Projects/temp/src/scorer.py) | Pure deterministic sub-score calculations, weights, and penalties. **No OpenAI / I/O imports**. |
| [`src/ranker.py`](file:///d:/Projects/temp/src/ranker.py) | Multi-tier deterministic tie-breaking and rank assignment. **No OpenAI imports**. |
| [`src/pipeline.py`](file:///d:/Projects/temp/src/pipeline.py) | Batch orchestration, isolated error handling, JSON/CSV exports. |

---

## 4. Tech Stack

* **Language**: Python 3.11+ (Tested on Python 3.13)
* **LLM Client**: `openai` (Structured Outputs with Pydantic)
* **Local Embeddings**: `sentence-transformers` (`all-MiniLM-L6-v2`) & `torch`
* **Document Parsing**: `pypdf` (PDF), `python-docx` (DOCX), standard library UTF-8 (TXT)
* **Data & Math**: `numpy` (vector dot product and cosine norms), `pandas` (CSV serialization)
* **Validation**: `pydantic` v2 (Schema validation and JSON serialization)
* **Environment**: `python-dotenv`
* **Testing**: `pytest`

---

## 5. Project Structure

```
resume-screening-agent/
├── README.md                           # Comprehensive documentation
├── requirements.txt                    # Exact dependencies
├── pytest.ini                          # Test runner configuration
├── .env.example                        # Example environment configuration
├── .gitignore                          # Standard git ignore rules
├── generate_dataset.py                 # Synthetic dataset generator
├── data/
│   ├── job_description.txt             # Senior Machine Learning Engineer JD
│   └── resumes/                        # 10 synthetic candidate resumes (.pdf, .docx, .txt)
├── results/
│   ├── sample_results.json             # Committed real execution output
│   └── sample_results.csv              # Committed real execution tabular output
├── src/
│   ├── __init__.py
│   ├── main.py                         # CLI entry point
│   ├── config.py                       # Configuration, constants, prompts
│   ├── models.py                       # Pydantic schemas
│   ├── parsers.py                      # Multi-format document parser & cleaner
│   ├── embeddings.py                   # Chunk-mean sentence embeddings & cosine
│   ├── llm_client.py                   # OpenAI structured client & MockLLMClient
│   ├── jd_processor.py                 # JD extraction & caching
│   ├── scorer.py                       # Pure deterministic scoring math
│   ├── ranker.py                       # Deterministic tie-breaking ranker
│   └── pipeline.py                     # Batch pipeline orchestrator
└── tests/
    ├── __init__.py
    ├── fixtures/                       # Real test files (.pdf, .docx, .txt, corrupt, empty)
    ├── test_parsers.py                 # Parser and text cleaner tests
    ├── test_scorer.py                  # Sub-scores, penalties, tie-breaking tests
    └── test_pipeline.py                # Batch pipeline & error isolation tests
```

---

## 6. Installation

### 1. Clone Repository & Setup Virtual Environment

**Windows PowerShell:**
```powershell
git clone https://github.com/yourusername/resume-screening-agent.git
cd resume-screening-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
git clone https://github.com/yourusername/resume-screening-agent.git
cd resume-screening-agent
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Setup Environment Variables
**Windows PowerShell:**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Edit `.env` and add your OpenAI API key:
```ini
OPENAI_API_KEY=sk-proj-your-actual-key-here
OPENAI_MODEL=gpt-4o-mini
```

---

## 7. Environment Variables

| Variable | Description | Default | Required |
|---|---|---|---|
| `OPENAI_API_KEY` | OpenAI API key for structured extraction and review | `""` | Optional (falls back to `--mock-llm` if empty) |
| `OPENAI_MODEL` | Target OpenAI model name | `gpt-4o-mini` | Optional |

---

## 8. Running the Agent

### Basic Execution (Default Paths)
```bash
python -m src.main
```

### Custom Input and Output Paths
```bash
python -m src.main \
    --job-description data/job_description.txt \
    --resume-dir data/resumes \
    --output-dir results
```

### Offline / Mock Mode (No OpenAI Key Required)
```bash
python -m src.main --mock-llm
```

### Verbose Debug Logging
```bash
python -m src.main --verbose
```

### CLI Help
```bash
python -m src.main --help
```

---

## 9. Input Format

### Job Description (`data/job_description.txt`)
Plain text, PDF, or DOCX document containing:
* Role Title
* Mandatory / Must-Have Skills
* Required Skills & Preferred Skills
* Core Responsibilities
* Minimum Experience (e.g., `"3+ years"`) and Degree requirements

### Resumes (`data/resumes/`)
Supported file types:
* **PDF (`.pdf`)**: Text-extractable PDFs (processed via `pypdf`).
* **Word (`.docx`)**: Microsoft Word documents including body paragraphs and tables (processed via `python-docx`).
* **Plain Text (`.txt`)**: UTF-8 plain text files.

---

## 10. Output Format

### `results/results.json` Envelope Schema
```json
{
  "job_title": "Machine Learning Engineer",
  "generated_at": "2026-08-17T04:17:11.752943+00:00",
  "config": {
    "llm_model": "gpt-4o-mini",
    "embedding_model": "all-MiniLM-L6-v2",
    "weights": {
      "semantic": 0.40,
      "skill": 0.25,
      "experience": 0.15,
      "education": 0.10,
      "llm": 0.10
    }
  },
  "counts": {
    "processed": 10,
    "succeeded": 10,
    "failed": 0
  },
  "results": [
    {
      "rank": 1,
      "candidate_name": "Alice Chen",
      "source_file": "candidate_01_alice_chen.pdf",
      "semantic_score": 83.94,
      "skill_score": 100.0,
      "experience_score": 100.0,
      "education_score": 100.0,
      "llm_score": 100.0,
      "mandatory_penalty": 0.0,
      "final_score": 93.58,
      "matched_skills": ["Python", "PyTorch", "NLP", "Machine Learning", "Docker"],
      "missing_skills": [],
      "strengths": ["Strong background in Python", "Strong background in PyTorch", "Strong background in NLP"],
      "concerns": [],
      "recommendation": "strong_match"
    }
  ],
  "errors": []
}
```

### `results/results.csv` Columns
`rank`, `candidate_name`, `source_file`, `semantic_score`, `skill_score`, `experience_score`, `education_score`, `llm_score`, `mandatory_penalty`, `final_score`, `recommendation`, `matched_skills`, `missing_skills`, `strengths`, `concerns` — lists are serialized with `"; "` delimiters.

---

## 11. Scoring Method

### Sub-Score Formulas

| Sub-score | Weight | Formula & Mapping | Edge Cases |
|---|---|---|---|
| **Semantic** | `40%` | `0.70 · targeted_sim + 0.30 · full_sim`, each = `clamp(cosine, 0, 1) · 100` | If candidate targeted text is empty, falls back to full-text similarity. |
| **Skill** | `25%` | `100 · (matched_skills ÷ required_skills)` (after alias normalization) | If JD lists no required skills → **70.0** |
| **Experience** | `15%` | `100 · min(1.0, candidate_years ÷ min_years_required)` | If JD lists no experience requirement → **70.0**; If candidate years unverified (`null`) → **50.0** and flags concern. |
| **Education** | `10%` | `meets` → **100.0**, `related` → **70.0**, `not_met` → **30.0**, `unknown` → **50.0** | If JD lists no education requirement → **70.0** (bypasses evaluation). |
| **LLM Review** | `10%` | `strong_match` → **100.0**, `potential_match` → **70.0**, `weak_match` → **40.0** | Capped at 10% total influence. |

### Final Score & Penalty Calculation
```python
base_score  = (0.40 * semantic_score) + (0.25 * skill_score) + (0.15 * experience_score) + (0.10 * education_score) + (0.10 * llm_score)
penalty     = min(15.0, 5.0 * missing_mandatory_skills_count)
final_score = round(max(0.0, base_score - penalty), 2)
```

### Neutral Default Policy
* **JD-Side Silence**: When the JD specifies no requirement (e.g. no min years or no degrees), the score defaults to **70.0** (neutral-positive).
* **Candidate Missing Evidence**: When candidate credentials cannot be verified, the score defaults to **50.0** (neutral-unknown) and is explicitly recorded in `concerns`.

### Deterministic Tie-Breaking
Candidates are sorted in strictly deterministic order:
1. `final_score` descending
2. `skill_score` descending
3. `semantic_score` descending
4. `candidate_name` ascending (alphabetical)

Sequential 1-based ranks are assigned **only after** sorting.

---

## 12. Example Run

```
Resume Screening Agent
======================
Job: Machine Learning Engineer
Resumes found: 10

[1/10] candidate_01_alice_chen.pdf      ok -- 93.58
[2/10] candidate_02_bob_smith.docx      ok -- 55.93
[3/10] candidate_03_carol_danvers.pdf   ok -- 91.06
[4/10] candidate_04_david_miller.txt    ok -- 45.18
[5/10] candidate_05_eva_martinez.pdf    ok -- 52.65
[6/10] candidate_06_frank_wright.docx   ok -- 31.34
[7/10] candidate_07_grace_hopper.pdf    ok -- 93.50
[8/10] candidate_08_harry_potter.txt    ok -- 90.91
[9/10] candidate_09_isabel_torres.pdf   ok -- 58.70
[10/10] candidate_10_james_wilson.pdf    ok -- 92.16

Ranking complete -- 10 succeeded, 0 failed
  1. Alice Chen            93.58   strong_match
  2. Grace Hopper          93.50   strong_match
  3. Dr. James Wilson      92.16   strong_match
  4. Carol Danvers         91.06   strong_match
  5. Harry Potter          90.91   strong_match
  6. Isabel Torres         58.70   potential_match
  7. Bob Smith             55.93   potential_match
  8. Eva Martinez          52.65   potential_match
  9. David Miller          45.18   potential_match
 10. Frank Wright          31.34   potential_match

Results written: D:/Projects/temp/results/results.json, D:/Projects/temp/results/results.csv
```

---

## 13. Testing

The test suite contains 24 automated unit and integration tests covering parser edge cases, numeric scoring math, tie-breaking, and pipeline error isolation without requiring external API keys.

### Run All Tests
```bash
pytest -v
```

### Test Coverage Highlights
* **Parsers (`tests/test_parsers.py`)**: Validates text extraction across PDF, DOCX, and TXT, empty files, whitespace-only files, corrupted PDFs, and newline/whitespace cleaners.
* **Scoring Core (`tests/test_scorer.py`)**: Tests skill overlap, alias dictionary mappings, experience clamping, neutral defaults, mandatory penalty caps, zero floors, and deterministic multi-key tie breaking.
* **Pipeline Integration (`tests/test_pipeline.py`)**: Validates full batch execution, JSON schema compliance, and verifies that corrupted files are isolated to `ProcessingError` without crashing the batch.

---

## 14. Design Choices

1. **Structured Outputs over Free-Form Text**: Uses OpenAI JSON schema validation with Pydantic v2 to eliminate JSON parsing errors.
2. **Chunk-Mean Embedding Windows**: MiniLM truncates at 256 tokens; by splitting documents into 200-word chunks (50-word overlap) and mean-pooling, long resumes are fully encoded.
3. **Decoupled Scoring Engine**: `scorer.py` and `ranker.py` contain zero LLM imports. All math is deterministic and verifiable in pure Python.
4. **Transparent Mandatory Penalties**: Missing mandatory skills deduct 5 points (capped at 15) without hard-eliminating candidates, preserving comprehensive audit trails.

---

## 15. Tradeoffs (Excluded Components)

* **No Web UI**: Kept strictly as a high-performance CLI to ensure zero frontend maintenance overhead, fast CI/CD execution, and scriptability.
* **No OCR / Scanned PDFs**: Optical Character Recognition for scanned images adds heavy external binary dependencies (`tesseract`). Excluded from MVP in favor of text-based document parsing.
* **No Vector Databases**: With batches of 10–500 resumes, in-memory NumPy cosine similarity executes in milliseconds without the complexity or operational cost of Milvus, Pinecone, or Chroma.
* **No Agent Frameworks (LangChain / CrewAI / AutoGen)**: Custom single-purpose functions provide complete transparency, direct error control, zero framework bloat, and instant debugging.
* **No Fine-Tuning**: Pre-trained Sentence Transformers + prompt-engineered LLM structured extraction provide superior zero-shot adaptability across diverse job descriptions.
* **No `scikit-learn`**: Cosine similarity is computed in 3 lines of vectorized NumPy math, avoiding a 50MB dependency for a single function.

---

## 16. Limitations

* **Image-Only Scans**: Scanned PDF resumes without text layers will raise a `No extractable text found` error.
* **Non-Standard Column Layouts**: Multi-column PDF templates may occasionally experience interleaved text streams during extraction.
* **Qualitative LLM Variability**: LLM qualitative commentary and recommendation enums may vary slightly across runs; however, final scores remain ≥90% deterministic due to fixed formulas and weights.
* **Decision Support Only**: This tool is an assistive screening aid and is **not** an autonomous hiring decision maker.

---

## 17. Privacy and Fairness Considerations

* **Anti-Bias Prompt Enforcement**: The system prompt explicitly forbids extracting or considering protected characteristics, including age, gender, race, religion, nationality, address, photographs, or marital status.
* **Objective Qualification Focus**: Scoring is bounded by explicit skill presence, verified experience duration, and educational degree relevance.
* **No Data Persistence / Telemetry**: Resume contents and API responses are never stored in external databases or logged to telemetry servers.
* **Synthetic Dataset**: All included sample resumes are strictly fictional for demonstration purposes.

---

## 18. Future Improvements

* **OCR Fallback**: Integrate lightweight Tesseract / pdf2image fallback for scanned document support.
* **BM25 + Dense Hybrid Search**: Combine BM25 keyword frequency with dense vector embeddings for enhanced lexical retrieval.
* **Cross-Encoder Reranking**: Add a secondary cross-encoder step for top-k candidates to refine subtle semantic nuances.
* **Recruiter Review Dashboard**: Optional lightweight web dashboard for interactive recruiter feedback and candidate notes.
* **Custom Skill Taxonomy**: Configurable industry-specific skill taxonomy graphs.
