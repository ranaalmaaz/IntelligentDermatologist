"""
Structured-output schema for get_routine_template.

A Routine is only useful downstream (rendering, storage) if it actually
conforms to real skincare-routine shape: ordered steps, one step per product
category per AM/PM block, and steps that appear in the canonical
cleanser -> toner -> exfoliant -> serum -> moisturizer -> sunscreen order.
Enforcing that here means a malformed tool result fails loudly (and can be
retried by the model) instead of reaching the UI silently broken.
"""

from enum import Enum
from pydantic import BaseModel, field_validator, model_validator


class ProductCategory(str, Enum):
    CLEANSER = "cleanser"
    TONER = "toner"
    EXFOLIANT = "exfoliant"
    SERUM = "serum"
    MOISTURIZER = "moisturizer"
    SUNSCREEN = "sunscreen"


# Canonical application order. Anything not listed here is out of scope for
# a routine step and should not be produced by the tool.
CANONICAL_ORDER = [
    ProductCategory.CLEANSER,
    ProductCategory.TONER,
    ProductCategory.EXFOLIANT,
    ProductCategory.SERUM,
    ProductCategory.MOISTURIZER,
    ProductCategory.SUNSCREEN,
]

ORDER_INDEX = {cat: i for i, cat in enumerate(CANONICAL_ORDER)}


class RoutineStep(BaseModel):
    order: int
    category: ProductCategory
    note: str | None


class RoutineBlock(BaseModel):
    """One AM or PM block of a routine"""

    steps: list[RoutineStep]

    @field_validator("steps")
    @classmethod
    def no_duplicate_categories(cls, steps: list[RoutineStep]) -> list[RoutineStep]:
        categories = [step.category for step in steps]
        if len(categories) != len(set(categories)):
            dupes = {c for c in categories if categories.count(c) > 1}
            raise ValueError(f"duplicate product category in routine block: {dupes}")

        return steps

    @field_validator("steps")
    @classmethod
    def steps_in_canonical_order(cls, steps: list[RoutineStep]) -> list[RoutineStep]:
        ordered = sorted(steps, key=lambda s: s.order)
        positions = [ORDER_INDEX[s.category] for s in ordered]
        if positions != sorted(positions):
            raise ValueError(
                "steps are not in canonical skincare order "
                "(cleanser -> toner -> exfoliant -> serum -> moisturizer -> sunscreen)"
            )
        return steps

    @field_validator("steps")
    @classmethod
    def order_values_are_sequential(cls, steps: list[RoutineStep]) -> list[RoutineStep]:
        expected = list(range(1, len(steps) + 1))
        actual = sorted(s.order for s in steps)
        if actual != expected:
            raise ValueError(
                f"step 'order' values must be sequential starting at 1, got {actual}"
            )
        return steps


class Routine(BaseModel):
    skin_type: str
    concerns: list[str]
    am: list[RoutineStep]
    pm: list[RoutineStep]

    @model_validator(mode="after")
    def validate_blocks(self) -> "Routine":
        # Re-run the RoutineBlock validators against am/pm individually so
        # duplicate/order errors are reported per block, not just "invalid".
        RoutineBlock(steps=self.am)
        RoutineBlock(steps=self.pm)
        return self

    @field_validator("pm")
    @classmethod
    def no_sunscreen_in_pm(cls, steps: list[RoutineStep]) -> list[RoutineStep]:
        if any(s.category == ProductCategory.SUNSCREEN for s in steps):
            raise ValueError("sunscreen must not appear in the PM routine")
        return steps
