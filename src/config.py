"""Configuration constants, weights, score mappings, and environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env if present
load_dotenv()

# Base directories
ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT_DIR / "data"
DEFAULT_RESUME_DIR = DEFAULT_DATA_DIR / "resumes"
DEFAULT_JD_PATH = DEFAULT_DATA_DIR / "job_description.txt"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "results"

# API and Model configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

# Long text handling & chunking
CHUNK_WORDS = 200
CHUNK_OVERLAP = 50
MAX_RESUME_CHARS = 12000

# Retries
MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 1.0

# Sub-score weights (Must sum to 1.0)
WEIGHT_SEMANTIC = 0.40
WEIGHT_SKILL = 0.25
WEIGHT_EXPERIENCE = 0.15
WEIGHT_EDUCATION = 0.10
WEIGHT_LLM = 0.10

WEIGHTS_DICT = {
    "semantic": WEIGHT_SEMANTIC,
    "skill": WEIGHT_SKILL,
    "experience": WEIGHT_EXPERIENCE,
    "education": WEIGHT_EDUCATION,
    "llm": WEIGHT_LLM,
}

# Semantic sub-score blending
TARGETED_SIMILARITY_WEIGHT = 0.70
FULL_SIMILARITY_WEIGHT = 0.30

# Penalties
MANDATORY_SKILL_PENALTY = 5.0
PENALTY_CAP = 15.0

# Neutral default policies (PRD §9)
# JD-side silence (e.g. no required skills, no min years, no education req) -> 70.0
NEUTRAL_DEFAULT_JD = 70.0
# Candidate-side missing evidence (e.g. unverified years of experience) -> 50.0
NEUTRAL_DEFAULT_CANDIDATE_MISSING = 50.0

# Categorical Score Maps
EDUCATION_SCORE_MAP = {
    "meets": 100.0,
    "related": 70.0,
    "not_met": 30.0,
    "unknown": 50.0,
}

LLM_RECOMMENDATION_SCORE_MAP = {
    "strong_match": 100.0,
    "potential_match": 70.0,
    "weak_match": 40.0,
}

# Skill aliases for normalization
SKILL_ALIASES = {
    "pytorch framework": "pytorch",
    "torch": "pytorch",
    "scikit learn": "scikit-learn",
    "scikitlearn": "scikit-learn",
    "sklearn": "scikit-learn",
    "tf": "tensorflow",
    "tensorflow framework": "tensorflow",
    "aws": "amazon web services",
    "gcp": "google cloud platform",
    "azure": "microsoft azure",
    "nlp": "natural language processing",
    "llms": "large language models",
    "llm": "large language models",
    "genai": "generative ai",
    "postgres": "postgresql",
    "k8s": "kubernetes",
    "mlops": "machine learning operations",
    "ci/cd": "cicd",
    "continuous integration": "cicd",
}

# Extraction honesty rule (verbatim requirement from PRD §8 & §11)
EXTRACTION_HONESTY_RULE = (
    "Only extract information explicitly present in the document. "
    "Never infer missing facts. Unknown scalar -> null; unknown list -> []. "
    "Never infer demographic or protected characteristics."
)

EVALUATION_SYSTEM_PROMPT = """You are a resume screening analyst comparing a candidate resume against a job description.
Rules:
1. Use only information explicitly present in the provided resume.
2. Never invent skills, experience, education, certifications, or achievements.
3. Do not infer demographic characteristics.
4. Never consider age, gender, race, religion, nationality, photograph, address,
   marital status, political views, or any other protected/irrelevant trait.
5. Focus only on job-relevant qualifications.
6. Separate clearly matched requirements from missing requirements.
7. Give concise, evidence-based reasoning.
8. Return exactly the structured output requested."""
