# PRD — Resume Screening AI Agent (v2 · Optimized)

# Product Requirements Document — Resume Screening AI Agent

**Version:** 2.0 (optimized) · **Level:** Intermediate · **Build window:** 24 hours · **Deliverable:** public GitHub repo, runnable from README alone

## 1. Overview

A batch CLI tool: given **one Job Description (JD)** and **a folder of ≥10 resumes** (PDF / DOCX / TXT), produce a **scored, ranked shortlist with evidence-based explanations**, saved as JSON + CSV and printed to the terminal.

**Product statement (defines scope):** *"The agent takes a job description and a collection of resumes and produces a scored, ranked shortlist with evidence-based explanations."* Anything that does not directly serve this workflow is out of MVP scope.

**Design priorities, in order — never reversed:**

`Simple → Correct → Tested → Reproducible → Explainable → (only then) Sophisticated`

## 2. Goals and Non-Goals

**Goals**

- Parse PDF, DOCX, TXT; clean the text; keep raw text available for audit.
- LLM-based structured extraction: JD requirements (once) and candidate profiles (per resume).
- Hybrid relevance: embedding similarity + explicit skill overlap + experience + education + LLM qualitative review.
- Deterministic weighted final score with transparent sub-scores and deterministic tie-breaking.
- One command processes the whole batch; one bad resume never crashes the run.
- JSON + CSV outputs, including per-file errors; a stranger can run it using only the README.

**Non-goals (MVP)** — each must be justified in README → Tradeoffs:

Web UI · OCR / scanned PDFs · vector databases · fine-tuning · LangChain / LangGraph / CrewAI / AutoGen or any orchestration framework · multi-agent architectures · Kubernetes / deployment · multilingual resumes · auth, accounts, persistent databases.

## 3. Users

- **Primary:** a recruiter / hiring manager comparing many resumes against one JD.
- **Secondary:** a challenge evaluator who must be running locally within ~5 minutes using only the README.

## 4. End-to-End Workflow

1. Clone repo → install deps → set `OPENAI_API_KEY`
2. Place resumes in `data/resumes/`, JD in `data/job_description.txt`
3. Run one CLI command
4. Per resume: parse → clean → extract profile (LLM) → compute similarities → score → LLM review
5. Rank all successful candidates → write `results/results.json` + `results/results.csv` → print ranking

## 5. Architecture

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

**Module responsibilities (one job per file):**

| File | Sole responsibility |
| --- | --- |
| `main.py` | argparse CLI, exit codes |
| `config.py` | Every constant and weight; env loading |
| `models.py` | Pydantic schemas and enums |
| `parsers.py` | file → raw text |
| `jd_processor.py` | JD → JobRequirements (LLM, once, cached) |
| `embeddings.py` | Load model once; chunk-mean embed; cosine |
| `llm_client.py` | `LLMClient` class — the **only** file that imports `openai` |
| `scorer.py` | Pure deterministic scoring; no I/O, no LLM |
| `ranker.py` | Sorting, tie-breaking, rank assignment |
| `pipeline.py` | Orchestration + per-candidate error isolation |

**Rule:** `scorer.py` and `ranker.py` never import `openai`. All LLM access flows through `LLMClient`, so tests substitute `MockLLMClient` without monkey-patching.

## 6. Tech Stack and Dependencies

Python **3.11+**.

| Library | Purpose |
| --- | --- |
| `openai` | Responses API (`client.responses.create`) with structured outputs |
| `sentence-transformers` | Embeddings — `all-MiniLM-L6-v2` |
| `pypdf` | PDF text extraction |
| `python-docx` | DOCX extraction |
| `numpy` | Cosine similarity math |
| `pandas` | CSV output |
| `pydantic` (v2) | Schemas + LLM output validation |
| `python-dotenv` | Env loading |
| `pytest` | Tests |

**Deliberately excluded:**

- `scikit-learn` — cosine similarity is three lines of NumPy; don't carry a heavy dependency for one function.
- All orchestration frameworks (LangChain etc.) — nothing here needs them; the challenge rewards visible, explainable engineering.

`requirements.txt` ships with compatible version ranges; the README records the exact versions the sample run used (e.g. via `pip freeze`).

## 7. Repository Structure

