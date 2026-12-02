"""Exercise encryption, migration recovery, event gating, and shared client resets."""

import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

APP_ROOT = Path(__file__).resolve().parents[2]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from nutrispoke.backend import storage, inventory, user_history, grocery_planner, meal_planner, tracking_data, get_targets, history_index

PASSWORD = 'a test passphrase 947!'


class SecurityCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'User Data'
        self.root.mkdir()
        for module in (storage, user_history, grocery_planner, meal_planner, tracking_data, get_targets):
            patcher = patch.object(module, 'USER_DATA_FOLDER', self.root)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(inventory, 'INVENTORY_FILE', self.root / 'inventory.json')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.owner = storage.service(self.root)
        self.addCleanup(lambda: storage._services.pop(self.root.resolve(), None))
        self.addCleanup(storage.clear_caches)
        self.profile = self.root / 'user_data.json'
        self.data = {'name': 'SENSITIVE PERSON 871', 'weight': 75, 'height': 180, 'age': 26}
        storage.write_json(self.profile, self.data)

    def restart(self):
        storage._services.pop(self.root.resolve(), None)
        self.owner = storage.service(self.root)
        storage.clear_caches()

    def test_legacy_plaintext_behavior_is_preserved(self):
        self.assertEqual(json.loads(self.profile.read_text()), self.data)
        self.assertEqual(storage.read_json(self.profile), self.data)
        self.assertFalse(self.owner.status()['enabled'])

    def test_enable_encrypts_every_record_and_removes_plaintext(self):
        old = self.root / 'sessions/old/purchases/grocery_purchase_old.json'
        storage.write_json(old, {'items': [self.data]})
        self.owner.change('enable', PASSWORD)
        self.assertEqual(storage.read_json(self.profile), self.data)
        self.assertEqual(storage.read_json(old), {'items': [self.data]})
        self.assertEqual(list(self.root.rglob('*.json')), [])
        for path in self.root.rglob('*'):
            if path.is_file():
                self.assertNotIn(self.data['name'].encode(), path.read_bytes())
                self.assertNotIn(PASSWORD.encode(), path.read_bytes())

    def test_restart_is_locked_until_correct_password(self):
        self.owner.change('enable', PASSWORD)
        self.restart()
        self.assertTrue(self.owner.status()['locked'])
        for operation in (lambda: storage.read_json(self.profile), lambda: storage.write_json(self.profile, {}),
                          lambda: storage.exists(self.profile), lambda: storage.glob(self.root, '*.json'),
                          lambda: storage.delete(self.profile), lambda: storage.signature(self.profile)):
            with self.assertRaises(storage.LockedError):
                operation()
        self.owner.change('unlock', PASSWORD)
        self.assertEqual(storage.read_json(self.profile), self.data)

    def test_wrong_password_never_changes_saved_data(self):
        self.owner.change('enable', PASSWORD)
        before = self.owner.path.read_bytes()
        self.owner.change('lock')
        with self.assertRaisesRegex(storage.StorageError, 'Incorrect password'):
            self.owner.change('unlock', 'incorrect password')
        self.assertEqual(self.owner.path.read_bytes(), before)
        self.assertIsNone(self.owner.key)
        with self.assertRaisesRegex(storage.StorageError, 'Wait a few seconds'):
            self.owner.change('unlock', PASSWORD)

    def test_each_encrypted_save_uses_a_new_nonce(self):
        self.owner.change('enable', PASSWORD)
        first = json.loads(self.owner.path.read_bytes())
        storage.write_json(self.profile, self.data)
        second = json.loads(self.owner.path.read_bytes())
        self.assertNotEqual(first['nonce'], second['nonce'])
        self.assertEqual(first['salt'], second['salt'])

    def test_two_installations_use_different_salts_and_keys(self):
        self.owner.change('enable', PASSWORD)
        other = storage.Vault(Path(self.tmp.name) / 'other')
        other.change('enable', PASSWORD)
        self.assertNotEqual(self.owner.key, other.key)
        self.assertNotEqual(self.owner.header['salt'], other.header['salt'])

    def test_tampering_fails_closed_instead_of_defaulting(self):
        self.owner.change('enable', PASSWORD)
        envelope = json.loads(self.owner.path.read_bytes())
        envelope['ciphertext'] = 'AAAA'
        self.owner.path.write_text(json.dumps(envelope))
        self.restart()
        with self.assertRaises(storage.StorageError):
            self.owner.change('unlock', PASSWORD)
        self.assertTrue(self.owner.status()['locked'])
        self.assertIsNone(self.owner.key)

    def test_corrupt_or_unbounded_kdf_metadata_cannot_trigger_derivation(self):
        self.owner.change('enable', PASSWORD)
        envelope = json.loads(self.owner.path.read_bytes())
        envelope['kdf']['memory_kib'] = 2**45
        self.owner.path.write_text(json.dumps(envelope))
        self.restart()
        with patch.object(storage, '_derive', side_effect=AssertionError('Do not derive')):
            with self.assertRaises(storage.StorageError):
                self.owner.change('unlock', PASSWORD)
        self.assertTrue(self.owner.status()['locked'])

    def test_deleted_vault_with_marker_fails_closed(self):
        self.owner.change('enable', PASSWORD)
        self.owner.path.unlink()
        self.restart()
        self.assertTrue(self.owner.status()['locked'])
        with self.assertRaises(storage.StorageError):
            storage.read_json(self.profile)

    def test_disable_requires_password_and_preserves_data(self):
        self.owner.change('enable', PASSWORD)
        with self.assertRaises(storage.StorageError):
            self.owner.change('disable', 'wrong')
        self.assertTrue(self.owner.status()['enabled'])
        self.owner.retry_after = 0
        self.owner.change('disable', PASSWORD)
        self.assertFalse(self.owner.status()['enabled'])
        self.restart()
        self.assertEqual(storage.read_json(self.profile), self.data)
        self.assertIn(self.data['name'], self.owner.path.read_text())

    def test_encryption_can_be_reenabled_after_disabling(self):
        self.owner.change('enable', PASSWORD)
        first_salt = self.owner.header['salt']
        self.owner.change('disable', PASSWORD)
        self.owner.change('enable', PASSWORD)
        self.assertNotEqual(first_salt, self.owner.header['salt'])
        self.assertEqual(storage.read_json(self.profile), self.data)

    def test_failed_migration_before_commit_keeps_legacy_records(self):
        with patch.object(storage, '_atomic', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.owner.change('enable', PASSWORD)
        self.assertEqual(storage.read_json(self.profile), self.data)
        self.assertFalse(self.owner.status()['enabled'])

    def test_interrupted_plaintext_cleanup_is_retried_on_unlock(self):
        with patch.object(self.owner, '_cleanup_legacy', side_effect=OSError('denied')):
            with self.assertRaisesRegex(storage.StorageError, 'cleanup failed'):
                self.owner.change('enable', PASSWORD)
        self.assertTrue(self.owner.status()['locked'])
        self.assertTrue(self.profile.exists())
        self.assertIn('cleanup', self.owner.status()['error'])
        self.restart()
        self.assertIn('cleanup', self.owner.status()['error'])
        self.owner.change('unlock', PASSWORD)
        self.assertFalse(self.profile.exists())
        self.assertEqual(storage.read_json(self.profile), self.data)
        self.assertEqual(self.owner.status()['error'], '')

    def test_failed_encrypted_save_keeps_last_committed_data(self):
        self.owner.change('enable', PASSWORD)
        before = self.owner.path.read_bytes()
        with patch.object(storage, '_atomic', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                storage.write_json(self.profile, {'name': 'overwritten'})
        self.assertEqual(before, self.owner.path.read_bytes())
        self.assertEqual(storage.read_json(self.profile), self.data)

    def test_enable_cleans_interrupted_plaintext_and_migration_temporary_files(self):
        names = ['.user_data.json.' + 'a' * 32 + '.tmp',
                 '..nutrispoke-vault.' + 'b' * 32 + '.tmp',
                 '.inventory.' + 'c' * 32 + '.tmp.json']
        for name in names:
            (self.root / name).write_text('SENSITIVE interrupted partial JSON')
        self.owner.change('enable', PASSWORD)
        for name in names:
            self.assertFalse((self.root / name).exists())
        self.assertEqual(storage.read_json(self.profile), self.data)

    def test_failed_disable_keeps_encrypted_dataset(self):
        self.owner.change('enable', PASSWORD)
        with patch.object(storage, '_atomic', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.owner.change('disable', PASSWORD)
        self.assertTrue(self.owner.status()['enabled'])
        self.assertEqual(storage.read_json(self.profile), self.data)

    def test_reset_works_while_locked_without_password(self):
        self.owner.change('enable', PASSWORD)
        self.owner.change('lock')
        self.owner.change('reset')
        self.assertFalse(self.owner.status()['enabled'])
        self.assertIsNone(self.owner.key)
        self.assertEqual(list(self.root.iterdir()), [])
        storage.write_json(self.profile, {'name': 'new user'})
        self.assertEqual(json.loads(self.profile.read_text()), {'name': 'new user'})

    def test_partial_reset_fails_closed_and_can_be_retried(self):
        self.owner.change('enable', PASSWORD)
        with patch.object(self.owner, '_cleanup_legacy', side_effect=OSError('denied')):
            with self.assertRaises(OSError):
                self.owner.change('reset')
        self.assertTrue(self.owner.status()['locked'])
        self.restart()
        self.assertTrue(self.owner.status()['locked'])
        self.owner.change('reset')
        self.assertFalse(self.owner.status()['enabled'])

    def test_logical_paths_and_history_indexes_work_without_plaintext_files(self):
        self.owner.change('enable', PASSWORD)
        path = self.root / 'sessions/alice/meals_made/meals_2026-01-01.json'
        storage.write_json(path, {'meals': [{'meal_id': 'secret-id'}]})
        self.assertFalse(path.exists())
        self.assertTrue(storage.exists(path))
        self.assertEqual(storage.glob(path.parent, 'meals_*.json'), [path])
        self.assertEqual(history_index.find_record(path.parent, 'meals_*.json', 'secret-id',
                                                  collection='meals', key='meal_id'), path)
        self.assertEqual(storage.glob(self.root / 'sessions', '*/meals_made/*.json'), [path])
        self.owner.change('lock')
        self.assertEqual(history_index._index.cache_info().currsize, 0)
        with self.assertRaises(storage.LockedError):
            history_index.find_record(path.parent, 'meals_*.json', 'secret-id', collection='meals', key='meal_id')

    def test_path_traversal_is_rejected(self):
        with self.assertRaises(storage.StorageError):
            self.owner._key_for(self.root / '../outside.json')
        with self.assertRaises(storage.StorageError):
            self.owner._validate_records({'../outside.json': {}})

    def test_lock_waits_for_active_work_and_blocks_new_work(self):
        self.owner.change('enable', PASSWORD)
        failures = []
        with self.owner.operation():
            self.owner.begin_transition()
            def lock():
                try:
                    self.owner.change('lock', prepared=True)
                except Exception as exc:
                    failures.append(exc)
            thread = Thread(target=lock)
            thread.start()
            self.assertEqual(self.owner.active, 1)
            self.assertIsNotNone(self.owner.key)
            # Existing work retains its permission until it finishes.
            storage.write_json(self.profile, self.data)
            def fresh_read():
                try:
                    storage.read_json(self.profile)
                except storage.LockedError:
                    failures.append('new read blocked')
            reader = Thread(target=fresh_read)
            reader.start()
            reader.join(2)
        thread.join(3)
        self.owner.end_transition()
        self.assertFalse(thread.is_alive())
        self.assertEqual(failures, ['new read blocked'])
        self.assertIsNone(self.owner.key)

    def test_inventory_and_user_history_roundtrip_under_encryption(self):
        self.owner.change('enable', PASSWORD)
        user_history.save_user_data('profile', self.data)
        user_history.save_user_data('preferences', {'calories': 2000, 'fiber': 30})
        inventory.add('Rice', 500, 'dry_goods', session_id='alice')
        self.owner.change('lock')
        self.owner.change('unlock', PASSWORD)
        self.assertEqual(inventory.get_inventory(session_id='alice')[0]['quantity_g'], 500)
        self.assertEqual(len(user_history.snapshots()), 2)
        report = tracking_data.history_report('alice', 7)
        self.assertEqual(len(report['series']), 7)
        self.assertEqual(list(self.root.rglob('*.json')), [])

    def test_meal_history_failure_rolls_inventory_back_in_encrypted_mode(self):
        self.owner.change('enable', PASSWORD)
        inventory.add('Rice', 500, 'dry_goods', session_id='alice')
        meal = {'name': 'Rice bowl', 'description': 'Rice', 'meal_type': 'Lunch', 'servings': 1,
                'ingredients': [{'name': 'Rice', 'quantity_g': 100}], 'instructions': ['Cook'],
                'calories': 300, 'protein': 5, 'carbs': 60, 'fat': 2, 'fiber': 1}
        saved = meal_planner._save_meals({'meals': [meal], 'notes': ''}, 'alice')['meals'][0]
        with patch.object(meal_planner, '_save_json', side_effect=OSError('history failure')):
            with self.assertRaises(OSError):
                meal_planner.mark_meal_made(saved['meal_id'], session_id='alice')
        self.assertEqual(inventory.get_inventory(session_id='alice')[0]['quantity_g'], 500)
        self.assertEqual(meal_planner.get_made_meals('alice'), [])


class SecurityEventTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from nutrispoke.nutrispoke import app as real_app
        from nutrispoke.states import security
        from reflex.istate.manager.memory import StateManagerMemory
        self.security = security
        contexts = real_app.set_contexts()
        contexts.__enter__()
        self.addCleanup(contexts.__exit__, None, None, None)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        patcher = patch.object(storage, 'USER_DATA_FOLDER', self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.owner = storage.service()
        self.addCleanup(lambda: storage._services.pop(self.root.resolve(), None))
        self.addCleanup(lambda: setattr(security, '_app', None))
        self.app = SimpleNamespace(state_manager=StateManagerMemory(), event_namespace=None)
        self.middleware = security.SecurityMiddleware()
        self.state = security.SecurityState.get_root_state()(_reflex_internal_init=True)

    async def test_locked_middleware_blocks_forged_profile_and_auto_setter_events(self):
        self.owner.change('enable', PASSWORD)
        self.owner.change('lock')
        for name in ('profile_state.submit', 'set_locked', 'inventory_state.add_item'):
            update = await self.middleware.preprocess(self.app, self.state, SimpleNamespace(name=name))
            self.assertIsNotNone(update)
            self.assertTrue((await self.state.get_state(self.security.SecurityState)).locked)

    async def test_unlock_and_destructive_confirmation_remain_available(self):
        self.owner.change('enable', PASSWORD)
        self.owner.change('lock')
        for name in ('unlock', 'ask_reset', 'erase'):
            event = SimpleNamespace(name=f'{self.security.SecurityState.get_full_name()}.{name}')
            self.assertIsNone(await self.middleware.preprocess(self.app, self.state, event))

    async def test_lock_clears_all_connected_states(self):
        from nutrispoke.states.profile import ProfileState
        from nutrispoke.states.meals import MealState
        from nutrispoke.states.tracking import ProgressState
        first = self.state
        second = self.security.SecurityState.get_root_state()(_reflex_internal_init=True)
        retained = self.security.SecurityState.get_root_state()(_reflex_internal_init=True)
        roots = {'first': first, 'second': second, 'disconnected': retained}
        for root in roots.values():
            (await root.get_state(ProfileState)).name = 'PRIVATE LIVE NAME'
            (await root.get_state(MealState))._meals = [{'name': 'PRIVATE RECIPE'}]
            (await root.get_state(ProgressState))._reports = {'7': {'name': 'PRIVATE HISTORY'}}
        namespace = SimpleNamespace(token_to_sid={'first': '1', 'second': '2'}, emit_update=AsyncMock())
        @asynccontextmanager
        async def modify(token):
            yield roots[token.ident]
        self.security._app = SimpleNamespace(event_namespace=namespace, modify_state=modify,
                                              state_manager=SimpleNamespace(states=roots))
        self.owner.change('enable', PASSWORD)
        self.owner.change('lock')
        await self.security.refresh_clients()
        for root in roots.values():
            self.assertEqual((await root.get_state(ProfileState)).name, '')
            self.assertEqual((await root.get_state(MealState))._meals, [])
            self.assertEqual((await root.get_state(ProgressState))._reports, {})
            self.assertTrue((await root.get_state(self.security.SecurityState)).locked)
        self.assertEqual(namespace.emit_update.await_count, 2)
        self.assertFalse([event for call in namespace.emit_update.await_args_list
                          for event in call.args[0].events])

    async def test_client_refresh_uses_real_reflex_modify_state_with_bare_client_ids(self):
        from nutrispoke.nutrispoke import app as real_app
        from nutrispoke.states.profile import ProfileState
        manager = self.app.state_manager
        # Neither ID includes a legacy state-path suffix. The old implementation
        # raised Invalid path: ('',) when passing these strings to modify_state.
        tokens = ['client-with-hyphens', 'retained_client']
        for token in tokens:
            root = self.security.SecurityState.get_root_state()(_reflex_internal_init=True)
            (await root.get_state(ProfileState)).name = 'PRIVATE RETAINED NAME'
            manager.states[token] = root
        namespace = SimpleNamespace(token_to_sid={tokens[0]: 'sid'}, emit_update=AsyncMock())
        with patch.object(real_app, '_state_manager', manager), patch.object(real_app, '_event_namespace', namespace):
            self.security._app = real_app
            await self.security.refresh_clients()
        for token in tokens:
            self.assertEqual((await manager.states[token].get_state(ProfileState)).name, '')
        self.assertGreaterEqual(namespace.emit_update.await_count, 1)

    async def test_unlock_navigates_in_app_once_and_lock_does_not_reload(self):
        from nutrispoke.nutrispoke import app as real_app
        from reflex.istate.proxy import StateProxy
        from reflex_base.event.context import EventContext
        storage.write_json(self.root / 'local_user.json', {'data_id': 'client', 'setup_complete': True})
        self.owner.change('enable', PASSWORD)
        self.owner.change('lock')
        manager = self.app.state_manager
        self.state.is_hydrated = True
        manager.states['client'] = self.state
        namespace = SimpleNamespace(token_to_sid={'client': 'sid'}, emit_update=AsyncMock())
        context = EventContext(token='client', state_manager=manager, enqueue_impl=AsyncMock(),
                               emit_delta_impl=AsyncMock())
        with patch.object(real_app, '_state_manager', manager), patch.object(real_app, '_event_namespace', namespace), context:
            self.security._app = real_app
            proxy = StateProxy(await self.state.get_state(self.security.SecurityState))
            results = [event async for event in self.security.SecurityState.unlock.fn(proxy, {'password': PASSWORD})]
            self.assertEqual(results, [None])
            updates = [call.kwargs['update'] if 'update' in call.kwargs else call.args[0]
                       for call in namespace.emit_update.await_args_list]
            navigations = [event for update in updates for event in update.events]
            self.assertEqual(len(navigations), 1)
            self.assertEqual(navigations[0].name, '_redirect')
            self.assertEqual(navigations[0].payload['path'], '/overview')
            self.assertFalse(navigations[0].payload['external'])
            # One navigation update is followed by the fade and reveal updates.
            self.assertEqual(len(updates), 3)
            # Navigation must not remount the initial loading/hydration screen.
            self.assertTrue((await self.state.get_state(self.security.SecurityState)).ready)
            from nutrispoke.states.navigation import NavigationState
            navigation = await self.state.get_state(NavigationState)
            self.assertTrue(navigation.initialized)
            self.assertTrue(navigation.complete)
            namespace.emit_update.reset_mock()
            results = [event async for event in self.security.SecurityState.lock.fn(proxy)]
            self.assertEqual(results, [None])
            updates = [call.kwargs['update'] if 'update' in call.kwargs else call.args[0]
                       for call in namespace.emit_update.await_args_list]
            self.assertFalse([event for update in updates for event in update.events])
            state = await self.state.get_state(self.security.SecurityState)
            self.assertTrue(state.locked)
            self.assertTrue(state.ready)
            self.assertTrue(self.state.is_hydrated)

    async def test_hydration_restores_setup_completion_before_revealing_app(self):
        from nutrispoke.states.navigation import NavigationState
        storage.write_json(self.root / 'local_user.json', {'data_id': 'client', 'setup_complete': True})
        state = await self.security.refresh_security(self.state, erase=True)
        navigation = await self.state.get_state(NavigationState)
        self.assertTrue(state.ready)
        self.assertTrue(navigation.initialized)
        self.assertTrue(navigation.complete)
        self.assertEqual(navigation.setup_step, 3)

    async def test_welcome_is_hidden_for_returning_users_during_redirect(self):
        from nutrispoke.pages.index import index

        def find_completion_guard(node):
            if isinstance(node, dict):
                if '.complete_rx_state_' in node.get('cond_state', ''):
                    return node
                return next((found for value in node.values()
                             if (found := find_completion_guard(value)) is not None), None)
            if isinstance(node, list):
                return next((found for value in node
                             if (found := find_completion_guard(value)) is not None), None)
            return None

        guard = find_completion_guard(index().render())
        self.assertIsNotNone(guard)
        self.assertNotIn('From your goals to your kitchen', str(guard['true_value']))
        self.assertIn('From your goals to your kitchen', str(guard['false_value']))

    async def test_same_page_unlock_refreshes_data_without_rehydrating(self):
        from nutrispoke.nutrispoke import app as real_app
        from reflex.istate.data import URLData
        from reflex.state import OnLoadInternalState
        storage.write_json(self.root / 'local_user.json', {'data_id': 'client', 'setup_complete': True})
        manager = self.app.state_manager
        manager.states['client'] = self.state
        self.state.rx_router_url = URLData(path='/overview')
        namespace = SimpleNamespace(token_to_sid={'client': 'sid'}, emit_update=AsyncMock())
        with patch.object(real_app, '_state_manager', manager), patch.object(real_app, '_event_namespace', namespace):
            self.security._app = real_app
            await self.security.refresh_clients('unlock', navigate=True)
        self.assertEqual(namespace.emit_update.await_count, 1)
        update = namespace.emit_update.await_args.args[0]
        self.assertEqual(update.events[0].name, '_redirect')
        self.assertEqual(update.events[1].name, f'{OnLoadInternalState.get_full_name()}.on_load_internal')
        self.assertFalse(any('hydrate' in event.name for event in update.events))
        self.assertTrue((await self.state.get_state(self.security.SecurityState)).ready)

    async def test_stale_background_delta_is_replaced_and_unlock_errors_remain_visible(self):
        from reflex.state import StateUpdate
        from nutrispoke.states.profile import ProfileState
        self.owner.change('enable', PASSWORD)
        self.owner.change('lock')
        (await self.state.get_state(ProfileState)).name = 'PRIVATE LATE RESULT'
        security = await self.state.get_state(self.security.SecurityState)
        security.error = 'Incorrect password or damaged encrypted data.'
        security.reset_confirmation = True
        update = StateUpdate(delta={'private': {'name': 'PRIVATE LATE RESULT'}})
        result = await self.middleware.postprocess(self.app, self.state, SimpleNamespace(name='stale'), update)
        self.assertNotIn('PRIVATE LATE RESULT', json.dumps(result.delta, default=str))
        self.assertEqual((await self.state.get_state(ProfileState)).name, '')
        security = await self.state.get_state(self.security.SecurityState)
        self.assertIn('Incorrect password', security.error)
        self.assertTrue(security.reset_confirmation)

    async def test_passwords_are_not_declared_as_reflex_state_variables(self):
        state = await self.state.get_state(self.security.SecurityState)
        serialized = json.dumps(state.dict(), default=str)
        self.assertNotIn('password', serialized.lower())
        self.assertNotIn('salt', serialized.lower())
        self.assertNotIn('ciphertext', serialized.lower())

    async def test_runtime_vault_writes_are_excluded_from_development_reload(self):
        from reflex.environment import environment
        from reflex.utils.exec import get_reload_paths
        runtime = (APP_ROOT / 'User Data').resolve()
        exclusions = {path.resolve() for path in environment.REFLEX_HOT_RELOAD_EXCLUDE_PATHS.get()}
        self.assertIn(runtime, exclusions)
        self.assertNotIn(runtime, {path.resolve() for path in get_reload_paths()})

    async def test_worker_threads_inherit_permission_for_inflight_operations(self):
        self.owner.change('enable', PASSWORD)
        with self.owner.operation():
            self.owner.begin_transition()
            try:
                await storage.run_in_thread(lambda: storage.write_json(self.root / 'inflight.json', {'ok': True}))
            finally:
                self.owner.end_transition()
        self.assertEqual(storage.read_json(self.root / 'inflight.json'), {'ok': True})

    async def test_real_background_state_proxy_enable_lock_unlock_disable_and_reset(self):
        from reflex.istate.proxy import StateProxy
        from reflex_base.event.context import EventContext
        manager = self.app.state_manager
        manager.states['client'] = self.state
        state = await self.state.get_state(self.security.SecurityState)
        context = EventContext(token='client', state_manager=manager, enqueue_impl=AsyncMock(),
                               emit_delta_impl=AsyncMock())
        self.security._app = None
        with context:
            proxy = StateProxy(state)
            async def dispatch(name, *args):
                handler = getattr(self.security.SecurityState, name).fn
                return [event async for event in handler(proxy, *args)]
            await dispatch('enable', {'password': PASSWORD, 'confirmation': PASSWORD, 'acknowledge': 'on'})
            self.assertTrue(self.owner.status()['enabled'])
            self.assertFalse(self.owner.status()['locked'])
            await dispatch('lock')
            self.assertTrue(self.owner.status()['locked'])
            await dispatch('unlock', {'password': 'wrong password'})
            self.assertIn('Incorrect password', state.error)
            self.assertTrue(self.owner.status()['locked'])
            self.owner.retry_after = 0
            await dispatch('unlock', {'password': PASSWORD})
            self.assertFalse(self.owner.status()['locked'])
            await dispatch('disable', {'password': PASSWORD, 'acknowledge': 'on'})
            self.assertFalse(self.owner.status()['enabled'])
            state.reset_confirmation = True
            await dispatch('erase')
            self.assertEqual(list(self.root.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
