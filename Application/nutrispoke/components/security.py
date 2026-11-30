"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      security.py
Purpose:     Shared encryption controls and the application-wide unlock screen.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx

from ..states.security import SecurityState
from .forms import press


def _password(label: str, name: str, *, new: bool = False) -> rx.Component:
    """Build an unbound password field so no password becomes a state variable."""
    return rx.el.label(
        rx.el.span(label),
        rx.el.input(type='password', name=name, required=True,
                    min_length=5 if new else 1, max_length=1024,
                    auto_complete='new-password' if new else 'current-password',
                    **({'aria_describedby': 'encryption-password-match'} if name == 'confirmation' else {})),
        class_name='ns-security-field',
    )


def _acknowledge(text: str) -> rx.Component:
    """Require an explicit acknowledgment before changing data protection."""
    return rx.el.label(rx.el.input(type='checkbox', name='acknowledge', required=True),
                       rx.el.span(text), class_name='ns-security-check')


def errors() -> rx.Component:
    """Display actionable security errors without echoing submitted secrets."""
    return rx.fragment(
        rx.cond(SecurityState.error != '', rx.el.p(SecurityState.error, class_name='ns-error', role='alert')),
        rx.cond(SecurityState.storage_error != '', rx.el.p(SecurityState.storage_error, class_name='ns-error', role='alert')),
    )


def erase_confirmation() -> rx.Component:
    """Offer a clearly confirmed reset even if the password has been forgotten."""
    return rx.cond(
        SecurityState.reset_confirmation,
        rx.el.div(
            rx.el.strong('Permanently erase all saved data?'),
            rx.el.p('This deletes profiles, inventory, meals, purchase history, and encryption settings for every connected browser. It cannot recover your old data.'),
            rx.el.div(
                press('Keep my data', 'secondary', on_click=SecurityState.cancel_reset),
                press('Erase everything and start over', on_click=SecurityState.erase),
                class_name='ns-actions-group',
            ), class_name='ns-danger-confirm', role='alert',
        ),
        press('Erase data and start over', 'secondary', on_click=SecurityState.ask_reset),
    )


def encryption_reset_confirmation() -> rx.Component:
    """Confirm a password-free encryption reset that permanently erases data."""
    return rx.cond(
        SecurityState.encryption_reset_confirmation,
        rx.el.div(
            rx.el.strong('Reset encryption and erase all saved data?'),
            rx.el.p('This permanently deletes your encrypted profile, meals, inventory, and history, then turns encryption off. You cannot recover this data.'),
            rx.el.div(
                press('Keep my data', 'secondary', on_click=SecurityState.cancel_encryption_reset),
                press('Erase data and reset encryption', on_click=SecurityState.reset_encryption),
                class_name='ns-actions-group',
            ), class_name='ns-danger-confirm', role='alert',
        ),
        press('Reset encryption', 'secondary', on_click=SecurityState.ask_encryption_reset),
    )


def unlock_screen() -> rx.Component:
    """Build the only visible interface while protected data is inaccessible."""
    return rx.el.main(
        rx.el.section(
            rx.icon('lock-keyhole', size=32, aria_hidden='true'),
            rx.el.p('NutriSpoke', class_name='ns-kicker'),
            rx.el.h1('Unlock your data'),
            rx.el.p('Enter your encryption password. Your saved records remain encrypted until you unlock this local app.'),
            rx.el.form(
                _password('Password', 'password'),
                press('Unlock', type='submit'),
                on_submit=SecurityState.unlock, reset_on_submit=True,
                class_name='ns-security-form',
            ),
            errors(),
            rx.el.hr(),
            rx.el.p('Forgotten passwords cannot be recovered. You can erase the saved data and begin again with encryption disabled.'),
            erase_confirmation(),
            class_name='ns-security-card',
        ), class_name='ns-security-screen',
    )