```
resume-screening-agent/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── data/
│   ├── job_description.txt
│   └── resumes/            # 10+ synthetic resumes (pdf/docx/txt)
├── results/
│   ├── sample_results.json
│   └── sample_results.csv
├── src/
│   ├── __init__.py
│   ├── main.py  config.py  models.py  parsers.py
│   ├── jd_processor.py  embeddings.py  llm_client.py
│   ├── scorer.py  ranker.py  pipeline.py
└── tests/
    ├── fixtures/           # tiny sample.txt/.pdf/.docx + empty file
    ├── test_parsers.py
    ├── test_scorer.py
    └── test_pipeline.py
```

`tests/fixtures/` is the one intentional addition to the original layout: parser tests need real files.

## 8. Data Contracts

```python
class JobRequirements(BaseModel):
    role_title: str
    required_skills: list[str]
    preferred_skills: list[str]
    mandatory_skills: list[str]          # skills the JD explicitly marks mandatory / must-have
    responsibilities: list[str]
    education_requirements: list[str]
    experience_requirements: list[str]
    min_years_experience: float | None   # extracted once by the LLM; None if JD states none

class CandidateProfile(BaseModel):
    candidate_name: str
    email: str | None
    phone: str | None
    education: list[str]
    skills: list[str]
    experience: list[str]
    years_of_experience: float | None
    certifications: list[str]
    projects: list[str]

EducationMatch = Literal["meets", "related", "not_met", "unknown"]
Recommendation = Literal["strong_match", "potential_match", "weak_match"]

class LLMReview(BaseModel):
    strengths: list[str]
    matched_requirements: list[str]
    missing_requirements: list[str]
    relevant_experience: list[str]
    concerns: list[str]
    education_match: EducationMatch
    recommendation: Recommendation

class CandidateResult(BaseModel):
    rank: int
    candidate_name: str
    source_file: str
    semantic_score: float
    skill_score: float
    experience_score: float
    education_score: float
    llm_score: float
    mandatory_penalty: float             # transparency: shown, not hidden
    final_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    strengths: list[str]
    concerns: list[str]
    recommendation: Recommendation

class ProcessingError(BaseModel):
    source_file: str
    stage: Literal["parse", "extract_profile", "llm_review", "scoring"]
    error: str
```

**Extraction honesty rule (stated verbatim in every extraction prompt):** *Only extract information explicitly present in the document. Never infer missing facts. Unknown scalar → `null`; unknown list → `[]`. Never infer demographic or protected characteristics.*

## 9. Scoring Model — the Deterministic Core

**Determinism statement.** Every number is produced by pure Python from (a) local embedding math and (b) small, schema-constrained LLM outputs (enums and extracted lists). The formula, weights, and mappings are fixed in `config.py`. Only the LLM's qualitative inputs may vary between runs — this is stated in the README. LLM influence on the final score is capped: 10% via recommendation, plus the education classification (10%).

**Skill normalization.** All set operations use `norm(s)` = lowercase → trim → collapse whitespace → map through `SKILL_ALIASES` (a small, reviewed dict in `config.py`, e.g. `"pytorch framework" → "pytorch"`, `"scikit learn" → "scikit-learn"`). Displayed skill names keep the JD's casing.

**Sub-scores:**

| Sub-score | Formula | Edge cases |
| --- | --- | --- |
| Semantic (0–100) | `0.70 · targeted + 0.30 · full`, each = `clamp(cosine, 0, 1) · 100` | Targeted JD = required skills + responsibilities; targeted candidate = skills + experience + projects. If the candidate's targeted text is empty, fall back to full-text similarity for that component. |
| Skill (0–100) | `100 · matched ÷ required` (skill counts after alias normalization) | JD lists no required skills → **70** |
| Experience (0–100) | `100 · min(1, years / min_years)` | JD states no requirement → **70**; candidate years `null` → **50** and add "experience unverified" to concerns |
| Education (0–100) | map `education_match`: meets **100** / related **70** / not_met **30** / unknown **50** | JD lists no education requirement → **70** (skip LLM judgement entirely) |
| LLM (0–100) | map recommendation: strong **100** / potential **70** / weak **40** | — |

**Neutral-default policy (documented in README):** JD-side silence → **70** (neutral-positive). Candidate-side missing evidence → **50** (unknown, always flagged in concerns). Never treat absence as 0 or as a match.

**Final score:**

```
base        = 0.40·semantic + 0.25·skill + 0.15·experience + 0.10·education + 0.10·llm
penalty     = 5 · (# mandatory skills missing)      # capped at 15
final_score = round(max(0, base − penalty), 2)
```

Mandatory-skill penalties never hard-eliminate a candidate — ranking and explanation are always preserved.

