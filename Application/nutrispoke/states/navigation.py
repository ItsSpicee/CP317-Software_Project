"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      navigation.py
Purpose:     Persistent local setup flow and explicit prototype data reset.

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

from ..backend.user_history import ensure_baseline, local_user, finish_setup
from ..paths import USER_DATA_FOLDER


def clear_saved_data() -> None:
    """Delete application JSON data within the resolved User Data directory.

    Raises:
        ValueError: If a resolved JSON path leaves the User Data directory.
        OSError: If a saved JSON file cannot be removed.
    """
    root = USER_DATA_FOLDER.resolve()
    if not root.is_dir():
        return
    paths = list(root.rglob("*.json"))
    for path in paths:
        if not path.resolve().is_relative_to(root):
            raise ValueError("Saved data must remain inside User Data.")
    for path in paths:
        path.unlink(missing_ok=True)


class NavigationState(rx.State):
    initialized: bool = False
    setup_step: int = 1
    complete: bool = False
    reset_confirmation: bool = False
    reset_error: str = ""

    def _restore(self):
        """Restore setup progress and completion from the persistent local user."""
        user = local_user(self.rx_router_session.client_token or "")
        ensure_baseline()
        self.initialized = True
        self.complete = bool(user.get("setup_complete"))
        if self.complete or (USER_DATA_FOLDER / "user_personalization_data.json").exists():
            self.setup_step = 3
        elif (USER_DATA_FOLDER / "user_data.json").exists():
            self.setup_step = 2
        else:
            self.setup_step = 1

    def _setup_route(self) -> str:
        """Resolve the route for the current incomplete setup step.

        Returns:
            The onboarding, preferences, or target-setup route.
        """
        return {1: "/onboarding", 2: "/personalize", 3: "/setup-targets"}[self.setup_step]

    @rx.event
    def start(self):
        """Restore setup state and redirect completed users to the overview.

        Returns:
            An overview redirect for completed users; otherwise, None.
        """
        self._restore()
        if self.complete:
            return rx.redirect("/overview")

    @rx.event
    def guard_profile(self):
        """Restore setup state and route completed users to profile editing.

        Returns:
            A profile-edit redirect for completed users; otherwise, None.
        """
        self._restore()
        if self.complete:
            return rx.redirect("/profile")

    @rx.event
    def guard_preferences(self):
        """Enforce the profile prerequisite for the preferences setup page.

        Returns:
            The required profile or preferences-edit redirect, or None when access
            is allowed.
        """
        self._restore()
        if self.complete:
            return rx.redirect("/preferences")
        if self.setup_step < 2:
            return rx.redirect("/onboarding")

    @rx.event
    def guard_targets(self):
        """Enforce setup prerequisites before revealing nutrition targets.

        Returns:
            A setup or target-view redirect, or None when access is allowed.
        """
        self._restore()
        if self.complete:
            return rx.redirect("/targets")
        if self.setup_step < 3:
            return rx.redirect(self._setup_route())

    @rx.event
    def guard_menu(self):
        """Restrict the main application to users who have completed setup.

        Returns:
            A redirect to the required setup step, or None for completed users.
        """
        self._restore()
        if not self.complete:
            return rx.redirect(self._setup_route())

    @rx.event
    def profile_saved(self):
        """Advance setup to preferences after a successful profile save.

        Returns:
            A redirect to the preferences setup page.
        """
        self.setup_step = max(self.setup_step, 2)
        return rx.redirect("/personalize")

    @rx.event
    def preferences_saved(self):
        """Advance setup to the target reveal after saving preferences.

        Returns:
            A redirect to the target-setup page.
        """
        self.setup_step = 3
        return rx.redirect("/setup-targets")

    @rx.event
    def finish(self):
        """Persist setup completion and open the main overview.

        Returns:
            A redirect to the overview or the next required setup page.
        """
        if self.setup_step < 3:
            return rx.redirect(self._setup_route())
        finish_setup(self.rx_router_session.client_token or "")
        self.complete = True
        return rx.redirect("/overview")

    @rx.event
    def ask_reset(self):
        """Show the reset confirmation and clear any previous reset error."""
        self.reset_confirmation = True
        self.reset_error = ""

    @rx.event
    def cancel_reset(self):
        """Hide the reset confirmation and clear any previous reset error."""
        self.reset_confirmation = False
        self.reset_error = ""

    @rx.event
    async def reset_profile(self):
        """Delete saved user data and reset page states after confirmed setup reset.

        Returns:
            A home-page redirect on success, or None if reset is blocked or fails.
        """
        from .groceries import GroceryState
        from .intake import MacroIntakeState
        from .inventory import InventoryState
        from .meals import MealState
        from .profile import ProfileState
        from .preferences import PreferencesState
        from .targets import TargetState
        from .tracking import DailyTrackingState, ProgressState

        if not self.complete or not self.reset_confirmation:
            return
        groceries = await self.get_state(GroceryState)
        meals = await self.get_state(MealState)
        if groceries.busy or meals.busy:
            self.reset_error = "Wait for generation to finish before resetting."
            return
        try:
            clear_saved_data()
        except OSError:
            self.reset_error = "Could not clear saved data. Try resetting again."
            return
        for state_type in (ProfileState, PreferencesState, TargetState, GroceryState, MealState, MacroIntakeState, InventoryState, DailyTrackingState, ProgressState):
            state = await self.get_state(state_type)
            state.reset()
        meals._meals = []
        self.reset()
        self.initialized = True
        return rx.redirect("/")
