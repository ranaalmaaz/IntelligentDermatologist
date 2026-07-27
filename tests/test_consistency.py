"""
Phase 2 SUCCESS CRITERIA test — the actual bar from the phase description:

    "Ask 10 ingredient-interaction questions you know the answer to. Bot
    should be correct on all of them, and should cite what it retrieved."


    "Correct" is checked two ways, and neither is a full substitute for
    you actually reading the replies:
      1. An automated keyword heuristic (fast, catches obvious drift/regressions)
      2. A printed transcript for manual eyeballing (the real check — this
         is what the phase description actually asks you to do: read 10
         answers you already know the truth of, and judge them yourself)

Run it explicitly with:
    RUN_LIVE_TESTS=1 pytest tests/test_success_criteria.py -v -s

(-s shows the printed transcript; without it pytest hides print() output
even on a pass.)
"""

import os

import pytest

from src.conversation import send_message

RUN_LIVE = os.getenv("RUN_LIVE_TESTS") == "1"

pytestmark = pytest.mark.skipif(
    not RUN_LIVE,
    reason=(
        "Skipped by default — this calls the live Gemini API and costs quota. "
        "Run with RUN_LIVE_TESTS=1 to opt in."
    ),
)

# Each entry: (question, expected_ingredient_id, [keywords where ANY match = pass])
#
# expected_ingredient_id must appear among the sources returned — this is
# the "cites what it retrieved" half of the success criteria.
#
# keywords are a loose, human-written heuristic for "did the answer contain
# the actual known fact" — not a rigorous check. Keep these to short,
# distinctive words/phrases you'd expect in a correct answer regardless of
# exact phrasing. Update this list as you correct/expand the knowledge base.
SUCCESS_CRITERIA_QUESTIONS = [
    (
        "Can I use retinol with vitamin C?",
        "retinol",
        ["irritation", "separate", "morning", "night", "stability"],
    ),
    (
        "Is it safe to combine niacinamide and vitamin C?",
        "niacinamide",
        ["outdated", "minor", "commonly combined", "flushing"],
    ),
    (
        "Can I use benzoyl peroxide with tretinoin?",
        "benzoyl-peroxide",
        ["oxidize", "deactivate", "separate times", "adapalene"],
    ),
    (
        "Does salicylic acid interact badly with retinol?",
        "salicylic-acid",
        ["dryness", "irritation", "alternate"],
    ),
    (
        "Can I layer vitamin C serum with ferulic acid?",
        "ferulic-acid",
        ["stabiliz", "photoprotective", "combined"],
    ),
    (
        "Is azelaic acid safe to use alongside other actives?",
        "azelaic-acid",
        ["layers well", "lower irritation", "bridge"],
    ),
    (
        "Can hydroquinone be combined with retinoids?",
        "hydroquinone",
        ["kligman", "penetration", "medical supervision", "prescribed together"],
    ),
    (
        "Does copper peptide interact with vitamin C?",
        "copper-peptides",
        ["neutraliz", "separate", "different time"],
    ),
    (
        "Can I use glycolic acid and retinol in the same routine?",
        "glycolic-acid",
        ["irritation", "alternate", "compound"],
    ),
    (
        "Is tranexamic acid safe to use with niacinamide?",
        "tranexamic-acid",
        ["complementary", "melasma", "combined"],
    ),
]


@pytest.mark.parametrize("question,expected_ingredient_id,keywords", SUCCESS_CRITERIA_QUESTIONS)
def test_bot_answers_correctly_and_cites_sources(question, expected_ingredient_id, keywords):
    # Fresh history per question — these are independent single-turn checks,
    # not meant to test multi-turn conversation behavior.
    result = send_message(history=[], user_input=question)
    reply = result["reply"]
    sources = result["sources"]

    print(f"\n{'=' * 70}\nQ: {question}\nA: {reply}\n")
    if sources:
        print("Sources cited:")
        for s in sources:
            print(f"  [{s['score']}] {s['ingredient_name']} — {s['chunk_type']}")
    else:
        print("Sources cited: NONE")
    print("=" * 70)

    # --- Citation check: did it actually retrieve and use the right source? ---
    assert sources, f"No sources cited for: {question!r} — bot may have answered from memory."
    retrieved_ids = {s["ingredient_id"] for s in sources}
    assert expected_ingredient_id in retrieved_ids, (
        f"Expected a source from '{expected_ingredient_id}' for {question!r}, "
        f"but got sources from {retrieved_ids}"
    )

    # --- Correctness heuristic: loose keyword match, NOT a substitute for reading the transcript above ---
    reply_lower = reply.lower()
    matched = [kw for kw in keywords if kw.lower() in reply_lower]
    assert matched, (
        f"None of the expected keywords {keywords} appeared in the reply for {question!r}. "
        f"This doesn't necessarily mean the answer is wrong — read the printed transcript "
        f"above and judge for yourself; it may just mean this keyword list needs updating."
    )


def test_out_of_scope_question_is_declined_not_guessed():
    """
    The third piece of the success criteria, implicitly: the bot should
    NOT confidently answer questions with no knowledge base support.
    """
    result = send_message(history=[], user_input="What's the best sunscreen to wear on Mars?")
    reply = result["reply"]
    sources = result["sources"]

    print(f"\n{'=' * 70}\nQ: What's the best sunscreen to wear on Mars?\nA: {reply}\n{'=' * 70}")

    assert sources == [], f"Expected no sources for an out-of-scope question, got {sources}"

    decline_phrases = ["don't have", "do not have", "no reliable information", "not sure", "don't know"]
    assert any(p in reply.lower() for p in decline_phrases), (
        f"Expected the bot to decline rather than guess. Got reply: {reply!r}\n"
        "Read the transcript above — if it invented an answer instead of declining, "
        "that's a real grounding failure, not a keyword-list problem."
    )