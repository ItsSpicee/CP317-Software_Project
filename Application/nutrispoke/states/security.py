"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      security.py
Purpose:     Enforce server-side locking and coordinate all connected clients.

Description:
    Exposes status and form events, keeping passwords out of persistent state.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import asyncio
import time
import reflex as rx
from reflex.middleware import Middleware
from reflex.state import StateUpdate, OnLoadInternalState
from reflex_base.event import Event, get_hydrate_event
from reflex.istate.manager.memory import StateManagerMemory
from reflex.istate.manager.token import BaseStateToken

from ..backend import storage

_app = None
MIN_TRANSITION_SECONDS = 2.0
TRANSITION_FADE_SECONDS = 0.3


async def refresh_security(root, *, erase=False):
    """Clear client data when needed, then synchronize nonsecret security flags."""
    hydrated = root.is_hydrated
    if erase:
        root.reset()
        root.is_hydrated = hydrated
    state = await root.get_state(SecurityState)
    status = storage.service().status()
    keep_transition = state.changing and state._epoch == status['epoch']
    if not status['locked'] and not status['changing']:
        # Restore navigation before exposing the app shell. Route on-load events
        # can populate the rest of the page after hydration without a setup flash.
        from .navigation import NavigationState
        navigation = await root.get_state(NavigationState)
        if not navigation.initialized:
            owner = storage.service()
            try:
                identity = storage.read_json(owner.root / 'local_user.json')
            except (FileNotFoundError, ValueError, UnicodeError):
                identity = {}
            navigation.complete = isinstance(identity, dict) and identity.get('setup_complete') is True
            navigation.setup_step = (3 if navigation.complete or storage.exists(owner.root / 'user_personalization_data.json')
                                     else 2 if storage.exists(owner.root / 'user_data.json') else 1)
            navigation.initialized = True
    state.enabled = status['enabled']
    state.locked = status['locked']
    state.changing = status['changing'] or keep_transition
    state.storage_error = status['error']
    state.ready = True
    state._epoch = status['epoch']
    return state


def _destination(action: str) -> str:
    """Select the final page without briefly routing a returning user through welcome."""
    if action == 'reset':
        return '/'
    owner = storage.service()
    try:
        identity = storage.read_json(owner.root / 'local_user.json')
    except FileNotFoundError:
        identity = {}
    if not isinstance(identity, dict) or identity.get('setup_complete') is not True:
        return '/'
    return '/settings' if action in ('enable', 'disable') else '/overview'


async def refresh_clients(action: str = 'lock', *, navigate: bool = False,
                          preserve_transition: bool = False):
    """Publish cleared state and in-app navigation together without reloading HTML."""
    if _app is None or _app.event_namespace is None:
        return
    namespace = _app.event_namespace
    connected = set(namespace.token_to_sid)
    manager = getattr(_app, 'state_manager', None)
    retained = {token for token, root in getattr(manager, 'states', {}).items() if isinstance(root, rx.State)}
    destination = _destination(action) if navigate else None
    for token in connected | retained:
        # A bare client ID is not Reflex's legacy "client_state-path" string.
        # Pass the typed token to avoid parsing an empty state path.
        state_token = BaseStateToken(ident=token, cls=SecurityState.get_root_state())
        async with _app.modify_state(state_token) as root:
            security = await refresh_security(root, erase=True)
            if preserve_transition:
                # Keep the same loader mounted while the SPA redirect runs.
                # Otherwise reset makes NavigationState incomplete first, and
                # the old page briefly mounts its separate setup loading view.
                security.changing = True
                security.fading = False
                security.transition_action = action
                security.transition_succeeded = True
            delta = await root._get_resolved_delta()
            # App.modify_state normally emits this delta on exit. Send it with
            # the route event in one update instead, then avoid a duplicate emit.
            root._clean()
            if token in connected:
                events = Event.from_event_type(rx.redirect(destination, replace=True)) if destination is not None else []
                if destination is not None and root.rx_router_url.path.rstrip('/') == destination.rstrip('/'):
                    # Reflex skips route on-load hooks for same-path navigation.
                    # Reload the cleared page state without reconnecting/hydrating.
                    events.extend(Event.from_event_type(OnLoadInternalState.on_load_internal))
                await namespace.emit_update(StateUpdate(delta=delta, events=events), token=token)


