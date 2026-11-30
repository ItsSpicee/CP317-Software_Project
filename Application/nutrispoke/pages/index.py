"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      index.py
Purpose:     Introductory landing page.

Description:
    Defines the page layout and assembles shared components with application
    state.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx

from ..components.layout import home_splash, page, process


def index() -> rx.Component:
    """Build the introductory landing page."""
    return page(
        home_splash(),
        rx.el.section(
            rx.el.h2("From your goals to your kitchen", class_name="ns-journey-title"),
            rx.el.ol(
                process("01", "Set your targets",
                        "Add your profile, goals, and food preferences to get daily calorie and macro targets."),
                process("02", "Plan your groceries",
                        "Build a weekly grocery list that accounts for the food already in your inventory."),
                process("03", "Make meals from what you have",
                        "Get recipe suggestions from your inventory. Mark meals as made to update your stock and nutrition totals."),
                process("04", "Watch your progress",
                        "Compare nutrition from meals made with your targets, and follow weight changes over time."),
                class_name="ns-process",
            ),
            class_name="ns-journey",
            aria_label="How NutriSpoke works",
        ),
        setup=True, hide_when_complete=True,
    )
