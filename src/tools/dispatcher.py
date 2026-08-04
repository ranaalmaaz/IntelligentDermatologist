"""
Executes a model-issued function_call against the real Python tool
implementations and wraps the result as a function_response Part for the
next turn of the conversation loop.

Centralizing this here (rather than inline in conversation.py) keeps the
name -> callable mapping in one place and gives every tool call the same
error handling: unknown tool names and exceptions inside a tool both come
back as a structured {"error": ...} response instead of crashing the whole
conversation turn, so the model can see the failure and adjust.
"""

from google.genai import types

from src.tools.ingredient_conflict import check_ingredient_conflict
from src.tools.product_lookup import lookup_product
from src.tools.routine_builder import get_routine_template

REGISTRY = {
    "check_ingredient_conflict": check_ingredient_conflict,
    "get_routine_template": get_routine_template,
    "lookup_product": lookup_product,
}


def execute_function_call(function_call: types.FunctionCall) -> types.Part:
    """
    Args:
        function_call: a types.FunctionCall from response.function_calls,
            with .name and .args (already a dict of kwargs).

    Returns:
        A types.Part built with Part.from_function_response, ready to be
        sent back to the model as the next turn's content.
    """
    name = function_call.name
    args = function_call.args or {}

    handler = REGISTRY.get(name)
    if handler is None:
        result = {"error": f"unknown tool '{name}'"}
    else:
        try:
            result = handler(**args)
        except Exception as e:  # noqa: BLE001 — deliberately broad: any tool
            # failure should become a function_response the model can react
            # to, not an unhandled exception that kills the conversation turn.
            result = {"error": f"{type(e).__name__}: {e}"}

    return types.Part.from_function_response(name=name, response=result)