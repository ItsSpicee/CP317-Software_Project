"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      meals.py
Purpose:     Meal-generation state and reversible meal recording events.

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

import reflex as rx
from ..backend import storage

from ..backend import meal_planner as planner
from ..backend.user_history import data_session
from .messages import _is_model_unavailable


def _friendly_error(exc: Exception) -> str:
    """Translate a meal-planner exception into a displayable message.

    Args:
        exc: Exception raised by the backend operation.

    Returns:
        An actionable error message for the meal page.
    """
    message = str(exc).strip()
    if isinstance(exc, ValueError):
        return message
    lower = message.lower()

    if _is_model_unavailable(message) or "429" in lower:
        return (
            "The meal model is temporarily unavailable. "
            "Wait a moment, then try again."
        )

    if "GEMINI_API_KEY" in message or "GEMINI_MODEL" in message:
        return message

    if "positive daily calorie" in lower:
        return (
            "Set a positive calorie target in Preferences "
            "before generating meals."
        )

    if "user_data.json" in message or "user_personalization_data.json" in message:
        return "Complete Profile and Preferences before generating meals."

    if any(field in message for field in ("allergies", "diet_types", "religious_restrictions")):
        return (
            "Saved dietary restrictions look invalid. "
            "Re-save Preferences, then try again."
        )

    if "browser session" in lower:
        return "Your browser session could not be identified. Refresh the page and try again."

    if "timeout" in lower or "timed out" in lower:
        return "The meal request timed out. Please try again."

    if "401" in lower or "403" in lower:
        return (
            "The meal service rejected the API credentials. "
            "Check your Gemini API key."
        )

    if "404" in lower:
        return "The configured Gemini model could not be found. Check GEMINI_MODEL."

    if "gemini" in lower and ("json" in lower or "did not finish" in lower):
        return (
            "The meal service returned an incomplete response. "
            "Please try again."
        )

    return "Couldn’t complete the meal action. Check your inventory and try again."


def _format_card(meal: dict) -> dict[str, str]:
    """Format a meal's recipe and nutrient values for display.

    Args:
        meal: Meal record containing recipe and nutrition values.

    Returns:
        Meal-card fields with ingredient, instruction, and nutrient labels.
    """
    return {
        "meal_id": meal["meal_id"],
        "name": meal["name"],
        "description": meal["description"],
        "summary": f'{meal["meal_type"]} | Servings: {meal["servings"]}',
        "ingredients": "\n".join(f'{row["name"]} ({row["quantity_g"]:g} g)' for row in meal["ingredients"]),
        "instructions": "\n".join(meal["instructions"]),
        "calories": f'{meal["calories"]:g} kcal',
        **{name: f'{meal[name]:g} g' for name in ("protein", "carbs", "fat", "fiber")},
        "made": str(bool(meal.get("made"))),
    }


def _read_meal_view(session_id: str) -> dict:
    """Read meal history and suggestion data without mutating page state.

    Args:
        session_id: Data-session identifier used to select saved records.

    Returns:
        Today's history, the current suggestion, and an outdated-suggestion
        flag.
    """
    history = [{"meal_id": row["meal_id"], "name": row["name"]}
               for row in planner.get_made_meals(session_id)]
    result = None
    outdated = False
    if storage.exists(planner.suggestion_path(session_id)):
        try:
            result = planner.load_meal_suggestion(session_id)
        except ValueError:
            outdated = True
    return {"history": history, "result": result, "outdated": outdated}


