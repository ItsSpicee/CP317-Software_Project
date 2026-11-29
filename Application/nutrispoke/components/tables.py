"""Scrollable, accessible report tables."""

import reflex as rx


def report_table(headers: list[str], rows, render_row) -> rx.Component:
    return rx.el.div(rx.el.table(
        rx.el.thead(rx.el.tr(*[rx.el.th(label, scope="col") for label in headers])),
        rx.el.tbody(rx.foreach(rows, render_row)), class_name="ns-tracking-table",
    ), class_name="ns-table-scroll", tab_index=0)
