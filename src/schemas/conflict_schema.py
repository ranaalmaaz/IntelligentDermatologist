"""
Structured-output schema for check_ingredient_conflict.

Kept intentionally simple: a conflict is a named pair (or group) of
ingredients, a severity, a human-readable reason, and where the finding
came from (a specific knowledge-base interaction entry, or a category-level
heuristic rule) so the UI and the model can both be honest about how
confident the flag is.
"""

from enum import Enum

from pydantic import BaseModel, field_validator


class Severity(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class ConflictSource(str, Enum):
    KNOWLEDGE_BASE_INTERACTION = "knowledge_base_interaction"
    CATEGORY_RULE = "category_rule"


class ConflictFlag(BaseModel):
    ingredients: list[str]
    severity: Severity
    reason: str
    source: ConflictSource

    @field_validator("ingredients")
    @classmethod
    def at_least_two_ingredients(cls, ingredients: list[str]) -> list[str]:
        if len(ingredients) < 2:
            raise ValueError("a conflict must name at least two ingredients")
        return ingredients


class ConflictCheckResult(BaseModel):
    conflicts: list[ConflictFlag]
    unresolved_ingredients: list[str] = []
    safe: bool

    @field_validator("safe")
    @classmethod
    def safe_matches_conflicts(cls, safe: bool, info) -> bool:
        conflicts = info.data.get("conflicts", [])
        expected = len(conflicts) == 0
        if safe != expected:
            raise ValueError(
                f"'safe' ({safe}) is inconsistent with {len(conflicts)} conflict(s) found"
            )
        return safe
