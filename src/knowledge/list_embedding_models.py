"""
One-off helper: lists every Gemini model available to your API key and
prints only the ones that support embedContent (i.e. can be used as
EMBEDDING_MODEL_NAME in config.py).

Run once:
    python -m src.knowledge.list_embedding_models

Not part of the app's runtime — delete this file once you've picked a model
name and put it in config.py, or keep it around for whenever the model
lineup changes.
"""

from src.gemini_client import get_client


def main() -> None:
    client = get_client()
    print("Models available to this API key that support embedContent:\n")
    for model in client.models.list():
        if "embedContent" in getattr(model, "supported_actions", []):
            print(f"  {model.name}")

    print(
        "\nIf nothing printed above, your API key may not have embeddings "
        "access yet, or the SDK's supported_actions field name has changed — "
        "in that case run list_all() below to see the raw model objects."
    )


def list_all() -> None:
    """Fallback: print every model with its full metadata, unfiltered."""
    client = get_client()
    for model in client.models.list():
        print(model)
        print("-" * 40)


if __name__ == "__main__":
    main()