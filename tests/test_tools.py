"""
Unit tests for src/tools/*.py — pure Python logic, no Gemini API calls, no
network. These should run fast and always (unlike the live-API tests),
since they're what actually verifies the conflict/routine/lookup logic is
correct before it's ever wired to a model.
"""

from src.tools.ingredient_conflict import check_ingredient_conflict
from src.tools.product_lookup import lookup_product
from src.tools.routine_builder import get_routine_template


# ---------------------------------------------------------------------------
# check_ingredient_conflict
# ---------------------------------------------------------------------------

def test_known_pairwise_interaction_is_flagged():
    result = check_ingredient_conflict(["Retinol", "Vitamin C"])
    assert result["safe"] is False
    assert any(
        set(c["ingredients"]) == {"Retinol", "L-Ascorbic Acid"} or
        "Retinol" in c["ingredients"]
        for c in result["conflicts"]
    )


def test_pairwise_interaction_matches_via_alias():
    # "Vitamin C" is an alias for L-Ascorbic Acid in the knowledge base —
    # the resolver must catch this, not just exact ingredient names.
    result = check_ingredient_conflict(["Retinol", "Vitamin C"])
    assert result["conflicts"], "expected retinol x vitamin C to resolve via alias and flag"


def test_reverse_direction_interaction_is_caught():
    # The source JSON only lists retinol -> vitamin C, not the reverse.
    # Conflict checking should still catch it queried in the other order.
    result = check_ingredient_conflict(["L-Ascorbic Acid", "Retinol"])
    assert result["safe"] is False


def test_two_exfoliants_triggers_category_rule():
    result = check_ingredient_conflict(["Glycolic Acid", "Salicylic Acid"])
    assert result["safe"] is False
    rule_hits = [c for c in result["conflicts"] if c["source"] == "category_rule"]
    assert rule_hits, "expected the multiple_exfoliants category rule to fire"
    assert rule_hits[0]["severity"] in {"low", "moderate", "high"}


def test_two_retinoids_triggers_high_severity_category_rule():
    result = check_ingredient_conflict(["Retinol", "Adapalene"])
    rule_hits = [c for c in result["conflicts"] if c["source"] == "category_rule"]
    assert any(c["severity"] == "high" for c in rule_hits)


def test_safe_combination_reports_no_conflicts():
    result = check_ingredient_conflict(["Hyaluronic Acid", "Ceramide NP", "Panthenol"])
    assert result["safe"] is True
    assert result["conflicts"] == []


def test_unresolved_ingredient_is_reported_not_dropped_silently():
    result = check_ingredient_conflict(["Retinol", "Definitely Not A Real Ingredient"])
    assert "Definitely Not A Real Ingredient" in result["unresolved_ingredients"]


def test_safe_flag_is_internally_consistent():
    result = check_ingredient_conflict(["Retinol", "Vitamin C", "Glycolic Acid"])
    assert result["safe"] == (len(result["conflicts"]) == 0)


# ---------------------------------------------------------------------------
# get_routine_template
# ---------------------------------------------------------------------------

def test_base_routine_has_expected_am_pm_shape():
    routine = get_routine_template("oily", [])
    am_categories = {s["category"] for s in routine["am"]}
    pm_categories = {s["category"] for s in routine["pm"]}
    assert {"cleanser", "moisturizer", "sunscreen"} <= am_categories
    assert {"cleanser", "moisturizer"} <= pm_categories
    assert "sunscreen" not in pm_categories


def test_concern_adds_matching_step():
    routine = get_routine_template("oily", ["acne"])
    pm_categories = {s["category"] for s in routine["pm"]}
    assert "exfoliant" in pm_categories


def test_routine_steps_are_ordered_sequentially():
    routine = get_routine_template("dry", ["aging", "hyperpigmentation"])
    for block in (routine["am"], routine["pm"]):
        orders = [s["order"] for s in block]
        assert orders == list(range(1, len(block) + 1))


def test_routine_includes_skin_type_note():
    routine = get_routine_template("sensitive", [])
    assert "skin_type_note" in routine


def test_unrecognized_concern_does_not_error():
    # Should just skip the concern's serum step rather than raising.
    routine = get_routine_template("normal", ["not_a_real_concern"])
    assert "error" not in routine


# ---------------------------------------------------------------------------
# lookup_product
# ---------------------------------------------------------------------------

def test_exact_product_match_returns_ingredients():
    result = lookup_product("CeraVe Foaming Facial Cleanser")
    assert result["found"] is True
    assert "Niacinamide" in result["ingredients"]


def test_partial_product_match_resolves_when_unambiguous():
    result = lookup_product("cerave foaming")
    assert result["found"] is True
    assert result["name"] == "CeraVe Foaming Facial Cleanser"


def test_unknown_product_reports_not_found():
    result = lookup_product("Some Random Brand Nobody Has Heard Of Serum")
    assert result["found"] is False


def test_ambiguous_query_surfaces_candidates_instead_of_guessing():
    result = lookup_product("cerave")
    assert result["found"] is False
    assert len(result.get("ambiguous_matches", [])) > 1