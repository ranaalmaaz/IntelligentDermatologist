"""
check_ingredient_conflict(ingredients: list[str]) -> dict

Two independent sources of conflicts, because the knowledge base alone only
covers one of them:

1. Named pairwise interactions — read directly from each ingredient's
   `interactions` field in ingredients_knowledge_base.json (e.g. retinol's
   entry lists vitamin C, AHAs/BHAs, benzoyl peroxide). This data is
   one-directional in the source JSON (see README known limitations), so
   lookup checks both directions of every pair.

2. Category-stacking rules — conflicts that are true but aren't spelled
   out as a specific pairwise `interactions` entry, e.g. "two exfoliating
   acids in the same routine" or "two retinoids at once." These are a
   small explicit rule table below, not inferred from the KB text.

Ingredient names are resolved case-insensitively against both `name` and
`aliases` in the knowledge base. Anything that can't be resolved is
reported in `unresolved_ingredients` rather than silently dropped or
guessed about.
"""

import json
import os
import re
from itertools import combinations

KB_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "data", "ingredients", "ingredients_knowledge_base.json"
)

# Category-stacking rules: (predicate over a category string) -> rule info.
# A rule fires when 2+ of the *resolved* ingredients match the same
# predicate. Kept separate from the KB because these are heuristics about
# ingredient *classes*, not one specific documented pair.
CATEGORY_RULES = [
    {
        "id": "multiple_exfoliants",
        "matches": lambda category: category.lower().startswith("exfoliant") or "exfoliant" in category.lower(),
        "severity": "moderate",
        "reason": (
            "Using multiple exfoliating acids (AHA/BHA/PHA) in the same routine "
            "compounds irritation risk and over-exfoliation; alternate nights or "
            "pick one primary exfoliant instead of layering several daily."
        ),
    },
    {
        "id": "multiple_retinoids",
        "matches": lambda category: category.lower().startswith("retinoid"),
        "severity": "high",
        "reason": (
            "Using more than one retinoid (e.g. retinol plus a prescription "
            "retinoid/adapalene) at the same time significantly increases "
            "irritation risk without added benefit; use only one retinoid."
        ),
    },
    {
        "id": "multiple_vitamin_c_forms",
        "matches": lambda category: category.lower() == "antioxidant / brightening",
        "severity": "low",
        "reason": (
            "Layering multiple vitamin C derivatives is usually redundant rather "
            "than harmful, but simplifying to one form is easier to dose and "
            "less likely to destabilize the others."
        ),
    },
]

BENIGN_PHRASES = (
    "safe to combine",
    "considered safe",
    "complementary combination",
    "considered complementary",
    "commonly combined",
    "commonly paired",
    "frequently paired",
    "layers well",
    "no known negative interaction",
    "specifically to",  # "...paired specifically to offset/support/soothe..."
    "specifically because",  # "...combined specifically because..."
    "barrier-supportive",
    "synergistic",
    "synergistically",
    "photostabiliz",
    "well documented",
    "well-documented",
    "often prescribed together",
    "stable when combined",
)

def load_kb() -> list[dict]:
   with open(KB_PATH, "r", encoding="utf-8") as f:
     return json.load(f)["ingredients"]

def build_lookup(kb: list[dict]) -> dict:
   """Maps every lowercased name/alias -> the ingredient dict."""
   lookup = {}
   for ingredient in kb:
      lookup[ingredient["name"].lower()] = ingredient
      for alias in ingredient.get("aliases", []):
         lookup[alias.lower()] = ingredient
   return lookup

def resolve(ingredient_names: list[str], lookup: dict) -> tuple[list[dict], list[str]]:
   """Returns (resolved ingredients, unresolved names)."""
   resolved, unresolved = [], []
   seen_ids = set()
   
   for raw_name in ingredient_names:
       match = lookup.get(raw_name.lower())
       if match is None:
          unresolved.append(raw_name)
       elif match["id"] not in seen_ids:
         resolved.append(match)
         seen_ids.add(match["id"])

   return (resolved, unresolved)


def word_match(term: str, text: str) -> bool:
    """Whole-word (not substring) match, so a short alias like 'HA' doesn't
    accidentally match inside an unrelated word like 'AHAs'."""
    return re.search(rf"\b{re.escape(term)}\b", text) is not None