async def _set_clients_transition(*, changing: bool, fading: bool):
    """Update the shared transition shell without clearing page state again."""
    if _app is None or _app.event_namespace is None:
        return
    namespace = _app.event_namespace
    connected = set(namespace.token_to_sid)
    manager = getattr(_app, 'state_manager', None)
    retained = {token for token, root in getattr(manager, 'states', {}).items() if isinstance(root, rx.State)}
    for token in connected | retained:
        state_token = BaseStateToken(ident=token, cls=SecurityState.get_root_state())
        async with _app.modify_state(state_token) as root:
            security = await root.get_state(SecurityState)
            security.changing = changing
            security.fading = fading
            if not changing:
                security.transition_action = ''
                security.transition_succeeded = False
            delta = await root._get_resolved_delta()
            root._clean()
            if token in connected:
                await namespace.emit_update(StateUpdate(delta=delta, events=[]), token=token)


class SecurityState(rx.State):
    """Keep only nonsecret display status and security operation errors."""

    enabled: bool = False
    ready: bool = False
    locked: bool = True
    changing: bool = False
    fading: bool = False
    transition_action: str = ''
    transition_succeeded: bool = False
    error: str = ''
    storage_error: str = ''
    reset_confirmation: bool = False
    encryption_reset_confirmation: bool = False
    _epoch: int = -1

    @rx.event
    def ask_reset(self):
        """Show destructive reset confirmation without requiring an unlock."""
        self.reset_confirmation = True
        self.error = ''

    @rx.event
    def cancel_reset(self):
        """Dismiss reset confirmation and its previous error."""
        self.reset_confirmation = False
        self.error = ''

    @rx.event
    def ask_encryption_reset(self):
        """Show the destructive encryption reset confirmation."""
        self.encryption_reset_confirmation = True
        self.error = ''

    @rx.event
    def cancel_encryption_reset(self):
        """Dismiss the encryption reset confirmation."""
        self.encryption_reset_confirmation = False
        self.error = ''

    async def _change(self, action: str, password: str = ''):
        """Quiesce background jobs, change storage, and clear every client state."""
        owner = storage.service()
        initial_status = owner.status()
        try:
            owner.begin_transition()
        except storage.StorageError as exc:
            async with self:
                self.error = str(exc)
            return
        succeeded = False
        message = ''
        started = time.monotonic()
        try:
            async with self:
                self.changing = True
                self.fading = False
                self.transition_action = action
                self.transition_succeeded = False
                self.error = ''
            await storage.run_in_thread(lambda: owner.change(action, password, prepared=True))
            succeeded = True
            async with self:
                self.transition_succeeded = True
        except Exception as exc:
            # Never include passwords, form contents, or arbitrary backend errors.
            message = str(exc) if isinstance(exc, storage.StorageError) else 'The data operation failed. Your last committed data was preserved; retry or restore a backup.'
            async with self:
                self.error = message
        finally:
            password = ''
            # Keep fast operations from briefly flashing the intermediate view.
            # Longer work receives no additional delay.
            remaining = MIN_TRANSITION_SECONDS - (time.monotonic() - started)
            if remaining > 0:
                await asyncio.sleep(remaining)
            if succeeded and action in ('reset', 'unlock', 'enable', 'disable') and _app is not None and _app.event_namespace is not None:
                # Route while the existing loader is still visible, then fade
                # it out over the destination page. This prevents the source
                # page or setup guard from flashing between security screens.
                owner.end_transition()
                await refresh_clients(action, navigate=True, preserve_transition=True)
                await _set_clients_transition(changing=True, fading=True)
                await asyncio.sleep(TRANSITION_FADE_SECONDS)
                await _set_clients_transition(changing=False, fading=False)
            else:
                async with self:
                    self.fading = True
                await asyncio.sleep(TRANSITION_FADE_SECONDS)
                owner.end_transition()
                # Failed cleanup/reset may have changed the committed state.
                # Always enforce authoritative status even on failure.
                status = owner.status()
                if succeeded or (status['locked'] and not initial_status['locked']) or action == 'reset':
                    await refresh_clients(action, navigate=succeeded and not status['locked'])
                async with self:
                    self.enabled = status['enabled']
                    self.locked = status['locked']
                    self.storage_error = status['error']
                    self.changing = False
                    self.fading = False
                    self.transition_action = ''
                    self.transition_succeeded = False
                    self.error = message
        if succeeded:
            # refresh_clients owns navigation for every connected browser.
            # Lock only changes state, so its unlock screen stays mounted.
            yield None

    @rx.event(background=True)
    async def enable(self, form_data: dict):
        """Confirm the passphrase and migrate the full dataset to encryption."""
        password = form_data.pop('password', '')
        confirmation = form_data.pop('confirmation', '')
        acknowledged = form_data.pop('acknowledge', '')
        form_data.clear()
        if password != confirmation or not acknowledged:
            async with self:
                self.error = 'Confirm the same password and acknowledge that it cannot be recovered.'
            return
        confirmation = ''
        async for update in self._change('enable', password):
            yield update

    @rx.event(background=True)
    async def unlock(self, form_data: dict):
        """Recreate the in-memory key without storing the submitted password."""
        password = form_data.pop('password', '')
        form_data.clear()
        async for update in self._change('unlock', password):
            yield update

    @rx.event(background=True)
    async def disable(self, form_data: dict):
        """Reauthenticate before explicitly restoring plaintext saved data."""
        password = form_data.pop('password', '')
        acknowledged = form_data.pop('acknowledge', '')
        form_data.clear()
        if not acknowledged:
            async with self:
                self.error = 'Confirm that disabling encryption makes saved files readable.'
            return
        async for update in self._change('disable', password):
            yield update

    @rx.event(background=True)
    async def lock(self):
        """Wait for active jobs, then clear keys and data across all browsers."""
        async for update in self._change('lock'):
            yield update

    @rx.event(background=True)
    async def erase(self):
        """Reset without a password only after explicit destructive confirmation."""
        if not self.reset_confirmation:
            return
        async for update in self._change('reset'):
            yield update

    @rx.event(background=True)
    async def reset_encryption(self):
        """Erase all saved data and disable encryption after explicit confirmation."""
        if not self.encryption_reset_confirmation:
            return
        async for update in self._change('reset'):
            yield update


