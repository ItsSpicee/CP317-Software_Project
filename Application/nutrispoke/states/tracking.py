"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      tracking.py
Purpose:     Daily detail and historical progress state.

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

from typing import Any

import reflex as rx
from ..backend import storage

from ..backend import tracking_data as data
from ..backend.user_history import data_session, targets_on
from .intake import IntakeDisplayMixin


LABELS = {"calories": "Calories", "protein": "Protein", "carbs": "Carbs", "fat": "Fat", "fiber": "Fiber"}


COLORS = {"weight": "#78618b", "calories": "#244c3b", "protein": "#b86f51", "carbs": "#c99b39", "fat": "#668fa0", "fiber": "#74884c"}


METRICS = {**LABELS, "weight": "Weight"}


class DailyTrackingState(IntakeDisplayMixin, rx.State):
    day: str = ""
    latest_day: str = ""
    error: str = ""
    meal_rows: list[dict[str, str]] = []
    comparisons: list[dict[str, str]] = []
    has_target: bool = False

    @rx.event
    def load_daily(self):
        """Load the selected day's meals, historical targets, and intake comparisons."""
        self.latest_day = data.today().isoformat()
        if not self.day:
            self.day = self.latest_day
        self.error = ""
        self.meal_rows = []
        self.comparisons = []
        try:
            report = data.daily_report(data_session(self.rx_router_session.client_token or ""), self.day)
            historical = targets_on(self.day)
            self.has_target = historical is not None
            targets = historical or {key: 0.0 for key in LABELS}
            self._apply_intake(targets, report["totals"])
            if not self.has_target:
                self.calorie_left = f'{report["totals"]["calories"]:,.0f} kcal from meals made'
                self.calorie_figure = "No target snapshot for this date"
            self.meal_rows = [{"name": meal["name"], **{
                key: f'{meal[key]:,.0f}' for key in LABELS
            }} for meal in report["meals"]]
            for key, label in LABELS.items():
                amount, goal = report["totals"][key], float(targets[key])
                unit = "kcal" if key == "calories" else "g"
                delta = goal - amount
                self.comparisons.append({"name": label, "amount": f"{amount:,.0f} {unit}",
                    "goal": f"{goal:,.0f} {unit}" if self.has_target else "Not recorded",
                    "difference": f"{abs(delta):,.0f} {unit} {'left' if delta >= 0 else 'over'}" if self.has_target else "Unavailable",
                    "percent": f"{amount / goal:.0%}" if goal > 0 else "No target"})
        except (ValueError, OSError) as exc:
            self.error = str(exc) if isinstance(exc, ValueError) else "Could not read daily tracking. Try again."

    @rx.event
    def choose_day(self, form_data: dict):
        """Validate a submitted calendar day and schedule its report reload.

        Args:
            form_data: Submitted form fields; missing values use the handler
                defaults.

        Returns:
            The daily reload event, or None when the submitted date is invalid.
        """
        try:
            day = form_data.get("day", "")
            data.parse_day(day)
        except ValueError as exc:
            self.error = str(exc)
            return
        self.day = day
        return DailyTrackingState.load_daily

    @rx.event
    def show_today(self):
        """Select today's local date and schedule a daily report reload.

        Returns:
            The daily report reload event.
        """
        self.day = data.today().isoformat()
        return DailyTrackingState.load_daily


class ProgressState(rx.State):
    span: str = "7"
    nutrient: str = "calories"
    error: str = ""
    chart: list[dict[str, Any]] = []
    purchase_rows: list[dict[str, str]] = []
    average: str = ""
    target: str = ""
    summary: str = ""
    purchase_summary: str = ""
    has_meals: bool = False
    _reports: dict[str, dict] = {}
    _revision: tuple = ()

    @rx.var
    def metric_label(self) -> str:
        """Return the display name of the selected progress metric."""
        return METRICS[self.nutrient]

    @rx.var
    def metric_color(self) -> str:
        """Return the chart color for the selected progress metric."""
        return COLORS[self.nutrient]

    @rx.var
    def metric_unit(self) -> str:
        """Return kcal, kg, or g for the selected progress metric."""
        return "kcal" if self.nutrient == "calories" else "kg" if self.nutrient == "weight" else "g"

    @rx.event
    @storage.operation
    async def choose_span(self, span: str):
        """Select a supported 7, 30, or 90 day range and refresh progress.

        Args:
            span: History range as the string 7, 30, or 90.
        """
        if span in ("7", "30", "90"):
            self.span = span
            await self._refresh_progress()

    @rx.event
    @storage.operation
    async def choose_nutrient(self, nutrient: str):
        """Select a supported nutrition or weight metric and refresh progress.

        Args:
            nutrient: Supported nutrient or weight metric key.
        """
        if nutrient in METRICS:
            self.nutrient = nutrient
            await self._refresh_progress()

    @rx.event
    @storage.operation
    async def load_progress(self):
        """Refresh progress while discarding previously cached page reports."""
        await self._refresh_progress(force=True)

    @storage.operation
    async def _refresh_progress(self, force: bool = False):
        """Refresh charts and purchase summaries using revision-aware history caches.

        Args:
            force: Whether to discard the page report cache before refreshing.
        """
        self.error = ""
        try:
            session_id = data_session(self.rx_router_session.client_token or "")
            revision = await storage.run_in_thread(lambda: data.history_revision(session_id))
            if force or revision != self._revision:
                self._reports = {}
                self._revision = revision
            if self.span not in self._reports:
                span = self.span
                self._reports[span] = await storage.run_in_thread(lambda: data.history_report(session_id, int(span)))
            report = self._reports[self.span]
            self.chart = [{"date": row["date"],
                           "Recorded": round(row[self.nutrient], 1) if row[self.nutrient] is not None else None,
                           "Target": round(row["targets"][self.nutrient], 1) if row["targets"] and self.nutrient != "weight" else None}
                          for row in report["series"]]
            self.has_meals = report["logged_days"] > 0
            if self.nutrient == "weight":
                weights = [row["weight"] for row in report["series"] if row["weight"] is not None]
                self.has_meals = bool(weights)
                self.average = f"{sum(weights) / len(weights):,.1f} kg" if weights else "No records"
                self.target = f"{weights[-1] - weights[0]:+.1f} kg" if len(weights) > 1 else "Need 2 measurements"
            else:
                self.average = f'{report["averages"][self.nutrient]:,.0f} {self.metric_unit}' if self.has_meals else "No records"
                goal = report["series"][-1]["targets"]
                self.target = f"{goal[self.nutrient]:,.0f} {self.metric_unit}" if goal else "Not recorded"
            self.summary = f'{report["logged_days"]} of {self.span} days recorded · {report["meal_count"]} meals made'
            if self.nutrient == "weight":
                self.summary = f"{len(weights)} days with weight measurements in this period"
            purchases = [{"date": row["date"], "items": str(row["items"]),
                "quantity": f'{row["quantity_g"] / 1000:,.2f} kg', "names": row["names"]}
                for row in report["purchases"]]
            if self.purchase_rows != purchases:
                self.purchase_rows = purchases
            total_kg = sum(row["quantity_g"] for row in report["purchases"]) / 1000
            self.purchase_summary = f'{len(report["purchases"])} purchases · {total_kg:,.2f} kg in this period'
        except (ValueError, OSError) as exc:
            self.chart = []
            self.purchase_rows = []
            self.has_meals = False
            self._reports = {}
            self._revision = ()
            self.error = str(exc) if isinstance(exc, ValueError) else "Could not read progress history. Try again."
