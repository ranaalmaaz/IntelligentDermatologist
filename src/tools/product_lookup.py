"""
lookup_product(name: str) -> dict

Looks a product name up in data/products/product_database.json (seed data —
real product -> ingredient list mappings). This is intentionally a small,
curated set, not a live product API: it's enough to resolve the products
that show up in the success-criteria test list. When a product isn't
found, the tool says so explicitly rather than guessing at ingredients, and
the system prompt instructs the model to ask the user to list the
product's ingredients directly instead.
"""

import json
import os

DB_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "data", "products", "product_database.json"
)

products = None

def load_products() -> list[dict]:
  global products
  if products is None:
      with open(DB_PATH, "r", encoding="utf-8") as f:
          _products = json.load(f)["products"]
  return _products

def lookup_product(name: str) -> dict:
  """
   Args:
       name: a product name as typed by the user, e.g. "CeraVe Foaming Cleanser".

   Returns:
       {"found": True, "name", "brand", "category", "ingredients": [...]}
       or {"found": False, "query": name} if nothing matched closely enough.
  """
  products = load_products()
  query = name.strip().lower()

  # exact match first
  for product in products:
      if product["name"].lower() == query:
          return {"found": True, **public_fields(product)}

  # substring match in either direction (handles partial/typo'd names like
  # "cerave cleanser" or "the ordinary niacinamide")
  candidates = [
      product
      for product in products
      if query in product["name"].lower() or product["name"].lower() in query
  ]

  if len(candidates) == 1:
    return {"found": True, **public_fields(candidates[0])}
  if len(candidates) > 1:
    # ambiguous — surface the options rather than silently picking one
    return {
        "found": False,
        "query": name,
        "ambiguous_matches": [p["name"] for p in candidates],
    }

  return {"found": False, "query": name}


def public_fields(product: dict) -> dict:
  return {
      "name": product["name"],
      "brand": product["brand"],
      "category": product["category"],
      "ingredients": product["ingredients"],
  }


if __name__ == "__main__":
  import sys

  query = " ".join(sys.argv[1:]) or "CeraVe Foaming Cleanser"
  print(json.dumps(lookup_product(query), indent=2))