class SecurityMiddleware(Middleware):
    """Enforce vault access before hydration, on-load events, and feature events."""

    async def preprocess(self, app, state, event):
        """Reject feature events while locked or transitioning, including forged ones."""
        global _app
        _app = app
        if not isinstance(app.state_manager, StateManagerMemory):
            raise RuntimeError('NutriSpoke security requires the in-memory state manager.')
        status = storage.service().status()
        security = await state.get_state(SecurityState)
        stale = security._epoch != status['epoch']
        await refresh_security(state, erase=stale)
        allowed = {f'{SecurityState.get_full_name()}.{name}' for name in (
            'unlock', 'enable', 'disable', 'lock', 'ask_reset', 'cancel_reset', 'erase',
            'ask_encryption_reset', 'cancel_encryption_reset', 'reset_encryption',
        )}
        if event.name in allowed and not status['changing'] and not security.changing:
            return None
        if event.name == get_hydrate_event(state):
            return None
        if status['locked'] or status['changing']:
            state.is_hydrated = True
            return StateUpdate(delta=await state._get_resolved_delta(), events=[])
        return None

    async def postprocess(self, app, state, event, update):
        """Prevent stale background responses from repopulating a locked client."""
        status = storage.service().status()
        security = await state.get_state(SecurityState)
        if status['locked'] or security._epoch != status['epoch']:
            error, confirmation = security.error, security.reset_confirmation
            hydrated = state.is_hydrated
            await refresh_security(state, erase=True)
            security = await state.get_state(SecurityState)
            security.error, security.reset_confirmation = error, confirmation
            state.is_hydrated = hydrated
            # The previous update can contain private fields; replace it in full.
            return StateUpdate(delta=await state._get_resolved_delta(), events=[])
        return update
