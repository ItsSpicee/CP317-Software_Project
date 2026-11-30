"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      rxconfig.py
Purpose:     Configure the NutriSpoke Reflex application.

Description:
    Sets the application name and registers the sitemap, Tailwind, and Radix
    theme plugins.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx

config = rx.Config(
    app_name="nutrispoke",
    plugins=[
        rx.plugins.SitemapPlugin(),
        rx.plugins.TailwindV4Plugin(),
        rx.plugins.RadixThemesPlugin(
            theme=rx.theme(
                appearance="light",
                accent_color="jade",
                gray_color="sand",
                radius="medium",
                panel_background="solid",
            )
        ),
    ],
)