**Worked example:** semantic 91.40, skill 92.00, experience 100, education 100, llm 100 → `base = 36.56 + 23.00 + 15.00 + 10.00 + 10.00 = 94.56`. If "NLP" were a missing mandatory skill → `94.56 − 5 = 89.56`.

**Weights rationale:** semantic largest (captures relevance beyond keywords) → skill match next (critical gaps must hurt) → experience matters but must not dominate → education light → LLM advisory only. Weights live in exactly one place: `config.py`.

**Tie-breaking (fully deterministic):** `final_score` desc → `skill_score` desc → `semantic_score` desc → `candidate_name` asc. Ranks are assigned **only after** sorting. Failed candidates are never ranked; they appear under `errors`.

## 10. Semantic Similarity

- Model: `sentence-transformers/all-MiniLM-L6-v2`, instantiated **once per run** — never inside the per-resume loop.
- **Long-text handling:** MiniLM truncates at 256 tokens, and resumes routinely exceed that. Split each document into ~200-word chunks (50-word overlap), encode in batches, and use the **mean of the chunk embeddings**. Deterministic, and long resumes are no longer silently truncated.
- `cosine = dot(a, b) / (‖a‖ · ‖b‖)` in NumPy; clamp to `[0, 1]` before scaling to 0–100.
- JD embeddings are computed once; all resume chunks are encoded in batched calls.

## 11. LLM Integration

**Call budget:** 1 JD-extraction call + 2 calls per candidate = **21 calls for 10 resumes**. Keep the two-stage split (extract, then evaluate): better separation of concerns and far easier debugging. A merged single-call variant is documented under Future Work.

```python
class LLMClient:
    def extract_jd(self, jd_text: str) -> JobRequirements: ...
    def extract_candidate(self, resume_text: str) -> CandidateProfile: ...
    def evaluate_candidate(self, jd_text, profile, resume_text) -> LLMReview: ...
```

- Official `openai` SDK, **Responses API** with **structured outputs** (JSON Schema / Pydantic text format) — never parse free-form text.
- Send at most `MAX_RESUME_CHARS` (default 12000) of cleaned text per prompt.
- **Retries:** 3 attempts, backoff 1s → 2s → 4s. Exhaustion → `ProcessingError` for that candidate; the batch continues.
- Never log prompts, resume bodies, or API keys.
- Use low temperature for extraction where the model supports it; regardless, document run-to-run qualitative variability.

**Evaluation system prompt (fixed rules):**

```
You are a resume screening analyst comparing a candidate resume against a job description.
Rules:
1. Use only information explicitly present in the provided resume.
2. Never invent skills, experience, education, certifications, or achievements.
3. Do not infer demographic characteristics.
4. Never consider age, gender, race, religion, nationality, photograph, address,
   marital status, political views, or any other protected/irrelevant trait.
5. Focus only on job-relevant qualifications.
6. Separate clearly matched requirements from missing requirements.
7. Give concise, evidence-based reasoning.
8. Return exactly the structured output requested.
```

**Fairness constraint** applies to extraction, review, and scoring alike, and is stated in the prompt, the scorer's module docstring, and the README.

## 12. Parsing and Cleaning

`extract_text(path: Path) -> str` dispatches on suffix: `.pdf` → `pypdf` page loop (`page.extract_text() or ""`); `.docx` → `python-docx` paragraphs + table cells; `.txt` → UTF-8. Unknown suffix → `ProcessingError(stage="parse")`. Empty or whitespace-only text → failed with `"No extractable text found"`; **empty content is never sent to the LLM.**

`clean_text(text: str) -> str`: normalize `\r\n` → `\n`, collapse 3+ newlines to 2, strip trailing spaces, collapse space runs. Preserve section headings, punctuation, and bullets. **No** stopword removal, stemming, or lemmatization. Raw text stays in memory for audit/debug.

## 13. CLI and Outputs

```bash
python -m src.main \
    --job-description data/job_description.txt \
    --resume-dir data/resumes \
    --output-dir results
```

All three paths have the defaults shown; `--verbose` enables DEBUG logs; `--help` works. **Exit code 0** if at least one candidate was ranked, non-zero otherwise.

Terminal output:

```
Resume Screening Agent
======================
Job: Machine Learning Engineer
Resumes found: 10

[1/10] candidate_01.pdf   ok — 84.12
...
[6/10] candidate_06.pdf   FAILED — parse (see results.json → errors)

Ranking complete — 9 succeeded, 1 failed
 1. Candidate 07   94.56   strong_match
 2. Candidate 03   88.42   strong_match
 3. Candidate 01   81.35   potential_match

Results written: results/results.json, results/results.csv
```

