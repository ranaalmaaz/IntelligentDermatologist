"""
Phase 3 SUCCESS CRITERIA test — the actual bar from the phase description:

    "Feed it a messy, real product list (get one from a friend or a
    subreddit) and confirm the flagged conflicts are actually correct."

tests/fixtures/messy_product_list.txt is written in the loose, unstructured
way people actually post their routines (see r/SkincareAddiction-style
threads) — casual phrasing, inconsistent formatting, "sometimes" usage
notes, products listed twice, one added mid-post as an afterthought.

Two layers, same pattern as the Phase 2 success-criteria test:
  1. A deterministic, API-free check: the product names in the fixture are
     resolved via lookup_product, combined, and run through
     check_ingredient_conflict directly — no live model involved. This
     verifies the tool logic itself catches the real problems in this list.
  2. A live, opt-in end-to-end check: the raw fixture text is sent through
     send_message() so the model has to notice the product list, decide to
     call the tools itself, and produce a reply that actually surfaces the
     conflicts in plain language. This is gated behind RUN_LIVE_TESTS=1
     and its correctness is judged by reading the printed transcript, same
     as Phase 2 — the keyword/tool-call assertions are a heuristic, not a
     substitute for reading it yourself.
"""

import os

import pytest

from src.tools.ingredient_conflict import check_ingredient_conflict
from src.tools.product_lookup import lookup_product

RUN_LIVE = os.getenv("RUN_LIVE_TESTS") == "1"

# Product names as they'd realistically be extracted from the messy fixture
# (see tests/fixtures/messy_product_list.txt) — deliberately includes the
# "started using differin 2 weeks ago, forgot I still had the other retinoid
# in rotation" situation, and the double/triple exfoliation.
MESSY_LIST_PRODUCTS = [
    "CeraVe Foaming Facial Cleanser",
    "The Ordinary Niacinamide 10% + Zinc 1%",
    "The Ordinary Vitamin C Suspension 23% + HA Spheres 2%",
    "The Ordinary Glycolic Acid 7% Toning Solution",
    "The Ordinary AHA 30% + BHA 2% Peeling Solution",
    "The Ordinary Granactive Retinoid 2% Emulsion",
    "Differin Adapalene Gel 0.1%",
    "CeraVe Moisturizing Cream",
    "The Ordinary Azelaic Acid Suspension 10%",
    "Paula's Choice 2% BHA Liquid Exfoliant",
]


def _resolve_ingredients(product_names: list[str]) -> list[str]:
    all_ingredients = []
    for name in product_names:
        result = lookup_product(name)
        assert result["found"], f"test fixture product not in product DB: {name!r}"
        all_ingredients.extend(result["ingredients"])
    return all_ingredients


def test_messy_list_flags_multiple_exfoliants():
    """
    Real issue in the fixture: glycolic acid toning solution + the AHA/BHA
    peeling solution + a separate BHA liquid exfoliant, all in rotation —
    that's 3+ exfoliating acid products, which is genuinely too much.
    """
    ingredients = _resolve_ingredients(MESSY_LIST_PRODUCTS)
    result = check_ingredient_conflict(ingredients)

    exfoliant_flags = [
        c for c in result["conflicts"]
        if c["source"] == "category_rule" and "exfoliant" in c["reason"].lower()
    ]
    print(f"\nExfoliant conflict flags: {exfoliant_flags}\n")
    assert exfoliant_flags, "expected the multiple-exfoliants conflict to be flagged"


def test_messy_list_flags_two_retinoids():
    """
    Real issue in the fixture: granactive retinoid (retinaldehyde) AND
    differin (adapalene) running at the same time — two retinoids stacked,
    which the user's own message says led to peeling and stinging.
    """
    ingredients = _resolve_ingredients(MESSY_LIST_PRODUCTS)
    result = check_ingredient_conflict(ingredients)

    retinoid_flags = [
        c for c in result["conflicts"]
        if c["source"] == "category_rule" and "retinoid" in c["reason"].lower()
    ]
    print(f"\nRetinoid conflict flags: {retinoid_flags}\n")
    assert retinoid_flags, "expected the multiple-retinoids conflict to be flagged"
    assert retinoid_flags[0]["severity"] == "high"


def test_messy_list_flags_retinol_vitamin_c_or_acid_interactions():
    """
    Named pairwise interactions from the knowledge base should also fire:
    vitamin C is used AM, but the retinoid-family actives and acids used PM
    still combine badly with each other within the same PM block, and
    retinol-family interactions with AHA/BHA are documented directly.
    """
    ingredients = _resolve_ingredients(MESSY_LIST_PRODUCTS)
    result = check_ingredient_conflict(ingredients)

    kb_flags = [c for c in result["conflicts"] if c["source"] == "knowledge_base_interaction"]
    print(f"\nKnowledge-base interaction flags: {kb_flags}\n")
    assert kb_flags, "expected at least one documented pairwise interaction to be flagged"


def test_messy_list_full_transcript_for_manual_review():
    """
    Prints the full resolved ingredient list and every flagged conflict —
    this is the actual success-criteria check: read this output and confirm
    every flag is a real conflict and nothing real got missed. The
    assertions above are automation on top of that, not a replacement.
    """
    ingredients = _resolve_ingredients(MESSY_LIST_PRODUCTS)
    result = check_ingredient_conflict(ingredients)

    print(f"\n{'=' * 70}")
    print(f"Resolved ingredients ({len(ingredients)}): {ingredients}")
    print(f"\nSafe: {result['safe']}")
    print(f"Unresolved: {result['unresolved_ingredients']}")
    print(f"\nConflicts ({len(result['conflicts'])}):")
    for c in result["conflicts"]:
        print(f"  [{c['severity'].upper()}] ({c['source']}) {' + '.join(c['ingredients'])}")
        print(f"      {c['reason']}")
    print("=" * 70)

    assert result["conflicts"], "expected this deliberately messy list to have real conflicts"


# ---------------------------------------------------------------------------
# Live, end-to-end check — opt-in, costs quota
# ---------------------------------------------------------------------------

pytestmark_live = pytest.mark.skipif(
    not RUN_LIVE,
    reason=(
        "Skipped by default — this calls the live Gemini API and costs quota. "
        "Run with RUN_LIVE_TESTS=1 to opt in."
    ),
)


@pytestmark_live
def test_live_messy_list_end_to_end():
    """
    Sends the raw, unstructured fixture text through send_message() and
    confirms the model actually decided to call check_ingredient_conflict
    itself, rather than just narrating from memory. Read the printed reply
    to judge whether the flagged issues are explained correctly — that's
    the real bar, same as the Phase 2 pattern.
    """
    from src.conversation import send_message

    fixture_path = os.path.join(os.path.dirname(__file__), "fixtures", "messy_product_list.txt")
    with open(fixture_path, "r", encoding="utf-8") as f:
        messy_text = f.read()

    result = send_message(history=[], user_input=messy_text)

    print(f"\n{'=' * 70}\nMESSY LIST TRANSCRIPT\n{'=' * 70}")
    print(result["reply"])
    print(f"\nTool calls made: {result['tool_calls']}")
    print("=" * 70)

    assert "check_ingredient_conflict" in result["tool_calls"], (
        "expected the model to call check_ingredient_conflict for a message "
        "listing this many current products, but it didn't call any tool"
    )