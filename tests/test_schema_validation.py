"""
Confirms the pydantic schemas in src/schemas/ actually reject malformed
structured output, not just accept valid output. A validator nobody has
seen fail is not verified — each test below is deliberately broken in one
specific way.
"""

import pytest
from pydantic import ValidationError

from src.schemas.conflict_schema import ConflictCheckResult
from src.schemas.routine_schema import Routine


VALID_ROUTINE = {
    "skin_type": "oily",
    "concerns": ["acne"],
    "am": [
        {"order": 1, "category": "cleanser", "note": None},
        {"order": 2, "category": "moisturizer", "note": None},
        {"order": 3, "category": "sunscreen", "note": None},
    ],
    "pm": [
        {"order": 1, "category": "cleanser", "note": None},
        {"order": 2, "category": "exfoliant", "note": "start slow"},
        {"order": 3, "category": "moisturizer", "note": None},
    ],
}


def test_valid_routine_passes():
    routine = Routine.model_validate(VALID_ROUTINE)
    assert routine.am[0].category == "cleanser"


def test_duplicate_category_in_same_block_is_rejected():
    bad = {
        **VALID_ROUTINE,
        "pm": VALID_ROUTINE["pm"]
        + [{"order": 4, "category": "cleanser", "note": "duplicate"}],
    }
    with pytest.raises(ValidationError):
        Routine.model_validate(bad)


def test_out_of_order_steps_are_rejected():
    # Sunscreen (last in canonical order) placed before cleanser.
    bad = {
        **VALID_ROUTINE,
        "am": [
            {"order": 1, "category": "sunscreen", "note": None},
            {"order": 2, "category": "cleanser", "note": None},
        ],
    }
    with pytest.raises(ValidationError):
        Routine.model_validate(bad)


def test_sunscreen_in_pm_is_rejected():
    bad = {
        **VALID_ROUTINE,
        "pm": VALID_ROUTINE["pm"]
        + [{"order": 4, "category": "sunscreen", "note": None}],
    }
    with pytest.raises(ValidationError):
        Routine.model_validate(bad)


def test_non_sequential_order_values_are_rejected():
    bad = {
        **VALID_ROUTINE,
        "am": [
            {"order": 1, "category": "cleanser", "note": None},
            {"order": 3, "category": "moisturizer", "note": None},  # skips 2
        ],
    }
    with pytest.raises(ValidationError):
        Routine.model_validate(bad)


def test_unknown_category_is_rejected():
    bad = {
        **VALID_ROUTINE,
        "am": [
            {"order": 1, "category": "essence", "note": None},  # not a known category
        ],
    }
    with pytest.raises(ValidationError):
        Routine.model_validate(bad)


VALID_CONFLICT_RESULT = {
    "conflicts": [
        {
            "ingredients": ["Retinol", "L-Ascorbic Acid"],
            "severity": "moderate",
            "reason": "test reason",
            "source": "knowledge_base_interaction",
        }
    ],
    "unresolved_ingredients": [],
    "safe": False,
}


def test_valid_conflict_result_passes():
    result = ConflictCheckResult.model_validate(VALID_CONFLICT_RESULT)
    assert result.safe is False


def test_safe_true_with_conflicts_present_is_rejected():
    bad = {**VALID_CONFLICT_RESULT, "safe": True}
    with pytest.raises(ValidationError):
        ConflictCheckResult.model_validate(bad)


def test_conflict_with_single_ingredient_is_rejected():
    bad = {
        "conflicts": [
            {
                "ingredients": ["Retinol"],
                "severity": "low",
                "reason": "not really a pair",
                "source": "category_rule",
            }
        ],
        "unresolved_ingredients": [],
        "safe": False,
    }
    with pytest.raises(ValidationError):
        ConflictCheckResult.model_validate(bad)