**results.json envelope:**

```json
{
  "job_title": "Machine Learning Engineer",
  "generated_at": "ISO-8601 UTC timestamp",
  "config": {"llm_model": "...", "embedding_model": "...", "weights": {"semantic": 0.40, "skill": 0.25, "experience": 0.15, "education": 0.10, "llm": 0.10}},
  "counts": {"processed": 10, "succeeded": 9, "failed": 1},
  "results": [ "CandidateResult objects in rank order" ],
  "errors": [ "ProcessingError objects" ]
}
```

**CSV columns:** `rank, candidate_name, source_file, semantic_score, skill_score, experience_score, education_score, llm_score, mandatory_penalty, final_score, recommendation, matched_skills, missing_skills, strengths, concerns` — lists serialized as `"; "`-joined strings.

**Committed sample artifacts** (`results/sample_results.json|csv`) must be produced by a real run. Never hand-write or hand-edit numbers.

## 14. Error Handling and Reliability

- Per-candidate `try/except` around parse → extract → score; failures recorded as `ProcessingError`, batch continues.
- Partial results are always written: successful candidates ranked, failures listed under `errors`.
- End-of-run summary prints Processed / Successful / Failed counts.
- Retry policy as in §11.
- `logging` module: INFO for progress and scores, WARNING for thin extractions, ERROR for failures; never log keys or resume content.

## 15. Configuration and Security

`src/config.py` is the **only** place constants live: `OPENAI_API_KEY`, `OPENAI_MODEL` (default `gpt-5`), `EMBEDDING_MODEL`, the five weights, `MANDATORY_SKILL_PENALTY=5`, `PENALTY_CAP=15`, `MAX_RETRIES=3`, `BACKOFF_BASE_SECONDS=1`, `MAX_RESUME_CHARS=12000`, `CHUNK_WORDS=200`, `CHUNK_OVERLAP=50`, `SKILL_ALIASES`, the recommendation/education score maps, and the neutral defaults (70 / 50).

`.env.example` contains `OPENAI_API_KEY` and `OPENAI_MODEL`. `.env` is gitignored. Keys are never hardcoded, committed, or printed. Sample resumes are synthetic and each carries a "fictional candidate" notice. No personal data is stored beyond the sample dataset.

## 16. Sample Dataset

10 fictional resumes, intentionally spread across fit levels:

| Candidate | Profile | Expected behavior |
| --- | --- | --- |
| 01 | Strong ML engineer | Top tier |
| 02 | Strong software engineer, weak ML | Near-miss |
| 03 | Strong NLP specialist | Top tier |
| 04 | Weak ML background | Bottom tier |
| 05 | Data analyst | Mid tier |
| 06 | Frontend engineer | Bottom tier |
| 07 | End-to-end ML + deployment | Top tier |
| 08 | Recent graduate | Mid tier, experience penalty visible |
| 09 | DevOps engineer | Near-miss |
| 10 | Research-oriented ML | Mid-to-top, deployment gap visible |

Rules: text-based PDFs only (no scans); include ≥1 DOCX and ≥1 TXT to prove parser coverage; realistic but fully invented details; the sample JD must clearly separate required / preferred / mandatory skills so the penalty path is exercised.

## 17. Testing Strategy

**No API key in tests.** `MockLLMClient` returns fixed schemas; unit tests inject a stub embedding function for speed. One optional slow test may load the real model.

| Area | Tests |
| --- | --- |
| Parsers | TXT / PDF / DOCX extraction, empty file, unknown extension |
| Cleaning | whitespace/newline normalization, headings preserved |
| Normalization | case/whitespace folding, alias mapping |
| Skill score | 5/5 → 100 · 3/5 → 60 · no required skills → 70 |
| Experience | meets → 100 · 1y vs 3y → 33.33 · no JD requirement → 70 · null years → 50 + concern flagged |
| Education | mapping of all four enum values · JD silent → 70 |
| Semantic | cosine clamped when > 1 or < 0 · 70/30 blend arithmetic |
| Final score | weighted-sum arithmetic · penalty −5 · penalty cap −15 · floor at 0 |
| Ranking | sort desc · tie-break chain · ranks assigned after sort · failed candidates excluded |
| Pipeline (integration) | 2 fixture resumes + MockLLMClient → valid JSON envelope, schema-valid results, ranks present; 1 corrupt file among good ones → recorded error, run completes |

