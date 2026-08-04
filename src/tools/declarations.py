"""
Gemini function-calling schema declarations for the three Phase 3 tools.

These describe the *interface* the model sees — names, descriptions, and
argument schemas — separately from the actual Python implementations in
ingredient_conflict.py / routine_builder.py / product_lookup.py. Keeping
them separate means the implementations stay testable as plain functions
(see tests/test_tools.py) with zero dependency on the google-genai package.
"""

from google.genai import types

"""
Gemini function-calling schema declarations for the three Phase 3 tools.

These describe the *interface* the model sees — names, descriptions, and
argument schemas — separately from the actual Python implementations in
ingredient_conflict.py / routine_builder.py / product_lookup.py. Keeping
them separate means the implementations stay testable as plain functions
(see tests/test_tools.py) with zero dependency on the google-genai package.
"""

from google.genai import types

CHECK_INGREDIENT_CONFLICT = types.FunctionDeclaration(
    name="check_ingredient_conflict",
    description=(
        "Checks a list of skincare ingredient or active names for real conflicts: "
        "documented pairwise interactions (e.g. retinol + vitamin C) and "
        "category-stacking problems (e.g. using two exfoliating acids, or two "
        "retinoids, in the same routine). Call this whenever the user lists or "
        "uploads their current products/ingredients, before saying anything about "
        "whether their routine is safe."
    ),
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "ingredients": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(type=types.Type.STRING),
                description="Ingredient or active names as the user wrote them, e.g. "
                "['Retinol', 'Vitamin C', 'Glycolic Acid'].",
            ),
        },
        required=["ingredients"],
    ),
)

GET_ROUTINE_TEMPLATE = types.FunctionDeclaration(
    name="get_routine_template",
    description=(
        "Builds a structured AM/PM skincare routine (ordered steps by product "
        "category) for a given skin type and list of concerns. Call this once you "
        "have the user's skin type and concerns AND they've asked for a routine, "
        "instead of writing routine steps out in prose."
    ),
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "skin_type": types.Schema(
                type=types.Type.STRING,
                enum=["oily", "dry", "combination", "sensitive", "normal"],
                description="The user's skin type.",
            ),
            "concerns": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(
                    type=types.Type.STRING,
                    enum=[
                        "acne",
                        "hyperpigmentation",
                        "aging",
                        "dryness",
                        "redness",
                        "large_pores",
                    ],
                ),
                description="The user's main skin concerns.",
            ),
        },
        required=["skin_type", "concerns"],
    ),
)

LOOKUP_PRODUCT = types.FunctionDeclaration(
    name="lookup_product",
    description=(
        "Looks up a named skincare product to get its ingredient list. Call this "
        "whenever the user names a specific product, before reasoning about its "
        "ingredients or passing them to check_ingredient_conflict."
    ),
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "name": types.Schema(
                type=types.Type.STRING,
                description="The product name as the user typed it, e.g. 'CeraVe Foaming Cleanser'.",
            ),
        },
        required=["name"],
    ),
)

TOOLS = types.Tool(
    function_declarations=[
        CHECK_INGREDIENT_CONFLICT,
        GET_ROUTINE_TEMPLATE,
        LOOKUP_PRODUCT,
    ]
)