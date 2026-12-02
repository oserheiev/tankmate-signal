from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'shared/mod-ui'))
from mod_ui import ClassicWelcomes, SettingsRegistry, WelcomeQueue


class SharedUiTests(unittest.TestCase):
    def test_welcomes_queue_by_priority_and_dismissal_defers_until_restart(self):
        queue = WelcomeQueue()
        queue.register('tankmate', lambda: False, 20)
        queue.register('frontline', lambda: False, 10)
        self.assertEqual(queue.next(), 'frontline')
        self.assertIsNone(queue.next())
        queue.finish('frontline')
        self.assertEqual(queue.next(), 'tankmate')
        queue.finish('tankmate')
        self.assertIsNone(queue.next())

    def test_acknowledged_welcome_is_skipped(self):
        queue = WelcomeQueue()
        queue.register('tankmate', lambda: True, 10)
        queue.register('frontline', lambda: False, 20)
        self.assertEqual(queue.next(), 'frontline')
        queue.finish('frontline')
        self.assertIsNone(queue.next())

    def test_explicit_reopen_takes_priority_and_can_be_repeated(self):
        queue = WelcomeQueue()
        queue.register('tankmate', lambda: True, 20)
        queue.register('frontline', lambda: False, 10)
        queue.request('tankmate')
        queue.request('tankmate')
        self.assertEqual(queue.next(), 'tankmate')
        queue.request('tankmate')
        queue.finish('tankmate')
        self.assertEqual(queue.next(), 'frontline')
        queue.finish('frontline')
        queue.request('tankmate')
        self.assertEqual(queue.next(), 'tankmate')

    def test_settings_welcome_action_does_not_change_or_apply_the_panel(self):
        window_class = type('SettingsWindow', (), {
            '_populate': Mock(), '_dispose': Mock(), '_SettingsWindow__apply': Mock(),
            'onSettingsChange': Mock()})
        view_class = type('ViewSettings', (), {'getDAAPIObject': Mock()})
        request = Mock()
        panel = Mock(welcome_key='frontline')
        registry = SettingsRegistry(window_class, view_class, dict, request)
        registry.register('frontline.settings', 'frontlineSettings.swf', lambda window: panel)
        window = window_class()
        window._populate()
        window.onSettingsChange('frontline.settings', {'action': 'show_welcome'})
        request.assert_called_once_with('frontline')
        panel.on_change.assert_not_called()
        panel.apply.assert_not_called()

    def test_native_submit_keeps_welcome_open_when_acknowledgement_cannot_save(self):
        class Dialog(object):
            def __init__(self, *args, **kwargs):
                self.flashObject = Mock()
                self.destroy = Mock()

            def _populate(self):
                pass

            def _dispose(self):
                pass

        clock = SimpleNamespace(callback=Mock())
        factory = Mock()
        modules = {
            'BigWorld': clock,
            'frameworks.wulf': SimpleNamespace(WindowLayer=SimpleNamespace(TOP_WINDOW=10)),
            'gui.Scaleform.daapi.view.dialogs.SimpleDialog': SimpleNamespace(SimpleDialog=Dialog),
            'gui.Scaleform.framework': SimpleNamespace(GroupedViewSettings=lambda *args, **kwargs: args,
                ScopeTemplates=SimpleNamespace(DEFAULT_SCOPE='default', DYNAMIC_SCOPE='dynamic')),
            'helpers': SimpleNamespace(dependency=SimpleNamespace(
                instance=lambda unused: SimpleNamespace(entitiesFactory=factory))),
            'skeletons.gui.impl': SimpleNamespace(IGuiLoader=object),
        }
        payload = {'title': 'Frontline', 'gotIt': 'Got it'}
        acknowledge = Mock(side_effect=[False, True])
        with patch.dict(sys.modules, modules):
            welcomes = ClassicWelcomes()
            welcomes.register('frontline', 10, 'frontlineWelcome.swf', lambda: False, acknowledge, lambda: payload)
            self.assertEqual(welcomes._queue.next(), 'frontline')
            welcomes._register_view('frontline', *welcomes._entries['frontline'])
            dialog = factory.addSettings.call_args.args[0][1]()
            dialog._populate()
            dialog.flashObject.as_setTankmateWelcome.assert_called_once_with(payload)
            dialog.onButtonClick('submit')
            dialog.destroy.assert_not_called()
            dialog.onButtonClick('submit')
            dialog.destroy.assert_called_once()
            dialog._dispose()
            self.assertFalse(welcomes.displayed())

    def test_one_stock_hook_routes_to_both_panels_and_restores_after_last_mod(self):
        original_apply = Mock(return_value='stock')
        original_preview = Mock()
        window_class = type('SettingsWindow', (), {
            '_populate': Mock(), '_dispose': Mock(), '_SettingsWindow__apply': original_apply,
            'onSettingsChange': original_preview})
        view_class = type('ViewSettings', (), {
            'alias': 'settingsWindow', 'getDAAPIObject': lambda self: {'url': 'settingsWindow.swf'}})
        registry = SettingsRegistry(window_class, view_class, dict)
        front, tank = Mock(), Mock()
        registry.register('frontline.settings', 'frontlineSettings.swf', lambda window: front)
        hook = window_class._populate
        registry.register('tankmate.signal', 'tankmateSettings.swf', lambda window: tank)
        self.assertIs(window_class._populate, hook)
        window = window_class()
        window._populate()
        window.onSettingsChange('frontline.settings', {'value': 100})
        front.on_change.assert_called_once_with({'value': 100})
        tank.on_change.assert_not_called()
        self.assertEqual(window._SettingsWindow__apply({}), 'stock')
        front.apply.assert_called_once()
        tank.apply.assert_called_once()
        window._dispose()
        front.close.assert_called_once()
        tank.close.assert_called_once()
        registry.unregister('frontline.settings')
        self.assertEqual(view_class().getDAAPIObject()['url'], 'tankmateSettings.swf')
        registry.unregister('tankmate.signal')
        self.assertEqual(view_class().getDAAPIObject()['url'], 'settingsWindow.swf')