def interaction_mentions(interaction_with: str, ingredient: dict) -> bool:
    """
    The `with` field on an interaction is free text, e.g.
    "Vitamin C (L-ascorbic acid)" or "AHAs/BHAs (glycolic, salicylic acid)"
    — not always an exact name/alias match. Treat it as a match if the
    ingredient's full name/alias appears as a whole phrase in that text
    (word-boundary matching — a short alias like "HA" must not match inside
    "AHAs"), or if a generic acid-class term ("AHA"/"BHA"/"retinoid") in the
    interaction text matches the ingredient's own category.
    """
    interaction_lower = interaction_with.lower()
    candidates = [ingredient["name"].lower()] + [a.lower() for a in ingredient.get("aliases", []) if len(a) >= 3]
    for candidate in candidates:
        if word_match(candidate, interaction_lower):
            return True

    category_lower = ingredient["category"].lower()
    if re.search(r"\baha", interaction_lower) and "aha" in category_lower:
        return True
    if re.search(r"\bbha", interaction_lower) and "bha" in category_lower:
        return True
    if "retinoid" in interaction_lower and "retinoid" in category_lower:
        return True
    return False


def is_benign(note: str) -> bool:
    lowered = note.lower()
    return any(phrase in lowered for phrase in BENIGN_PHRASES)

def infer_severity(note: str) -> str:
    lowered = note.lower()
    if "avoid" in lowered or "pregnan" in lowered:
        return "high"
    if "irritat" in lowered or "dryness" in lowered or "compound" in lowered:
        return "moderate"
    return "low"


def pairwise_kb_conflicts(resolved: list[dict]) -> list[dict]:
    conflicts = []
    for a, b in combinations(resolved, 2):
        for interaction in a.get("interactions", []):
            if is_benign(interaction["note"]):
                continue
            if interaction_mentions(interaction["with"], b):
                conflicts.append(
                    {
                        "ingredients": [a["name"], b["name"]],
                        "severity": infer_severity(interaction["note"]),
                        "reason": interaction["note"],
                        "source": "knowledge_base_interaction",
                    }
                )
        # check the reverse direction too — the source data is one-directional
        for interaction in b.get("interactions", []):
            if is_benign(interaction["note"]):
                continue
            if interaction_mentions(interaction["with"], a):
                conflicts.append(
                    {
                        "ingredients": [b["name"], a["name"]],
                        "severity": infer_severity(interaction["note"]),
                        "reason": interaction["note"],
                        "source": "knowledge_base_interaction",
                    }
                )
    return conflicts


def category_rule_conflicts(resolved: list[dict]) -> list[dict]:
 conflicts = []
 for rule in CATEGORY_RULES:
     matching = [ing for ing in resolved if rule["matches"](ing["category"])]
     if len(matching) >= 2:
         conflicts.append(
             {
                 "ingredients": [ing["name"] for ing in matching],
                 "severity": rule["severity"],
                 "reason": rule["reason"],
                 "source": "category_rule",
             }
         )
 return conflicts

def dedupe(conflicts: list[dict]) -> list[dict]:
    seen = set()
    deduped = []
    for c in conflicts:
        key = (tuple(sorted(c["ingredients"])), c["source"])
        if key not in seen:
            seen.add(key)
            deduped.append(c)
    return deduped


def check_ingredient_conflict(ingredients: list[str]) -> dict:
    """
    Args:
        ingredients: raw ingredient names as typed/uploaded by the user.

    Returns:
        {
          "conflicts": [{"ingredients": [...], "severity": ..., "reason": ..., "source": ...}, ...],
          "unresolved_ingredients": [names not found in the knowledge base],
          "safe": bool  (True iff conflicts is empty)
        }
    """
    kb = load_kb()
    lookup = build_lookup(kb)
    resolved, unresolved = resolve(ingredients, lookup)

    conflicts = dedupe(pairwise_kb_conflicts(resolved) + category_rule_conflicts(resolved))

    return {
        "conflicts": conflicts,
        "unresolved_ingredients": unresolved,
        "safe": len(conflicts) == 0,
    }


if __name__ == "__main__":
    import sys

    names = sys.argv[1:] or ["Retinol", "L-Ascorbic Acid", "Glycolic Acid", "Salicylic Acid"]
    result = check_ingredient_conflict(names)
    print(json.dumps(result, indent=2))

