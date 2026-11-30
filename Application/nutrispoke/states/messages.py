"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      messages.py
Purpose:     Shared presentation of planner availability errors.

Description:
    Provides application state and event handling for the responsibilities
    described above.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

MODEL_UNAVAILABLE_TITLE = "Model temporarily unavailable"


MODEL_UNAVAILABLE_BODY = (
    "The grocery model is under high demand right now. "
    "This usually clears quickly - wait a moment, then try again."
)


def _is_model_unavailable(message: str) -> bool:
    """Detect service-capacity or availability errors in a message.

    Args:
        message: Error text to inspect or display.

    Returns:
        True if the text indicates a temporarily unavailable model.
    """
    lower = message.lower()
    return any(
        token in lower
        for token in (
            "503",
            "unavailable",
            "high demand",
            "resource_exhausted",
            "overloaded",
            "try again later",
        )
    )