## 18. README Requirements

The README must contain exactly these major sections, in order:

1. Project Overview · 2. Features · 3. Architecture · 4. Tech Stack · 5. Project Structure · 6. Installation · 7. Environment Variables · 8. Running the Agent · 9. Input Format · 10. Output Format · 11. Scoring Method · 12. Example Run · 13. Testing · 14. Design Choices · 15. Tradeoffs · 16. Limitations · 17. Privacy/Fairness Considerations · 18. Future Improvements
- Installation must work verbatim for a stranger: clone → `python -m venv .venv` → activate (both Windows and Unix commands) → `pip install -r requirements.txt` → copy `.env.example` to `.env` (both shells) → add key → run the command.
- Example Run shows **real output from the committed sample dataset** — no fabricated numbers.
- Tradeoffs explicitly justify excluding: fine-tuning, vector databases, LangChain, multi-agent designs, Kubernetes, a web UI, scikit-learn.

## 19. Acceptance Criteria and Definition of Done

**Inputs:** one JD file · ≥10 sample resumes · resumes load automatically.
**Parsing:** PDF + TXT + DOCX work · empty/corrupt files handled safely.
**NLP:** embedding model loads once · JD and resume embeddings generated · similarity computed and normalized.
**LLM:** key from env · structured outputs validated by Pydantic · hallucination-resistant prompts used.
**Scoring:** all five sub-scores + penalty + weighted final computed per §9 formulas.
**Ranking:** sorted descending · ranks after sort · deterministic tie-break.
**Output:** JSON (with `errors`) + CSV + terminal summary.
**Reliability:** one bad resume doesn't crash the batch · retries exist · errors recorded and reported.
**Docs:** README complete per §18 · scoring method explained · real sample output committed.
**Submission:** public repo · no secrets · all sample data committed · multiple development commits.

**Definition of Done:** from a *clean* machine — clone, venv, install, set `OPENAI_API_KEY`, run one command → ranked candidates + scores + reasoning + `results.json` + `results.csv`, **without modifying any source code**. Verified by the clean-run phase (§20).

## 20. Build Order

1. **Repo skeleton** — structure, config, `.env.example`, `.gitignore`.
2. **Parsers + cleaning** — with tests; no LLM work yet.
3. **JD processor** — schema-validated extraction; test with mock.
4. **Embeddings** — chunk-mean + cosine; numeric tests.
5. **Candidate extraction + evaluation** — mock-first, then real API; Pydantic validation.
6. **Scorer + ranker** — pure functions, most heavily tested code in the repo.
7. **Pipeline + CLI + outputs + error isolation** — full batch run.
8. **Dataset + real run + README + clean run** — generate 10 resumes, execute, commit the real artifacts, write docs last, then delete `.venv`/`.env` and re-run from README alone. Only then is it submission-ready.

## 21. Coding-Agent Rules

1. No undocumented libraries; no orchestration frameworks.
2. No hardcoded rankings, fake model outputs, or API keys.
3. Sample results only from real executions.
4. Small, typed, single-purpose functions.
5. Validate every LLM response with Pydantic.
6. All scoring math lives outside the LLM, in `scorer.py`.
7. Per-file failures are isolated and recorded.
8. One responsibility per source file.
9. Tests run before declaring completion.
10. Full end-to-end run before writing the README.
11. Every README command verified by actual execution.
12. CLI first — no UI work until the CLI is fully working (and none is required).

## 22. Limitations and Future Work

**Known limitations (stated in README):** scanned/image-only PDFs fail (no OCR in MVP) · unusual layouts degrade extraction · LLM qualitative outputs vary run-to-run (final score is ≥90% deterministic by construction) · alias normalization is a small manual map · ambiguous dates → imperfect years-of-experience · this is **decision support, not an autonomous hiring decision-maker**.

**Future improvements (do not build in MVP):** OCR · resume section classification · skill taxonomy normalization · cross-encoder reranking over the embedding shortlist (the classic two-stage retrieve-and-rerank pattern) · BM25 + embedding hybrid · vector database · recruiter dashboard · human-in-the-loop review · multilingual resumes · duplicate detection · merged single-call LLM variant for cost · evaluation benchmark dataset.

---

**The architectural point this project is meant to demonstrate:** the difference between *an LLM* and *an AI application built around one*. The LLM does language reasoning; Python does orchestration; Sentence Transformers does similarity; the scoring engine does deterministic ranking; the CLI exposes the workflow; the README makes it reproducible.