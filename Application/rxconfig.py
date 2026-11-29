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