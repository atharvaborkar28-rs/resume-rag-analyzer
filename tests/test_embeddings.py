import pytest

def test_embedding_module_imports():
    from utils.embeddings import calculate_semantic_similarity
    assert callable(calculate_semantic_similarity)
