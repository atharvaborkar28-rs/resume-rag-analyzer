from functools import lru_cache

import numpy as np
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import EMBEDDING_MODEL

try:
    from langchain_huggingface import HuggingFaceEmbeddings
except ImportError:  # falls back to the deprecated location
    from langchain_community.embeddings import HuggingFaceEmbeddings

# Semantic scoring uses its own chunking (independent of the RAG chunk size).
# ~600 chars is roughly 150 tokens, comfortably inside MiniLM's 256-token window.
SEMANTIC_CHUNK_SIZE = 600
SEMANTIC_CHUNK_OVERLAP = 80

# Calibrated on sample resumes: an unrelated resume scored ~0.19 raw, relevant ones
# ~0.60-0.70. Raw values are rescaled [SIM_LOW, SIM_HIGH] -> [0, 100].
SIM_LOW = 0.20
SIM_HIGH = 0.75


@lru_cache(maxsize=1)
def get_embeddings():
    """Load the model once per process (it was reloaded on every call before)."""
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        encode_kwargs={"normalize_embeddings": True},
    )


def build_shared_vector_store(chunks, candidate_id=None):
    """Optionally tag chunks with a candidate id so retrieval can be filtered."""
    metadatas = (
        [{"candidate": candidate_id, "chunk_id": i} for i in range(len(chunks))]
        if candidate_id
        else None
    )
    return FAISS.from_texts(chunks, get_embeddings(), metadatas=metadatas)


def _chunk(text):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=SEMANTIC_CHUNK_SIZE,
        chunk_overlap=SEMANTIC_CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return [c for c in splitter.split_text(text) if c.strip()]


@lru_cache(maxsize=64)
def _embed_chunks(chunks: tuple):
    """L2-normalised embeddings, cached so the JD is embedded once, not once per candidate."""
    vecs = np.array(get_embeddings().embed_documents(list(chunks)), dtype="float32")
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    return vecs / np.clip(norms, 1e-9, None)


def calculate_semantic_similarity(resume_text, jd_text):
    """Chunk-level match, returned as 0-100.

    For every JD chunk, take its best-matching resume chunk, then average.
    This avoids MiniLM silently truncating whole documents to ~256 tokens.
    """
    resume_chunks = _chunk(resume_text)
    jd_chunks = _chunk(jd_text)
    if not resume_chunks or not jd_chunks:
        return 0.0

    resume_vecs = _embed_chunks(tuple(resume_chunks))
    jd_vecs = _embed_chunks(tuple(jd_chunks))

    sims = jd_vecs @ resume_vecs.T            # (jd_chunks, resume_chunks)
    raw = float(sims.max(axis=1).mean())
    
    scaled = (raw - SIM_LOW) / (SIM_HIGH - SIM_LOW)
    return round(max(0.0, min(1.0, scaled)) * 100, 2)