"""
One-time (rerun-when-the-knowledge-base-changes) script that embeds every
chunk produced by loader.py and saves the resulting vectors + metadata to
disk as a local index.

This is NOT called at request time — conversation.py never imports this
module. It's a standalone build step you run manually:

    python -m src.knowledge.embed

...whenever data/ingredients/ingredients_knowledge_base.json is added to,
edited, or corrected. Re-run it after any change to that file, or retrieval
will keep serving stale results.
"""

from src.config import EMBED_MODEL_NAME
from src.gemini_client import get_client
from src.knowledge.loader import load_chunks
import json
import numpy as np
import os

INDEX_DIR = os.path.join(os.path.dirname(__file__), "index")
EMBEDDINGS_PATH = os.path.join(INDEX_DIR, "embeddings.npy")
CHUNKS_PATH = os.path.join(INDEX_DIR, "chunks.json")


def embed_text(client, text: str) -> None:
    response = client.models.embed_content(model=EMBED_MODEL_NAME, contents=text)
    return response.embeddings[0].values


def build_index() -> None:
    os.makedirs(INDEX_DIR, exist_ok=True)

    chunks = load_chunks()
    client = get_client()

    vectors = []
    for i, chunk in enumerate(chunks):
        print(f"Embedding chunk {i + 1}/{len(chunks)}: {chunk['chunk_id']}")
        vectors.append(embed_text(client, chunk["text"]))

    embeddings = np.array(vectors, dtype=np.float32)
    np.save(EMBEDDINGS_PATH, embeddings)
    with open(CHUNKS_PATH, "w") as f:
        json.dump(chunks, f, indent=2, ensure_ascii=False)

    print(
        f"Saved {embeddings.shape[0]} embeddings (dim={embeddings.shape[1]}) -> {EMBEDDINGS_PATH}"
    )
    print(f"Saved {len(chunks)} chunk records -> {CHUNKS_PATH}")
    print("Done!")


if __name__ == "__main__":
    build_index()
