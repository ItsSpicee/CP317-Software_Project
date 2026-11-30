"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      nutrispoke.py
Purpose:     Reflex entry point: app configuration and route registration.

Description:
    Supports application initialization and the responsibilities described
    above.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx

from .pages.index import index
from .pages.groceries import grocery
from .pages.inventory import inventory_page
from .pages.meals import meals
from .pages.overview import overview
from .pages.preferences import personalize
from .pages.profile import onboarding
from .pages.progress import progress
from .pages.settings import settings
from .pages.targets import targets
from .pages.tracking import daily_tracking
from .states.groceries import GroceryState
from .states.intake import MacroIntakeState
from .states.inventory import InventoryState
from .states.meals import MealState
from .states.navigation import NavigationState
from .states.overview import OverviewState
from .states.preferences import PreferencesState
from .states.profile import ProfileState
from .states.targets import TargetState
from .states.tracking import DailyTrackingState, ProgressState
from .states.security import SecurityMiddleware


app = rx.App(
    html_lang="en",
    stylesheets=[
        "https://fonts.googleapis.com/css2|family=Instrument+Sans:ital,wght@0,400;0,500;0,600;1,400&family=Instrument+Serif:ital@0;1&display=swap",
        "/styles.css",
    ],
    head_components=[rx.script(src="/scroll-charts.js"), rx.script(src="/target-reveal.js"),
                     rx.script(src="/password-match.js"), rx.script(src="/navigation-loading.js"),
                     rx.script(src="/security-stream.js")],
)
app.add_middleware(SecurityMiddleware(), index=0)
app.add_page(index, title="NutriSpoke", on_load=NavigationState.start)
app.add_page(onboarding, route="/onboarding", title="Set up profile | NutriSpoke",
             on_load=[NavigationState.guard_profile, ProfileState.load_setup])
app.add_page(personalize, route="/personalize", title="Set up preferences | NutriSpoke",
             on_load=[NavigationState.guard_preferences, PreferencesState.load_setup])
app.add_page(lambda: targets(edit=False), route="/setup-targets", title="Your targets | NutriSpoke",
             on_load=[NavigationState.guard_targets, TargetState.load_targets])
app.add_page(overview, route="/overview", title="Overview | NutriSpoke",
             on_load=[NavigationState.guard_menu, OverviewState.load_overview, TargetState.load_targets, MacroIntakeState.load_intake, NavigationState.navigation_finished('/overview')])
app.add_page(lambda: onboarding(edit=True), route="/profile", title="Profile | NutriSpoke",
             on_load=[NavigationState.guard_menu, ProfileState.load_editor, NavigationState.navigation_finished('/profile')])
app.add_page(lambda: personalize(edit=True), route="/preferences", title="Preferences | NutriSpoke",
             on_load=[NavigationState.guard_menu, PreferencesState.load_editor, NavigationState.navigation_finished('/preferences')])
app.add_page(targets, route="/targets", title="Targets | NutriSpoke",
             on_load=[NavigationState.guard_menu, TargetState.load_targets, NavigationState.navigation_finished('/targets')])
app.add_page(grocery, route="/groceries", title="Groceries | NutriSpoke",
             on_load=[NavigationState.guard_menu, GroceryState.load_plan, NavigationState.navigation_finished('/groceries')])
app.add_page(meals, route="/meals", title="Meals | NutriSpoke",
             on_load=[NavigationState.guard_menu, MealState.load_meals, NavigationState.navigation_finished('/meals')])
app.add_page(inventory_page, route="/inventory", title="Inventory | NutriSpoke",
             on_load=[NavigationState.guard_menu, InventoryState.load_inventory, NavigationState.navigation_finished('/inventory')])
app.add_page(daily_tracking, route="/tracking", title="Daily tracking | NutriSpoke",
             on_load=[NavigationState.guard_menu, DailyTrackingState.load_daily, NavigationState.navigation_finished('/tracking')])
app.add_page(progress, route="/progress", title="Progress | NutriSpoke",
             on_load=[NavigationState.guard_menu, ProgressState.load_progress, NavigationState.navigation_finished('/progress')])
app.add_page(settings, route="/settings", title="Settings | NutriSpoke",
             on_load=[NavigationState.guard_menu, NavigationState.navigation_finished('/settings')])
