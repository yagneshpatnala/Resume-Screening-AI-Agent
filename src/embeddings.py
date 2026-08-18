"""Embedding engine and semantic similarity computation using SentenceTransformers."""

import logging
from typing import List
import numpy as np
from src.config import (
    CHUNK_OVERLAP,
    CHUNK_WORDS,
    EMBEDDING_MODEL_NAME,
    FULL_SIMILARITY_WEIGHT,
    TARGETED_SIMILARITY_WEIGHT,
)

logger = logging.getLogger(__name__)


def chunk_text(text: str, chunk_size: int = CHUNK_WORDS, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Split text into word chunks with specified overlap.

    Args:
        text: Input text string.
        chunk_size: Approximate number of words per chunk (default 200).
        overlap: Number of overlapping words between consecutive chunks (default 50).

    Returns:
        List of text chunks. Returns [text] if text has fewer words than chunk_size.
    """
    words = text.split()
    if not words:
        return [""]

    if len(words) <= chunk_size:
        return [text]

    step = max(1, chunk_size - overlap)
    chunks = []
    for i in range(0, len(words), step):
        chunk_words = words[i : i + chunk_size]
        chunk_str = " ".join(chunk_words)
        chunks.append(chunk_str)
        if i + chunk_size >= len(words):
            break

    return chunks


def compute_cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Compute cosine similarity between two 1D NumPy vectors, clamped to [0.0, 1.0].

    Args:
        vec_a: First 1D vector.
        vec_b: Second 1D vector.

    Returns:
        Cosine similarity clamped to [0.0, 1.0].
    """
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)

    if norm_a == 0.0 or norm_b == 0.0 or np.isnan(norm_a) or np.isnan(norm_b):
        return 0.0

    dot_product = np.dot(vec_a, vec_b)
    cosine = dot_product / (norm_a * norm_b)

    # Clamp to [0.0, 1.0] to guard against numerical precision issues
    return float(np.clip(cosine, 0.0, 1.0))


class EmbeddingEngine:
    """Singleton-style wrapper for SentenceTransformer model and chunk-mean embeddings."""

    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME):
        logger.info("Initializing SentenceTransformer embedding model: %s", model_name)
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def embed_document(self, text: str) -> np.ndarray:
        """Compute chunk-mean embedding for arbitrary-length document text.

        Splits text into overlapping chunks, computes embeddings in a single batch,
        and returns the mean pooling vector.
        """
        if not text or text.isspace():
            # Return zero vector of appropriate dimension
            dim = self.model.get_sentence_embedding_dimension()
            return np.zeros(dim, dtype=np.float32)

        chunks = chunk_text(text, chunk_size=CHUNK_WORDS, overlap=CHUNK_OVERLAP)
        chunk_embeddings = self.model.encode(
            chunks,
            batch_size=16,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=False,
        )

        # Average across chunks (chunk-mean)
        mean_embedding = np.mean(chunk_embeddings, axis=0)
        return mean_embedding

    def compute_semantic_score(
        self,
        full_jd_embedding: np.ndarray,
        targeted_jd_embedding: np.ndarray,
        full_resume_text: str,
        targeted_resume_text: str,
    ) -> float:
        """Compute blended semantic similarity score (0.0 to 100.0).

        Semantic = 0.70 * targeted + 0.30 * full, each = clamp(cosine, 0, 1) * 100.
        If candidate's targeted text is empty, falls back to full-text similarity for that component.
        """
        full_resume_emb = self.embed_document(full_resume_text)
        full_sim = compute_cosine_similarity(full_jd_embedding, full_resume_emb)

        if targeted_resume_text and not targeted_resume_text.isspace():
            targeted_resume_emb = self.embed_document(targeted_resume_text)
            targeted_sim = compute_cosine_similarity(targeted_jd_embedding, targeted_resume_emb)
        else:
            # Fall back to full similarity if targeted text is empty
            targeted_sim = full_sim

        blended_sim = (
            TARGETED_SIMILARITY_WEIGHT * targeted_sim
            + FULL_SIMILARITY_WEIGHT * full_sim
        )

        score = float(np.clip(blended_sim * 100.0, 0.0, 100.0))
        return round(score, 2)
