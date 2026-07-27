"""
Runtime retrieval: embed an incoming query, compare it against the stored
knowledge base embeddings, and return the most relevant chunks above a
relevance threshold.

Returning an empty list when nothing is relevant enough is the mechanism
behind "the bot says so rather than making something up" — conversation.py
checks for an empty result and tells the model no context was found, instead
of ever letting a low-confidence match get treated as ground truth.
"""

import json
import os
import numpy as np
from src.config import EMBED_MODEL_NAME
from src.gemini_client import get_client

INDEX_DIR = os.path.join(os.path.dirname(__file__), "index")
EMBEDDINGS_PATH = os.path.join(INDEX_DIR, "embeddings.npy")
CHUNKS_PATH = os.path.join(INDEX_DIR, "chunks.json")

DEFAULT_THRESHOLD = 0.75  # cosine similarity
DEFAULT_TOP_K = 3

embeddings = None
chunks = None


def load_index():
    global embeddings, chunks
    if embeddings is None or chunks is None:
        if not os.path.exists(EMBEDDINGS_PATH) or not os.path.exists(CHUNKS_PATH):
            raise FileNotFoundError(
                f"Embeddings or chunks file not found. Run embed.py first."
            )
        embeddings = np.load(EMBEDDINGS_PATH)
        with open(CHUNKS_PATH, "r") as f:
            chunks = json.load(f)

    return embeddings, chunks


def cosine_similarity(
    query_vector: np.ndarray, embeddings_matrix: np.ndarray
) -> np.ndarray:
    """Returns a vector of cosine similarities between the query and each embedding."""
    query_norm = query_vector / (np.linalg.norm(query_vector) + 1e-10)
    embeddings_norm = embeddings_matrix / (
        np.linalg.norm(embeddings_matrix, axis=1, keepdims=True) + 1e-10
    )
    return embeddings_norm @ query_norm


def embed_query(client, query: str) -> np.ndarray:
    response = client.models.embed_content(model=EMBED_MODEL_NAME, contents=query)
    return np.array(response.embeddings[0].values, dtype=np.float32)


def retrieve(
    query: str, threshold: float = DEFAULT_THRESHOLD, top_k: int = DEFAULT_TOP_K
) -> list:
    """
    Returns up to `top_k` chunk dicts (chunk_id, ingredient_id,
    ingredient_name, chunk_type, text, score), sorted by relevance,
    highest first.

    Returns an empty list if the single best match is below `threshold` —
    callers should treat an empty list as "nothing relevant was found," not
    as "there were zero chunks to search."
    """
    embeddings, chunks = load_index()
    client = get_client()

    query_vector = embed_query(client, query)
    scores = cosine_similarity(query_vector, embeddings)
    ranked_indices = np.argsort(scores)[::-1][:top_k]

    if len(ranked_indices) == 0 or scores[ranked_indices[0]] < threshold:
        return []

    results = []
    for idx in ranked_indices:
        score = float(scores[idx])
        if score < threshold:
            break
        chunk = chunks[idx]
        results.append({**chunk, "score": round(score, 4)})

    return results


if __name__ == "__main__":
    import sys

    test_query = (
        sys.argv[1] if len(sys.argv) > 1 else "Can I use retinol with vitamin C?"
    )
    found = retrieve(test_query)
    if not found:
        print(f"No relevant chunks found above threshold for: {test_query!r}")
    else:
        for r in found:
            print(f"[{r['score']}] {r['chunk_id']}: {r['text'][:80]}...")
