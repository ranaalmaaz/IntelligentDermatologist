"""
Loads the ingredient knowledge base JSON and turns it into a flat list of
retrievable chunks.

Chunk boundaries follow ingredient (and field) boundaries, not arbitrary
character splits, per the Phase 2 requirements: each ingredient produces a
"profile" chunk (benefits/contraindications/usage) and, if it has any listed
interactions, a separate "interactions" chunk. Splitting interactions out on
their own keeps that chunk's embedding focused on interaction language
specifically, which is what most of the target queries ("can I use X with
Y?") are actually about.
"""

import json
import os
from typing import Optional

PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "data",
    "ingredients",
    "ingredients_knowledge_base.json",
)


def format_profile_text(ingredient: dict) -> str:
    aliases = ",".join(ingredient.get("aliases", [])) or "None"

    return (
        f"Ingredient: {ingredient['name']}\n"
        f"Aliases: {aliases}\n"
        f"Category: {ingredient['category']}\n"
        f"Benefits: {ingredient['benefits']}\n"
        f"Contraindications: {ingredient['contraindications']}\n"
        f"Usage notes: {ingredient['usage_notes']}"
    )


def format_interactions_text(ingredient: dict) -> Optional[str]:
    interactions = ingredient.get("interactions", [])
    if not interactions:
        return None

    lines = [f"Ingredient: {ingredient['name']} — known interactions:"]
    for interaction in interactions:
        lines.append(f"- With {interaction['with']}: {interaction['note']}")

    return "\n".join(lines)


def load_chunks() -> list:
    """
    Reads the ingredient knowledge base and returns a flat list of chunk
    dicts, each with:
        chunk_id         unique id, e.g. "retinol__profile"
        ingredient_id     e.g. "retinol"
        ingredient_name   e.g. "Retinol"
        chunk_type        "profile" or "interactions"
        text              the flattened text that gets embedded
    """
    print(f"Trying to open: {PATH}")
    print(f"Absolute path: {os.path.abspath(PATH)}")
    with open(PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    chunks = []
    for ingredient in data["ingredients"]:
        chunks.append(
            {
                "chunk_id": f"{ingredient['id']}__profile",
                "ingredient_id": ingredient["id"],
                "ingredient_name": ingredient["name"],
                "chunk_type": "profile",
                "text": format_profile_text(ingredient),
            }
        )

        interactions_text = format_interactions_text(ingredient)
        if interactions_text:
            chunks.append(
                {
                    "chunk_id": f"{ingredient['id']}__interactions",
                    "ingredient_id": ingredient["id"],
                    "ingredient_name": ingredient["name"],
                    "chunk_type": "interactions",
                    "text": interactions_text,
                }
            )

    return chunks


if __name__ == "__main__":
    all_chunks = load_chunks()
    n_ingredients = len({c["ingredient_id"] for c in all_chunks})
    print(f"Loaded {len(all_chunks)} chunks from {n_ingredients} ingredients.")
    print("--- sample chunk ---")
    print(all_chunks[0]["text"])