def loading_screen(*, security_change: bool = False) -> rx.Component:
    """Use one stable full-page loading layout during hydration and security work."""
    if security_change:
        heading = rx.match(
            SecurityState.transition_action,
            ('lock', 'Locking your data'),
            ('unlock', 'Unlocking your data'),
            ('enable', 'Securing your data'),
            ('disable', 'Updating encryption'),
            ('reset', 'Starting fresh'),
            'Updating data security',
        )
        artwork = rx.el.div(
            rx.el.div(class_name='ns-data-stream ns-data-stream-in',
                      custom_attrs={'data-stream-side': 'in'}),
            rx.el.div(class_name='ns-data-stream ns-data-stream-out',
                      custom_attrs={'data-stream-side': 'out'}),
            rx.el.div(class_name='ns-lock-orbit ns-lock-orbit-outer'),
            rx.el.div(class_name='ns-lock-orbit ns-lock-orbit-inner'),
            rx.el.div(
                rx.el.div(class_name='ns-lock-shackle'),
                rx.el.div(rx.el.span(class_name='ns-lock-keyhole'), class_name='ns-lock-body'),
                class_name='ns-lock-symbol',
            ),
            rx.el.div(rx.icon('shield-check', size=21, aria_hidden='true'),
                      class_name='ns-lock-shield'),
            class_name='ns-lock-animation', aria_hidden='true',
            custom_attrs={
                'data-action': SecurityState.transition_action,
                'data-opening': rx.cond(
                    SecurityState.transition_succeeded &
                    ((SecurityState.transition_action == 'unlock') | (SecurityState.transition_action == 'disable')),
                    'true', 'false'),
            },
        )
    else:
        heading = 'Loading NutriSpoke'
        artwork = rx.icon('loader-circle', size=32, class_name='ns-security-spinner', aria_hidden='true')
    return rx.el.main(
        artwork,
        rx.el.h1(heading),
        rx.el.p('Finishing active work and updating data security…' if security_change
                else 'Preparing your saved settings…'),
        class_name=(rx.cond(SecurityState.fading,
                            'ns-security-screen ns-security-loading is-leaving',
                            'ns-security-screen ns-security-loading')
                    if security_change else 'ns-security-screen ns-security-loading'),
        role='status', aria_live='polite', aria_busy=True,
    )


def protect(content: rx.Component) -> rx.Component:
    """Hide every application page until authoritative server status allows access."""
    return rx.cond(
        SecurityState.ready,
        rx.cond(
            SecurityState.changing,
            loading_screen(security_change=True),
            rx.cond(SecurityState.locked, unlock_screen(), content),
        ),
        loading_screen(),
    )


def lock_button() -> rx.Component:
    """Expose manual server-wide locking whenever encryption is enabled."""
    return rx.cond(
        SecurityState.enabled,
        rx.el.button(rx.icon('lock-keyhole', size=16, aria_hidden='true'), 'Lock app',
                     type='button', on_click=SecurityState.lock,
                     class_name='ns-btn ns-btn-secondary ns-lock-button'),
    )


def encryption_settings() -> rx.Component:
    """Build opt-in encryption and password-confirmed decryption forms."""
    return rx.el.section(
        rx.el.h2('Data encryption'),
        rx.cond(
            SecurityState.enabled,
            rx.el.div(
                rx.el.p('Encryption is enabled. Saved records are encrypted on every save. Lock the app before leaving it unattended.'),
                rx.el.form(
                    _password('Current password', 'password'),
                    _acknowledge('I understand disabling encryption makes my saved files readable plaintext.'),
                    press('Disable data encryption', 'secondary', type='submit'),
                    on_submit=SecurityState.disable, reset_on_submit=True,
                    class_name='ns-security-form',
                ),
                rx.el.div(
                    rx.el.h3('Forgot your password?'),
                    rx.el.p('There is no password recovery. Resetting encryption permanently erases your saved data and starts over.'),
                    encryption_reset_confirmation(),
                    class_name='ns-security-reset',
                ),
            ),
            rx.el.div(
                rx.el.p('Your records currently use unencrypted local storage. Enable password protection for your profile, preferences, inventory, and history.'),
                rx.el.form(
                    _password('New password or passphrase (at least 5 characters)', 'password', new=True),
                    _password('Confirm password', 'confirmation', new=True),
                    rx.el.p('Enter the same password again.', id='encryption-password-match',
                            class_name='ns-password-match', role='status', aria_live='polite',
                            custom_attrs={'data-password-match-status': ''}),
                    _acknowledge('I understand my password cannot be recovered. Forgetting it means losing access to my saved data.'),
                    press('Enable data encryption', type='submit'),
                    on_submit=SecurityState.enable, reset_on_submit=True,
                    class_name='ns-security-form',
                    custom_attrs={'data-password-match': ''},
                ),
            ),
        ),
        errors(),
        class_name='ns-security-settings',
    )