class MealState(rx.State):
    meal_type: str = "Breakfast"
    cards: list[dict[str, str]] = []
    history: list[dict[str, str]] = []
    busy: bool = False
    error: str = ""
    warning: str = ""
    status: str = ""
    notes: str = ""
    _meals: list[dict] = []

    def _refresh(self):
        """Reload meal records and update the current display state."""
        session_id = data_session(self.rx_router_session.client_token or "")
        self._apply_view(_read_meal_view(session_id))

    def _apply_view(self, view: dict):
        """Update meal cards, history, notes, and stale-suggestion warnings.

        Args:
            view: Loaded meal history, suggestion, and outdated-status values.
        """
        self.history = view["history"]
        result = view["result"]
        if view["outdated"]:
            self.warning = "Generate a new meal to replace the previous suggestions."
        if result is None:
            self._meals, self.cards, self.notes = [], [], ""
            return
        self._meals = result["meals"]
        self.cards = [_format_card(meal) for meal in self._meals]
        self.notes = result["notes"]

    @rx.event
    @storage.operation
    async def load_meals(self):
        """Load meal-page data and display inventory or saved-data warnings."""
        self.error = self.warning = self.status = ""
        try:
            session_id = data_session(self.rx_router_session.client_token or "")
            view = await storage.run_in_thread(lambda: _read_meal_view(session_id))
            self._apply_view(view)
            if not planner.inventory.get_inventory(session_id=session_id):
                self.warning = "Your inventory is empty. Add groceries before generating a meal."
            if self._meals:
                self.meal_type = self._meals[0]["meal_type"]
        except (OSError, ValueError) as exc:
            self.error = _friendly_error(exc)

    @rx.event
    def choose_meal_type(self, value: str):
        """Select a supported meal type when no meal operation is running.

        Args:
            value: Meal category to select from the supported meal types.
        """
        if not self.busy and value in planner.MEAL_TYPES:
            self.meal_type = value
            self.warning = self.error = self.status = ""

    @rx.event(background=True)
    @storage.operation
    async def generate(self):
        """Generate and save one meal while updating status and stock warnings.

        Yields:
            None to publish the busy state before background work continues.
        """
        async with self:
            if self.busy:
                return
            session_id = data_session(self.rx_router_session.client_token or "")
            meal_type = self.meal_type
            self.busy = True
            self.error = self.warning = ""
            self.status = f"Generating one {meal_type.lower()} from your inventory..."
        yield
        try:
            result = await storage.run_in_thread(lambda: planner.generate_meal_suggestions(meal_type, session_id=session_id))
        except Exception as exc:
            async with self:
                self.busy = False
                self.status = ""
                if isinstance(exc, planner.InsufficientInventoryError):
                    self.warning = str(exc)
                    self.cards = []
                    self._meals = []
                    self.notes = ""
                else:
                    self.error = _friendly_error(exc)
            return
        async with self:
            self._meals = result["meals"]
            self.cards = [_format_card(meal) for meal in self._meals]
            self.notes = result["notes"]
            self.busy = False
            self.status = "Your meal is ready. Mark it as made when you prepare it."

    @rx.event(background=True)
    @storage.operation
    async def mark_meal_made(self, meal_id: str):
        """Consume recipe ingredients, save completion, and refresh meal state.

        Args:
            meal_id: Unique identifier of the meal to record or undo.

        Yields:
            None to publish the busy state before background work continues.
        """
        async with self:
            if self.busy:
                return
            self.busy = True
            self.error = self.warning = self.status = ""
            session_id = data_session(self.rx_router_session.client_token or "")
        yield
        try:
            await storage.run_in_thread(lambda: planner.mark_meal_made(meal_id, session_id=session_id))
            async with self:
                self._refresh()
                self.status = "Meal recorded. Ingredients deducted from inventory."
        except Exception as exc:
            async with self:
                if isinstance(exc, planner.InsufficientInventoryError):
                    self.warning = str(exc)
                else:
                    self.error = _friendly_error(exc)
        finally:
            async with self:
                self.busy = False

    @rx.event(background=True)
    @storage.operation
    async def unmark_meal_made(self, meal_id: str):
        """Undo completion, restore ingredients, and refresh meal state.

        Args:
            meal_id: Unique identifier of the meal to record or undo.

        Yields:
            None to publish the busy state before background work continues.
        """
        async with self:
            if self.busy:
                return
            self.busy = True
            self.error = self.warning = self.status = ""
            session_id = data_session(self.rx_router_session.client_token or "")
        yield
        try:
            await storage.run_in_thread(lambda: planner.unmark_meal_made(meal_id, session_id=session_id))
            async with self:
                self._refresh()
                self.status = "Meal unmarked. Ingredients returned to inventory."
        except Exception as exc:
            async with self:
                self.error = _friendly_error(exc)
        finally:
            async with self:
                self.busy = False
