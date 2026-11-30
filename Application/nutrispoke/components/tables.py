"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      tables.py
Purpose:     Scrollable, accessible report tables.

Description:
    Provides shared interface components for use across the website.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx


def report_table(headers: list[str], rows, render_row) -> rx.Component:
    """Build a scrollable report table with accessible column headings.

    Args:
        headers: Column headings in display order.
        rows: Records used to calculate totals or render the requested view.
        render_row: Callable that converts each record into a table row
            component.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(rx.el.table(
        rx.el.thead(rx.el.tr(*[rx.el.th(label, scope="col") for label in headers])),
        rx.el.tbody(rx.foreach(rows, render_row)), class_name="ns-tracking-table",
    ), class_name="ns-table-scroll", tab_index=0)
