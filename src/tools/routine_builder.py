"""
get_routine_template(skin_type: str, concerns: list[str]) -> dict

Builds an AM/PM routine as structured data (not prose) from
data/routines/routine_rules.json, then validates it against
src/schemas/routine_schema.py before returning. If validation fails (a bug
in the construction logic, not a user-input problem), the tool returns an
{"error": ...} payload instead of raising, so the caller (dispatcher.py)
can hand that back to the model as a function_response and let it react,
rather than crashing the conversation.
"""

import json
import os
from pydantic import ValidationError
from src.schemas.routine_schema import Routine

RULES_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "data", "routines", "routine_rules.json"
)


def _load_rules() -> dict:
    with open(RULES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def build_block(concerns: list[str], rules: dict, slot: str) -> list[dict]:
    """Builds the ordered step list for one of 'am' / 'pm'."""
    categories_in_slot = list(
        rules["base_steps"][slot]
    )  # e.g. ["cleanser", "moisturizer", "sunscreen"]
    notes_by_category = {}
    steps = []
    for concern in concerns:
        mapping = rules["concern_serum_map"].get(concern.strip().lower())
        if not mapping or mapping["slot"] != slot:
            continue

        category = mapping["category"]
        if category not in categories_in_slot:
            categories_in_slot.append(category)

        note = (
            f"{mapping['note']} ({mapping['ingredient_class']}; {mapping['frequency']})"
        )
        # If two concerns map to the same category/slot, combine the notes
        # rather than silently dropping one of them.
        notes_by_category[category] = (
            note
            if category not in notes_by_category
            else f"{notes_by_category[category]} Also: {note}"
        )

    step_order = rules["step_order"]
    ordered_categories = sorted(
        set(categories_in_slot), key=lambda c: step_order.index(c)
    )

    for i, category in enumerate(ordered_categories, start=1):
        steps.append(
            {
                "order": i,
                "category": category,
                "note": notes_by_category.get(category),
            }
        )
    return steps


def get_routine_template(skin_type: str, concerns: list[str]) -> dict:
    """
    Args:
        skin_type: one of oily/dry/combination/sensitive/normal (case-insensitive;
            unrecognized values are still built, just without a skin-type note).
        concerns: e.g. ["acne", "hyperpigmentation"]. Unrecognized concerns are
            ignored for the serum/exfoliant slot but don't error the whole call.

    Returns either a validated routine dict (skin_type, concerns, am, pm) or
    {"error": "..."} if construction produced something that fails schema
    validation.
    """
    rules = _load_rules()
    normalized_skin_type = skin_type.strip().lower()

    am_steps = build_block(concerns, rules, "am")
    pm_steps = build_block(concerns, rules, "pm")

    candidate = {
        "skin_type": normalized_skin_type,
        "concerns": [c.strip().lower() for c in concerns],
        "am": am_steps,
        "pm": pm_steps,
    }

    try:
        validated = Routine.model_validate(candidate)

    except ValidationError as e:
        return {"error": f"routine failed schema validation: {e}"}

    result = validated.model_dump(mode="json")
    if normalized_skin_type in rules["skin_type_notes"]:
        result["skin_type_note"] = rules["skin_type_notes"][normalized_skin_type]
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            get_routine_template("oily", ["acne", "hyperpigmentation"]), indent=2
        )
    )
