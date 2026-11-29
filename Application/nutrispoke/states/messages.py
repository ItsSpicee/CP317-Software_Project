"""Shared presentation of planner availability errors."""


MODEL_UNAVAILABLE_TITLE = "Model temporarily unavailable"


MODEL_UNAVAILABLE_BODY = (
    "The grocery model is under high demand right now. "
    "This usually clears quickly - wait a moment, then try again."
)


def _is_model_unavailable(message: str) -> bool:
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
