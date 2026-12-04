import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def load_settings():
    source = Path(__file__).resolve().parents[1] / 'src/python/wwii_facts_settings.py'
    spec = importlib.util.spec_from_file_location('wwii_facts_settings', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Store:
    def __init__(self, path=None, entries=()):
        self.enabled = True
        self.card_scale = 100
        self.fail = False

    def set_preferences(self, enabled, card_scale):
        if self.fail:
            raise OSError('Configuration is read-only')
        self.enabled = enabled
        self.card_scale = card_scale


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.payloads = []
        flash = SimpleNamespace(as_setWwiiFactsSettings=self.payloads.append)
        self.window = SimpleNamespace(flashObject=flash)
        labels = Path(__file__).resolve().parents[1] / 'src/translations/settings-labels.json'
        self.panel = load_settings().SettingsPanel(self.window, self.store, 'uk', json.loads(labels.read_bytes()))

    def test_change_updates_pending_state_and_apply_saves_it(self):
        self.panel.on_change({'action': 'enabled', 'value': False})
        self.panel.on_change({'action': 'size', 'index': 2})
        self.assertTrue(self.store.enabled)
        self.assertEqual(self.store.card_scale, 100)
        self.assertTrue(self.payloads[-1]['dirty'])
        self.assertEqual(self.payloads[-1]['enabledLabel'], 'Увімкнути мод')
        self.panel.apply()
        self.assertFalse(self.store.enabled)
        self.assertEqual(self.store.card_scale, 125)
        self.assertFalse(self.payloads[-1]['dirty'])

    def test_closing_discards_pending_state(self):
        self.panel.on_change({'action': 'enabled', 'value': False})
        self.panel.on_change({'action': 'size', 'index': 0})
        self.panel.close()
        self.assertTrue(self.store.enabled)
        self.assertEqual(self.store.card_scale, 100)

    def test_welcome_reopens_from_settings_and_uses_localized_sample(self):
        labels_file = Path(__file__).resolve().parents[1] / 'src/translations/settings-labels.json'
        labels = json.loads(labels_file.read_bytes())
        settings = load_settings()
        panel = settings.SettingsPanel(self.window, self.store, 'uk', labels, welcome_available=True)
        panel.sync_ui()

        self.assertEqual(panel.welcome_key, 'wwii-facts')
        self.assertEqual(self.payloads[-1]['welcomeLabel'], 'Про мод')
        sample_store = SimpleNamespace(sample_fact=lambda language: 'Зразок для ' + language)
        welcome = settings.build_welcome_payload(sample_store, 'uk', labels)
        self.assertEqual(welcome['factSample'], 'Зразок для uk')
        self.assertEqual(welcome['gotIt'], 'Зрозуміло')
        self.assertIn('10 секунд', welcome['intro'])

    def test_failed_save_keeps_pending_change_available_for_retry(self):
        self.panel.on_change({'action': 'enabled', 'value': False})
        self.store.fail = True
        with self.assertLogs('WWIIFacts', level='ERROR'):
            self.panel.apply()
        self.assertTrue(self.store.enabled)
        self.assertTrue(self.payloads[-1]['dirty'])
        self.assertTrue(self.payloads[-1]['error'])
        self.store.fail = False
        self.panel.apply()
        self.assertFalse(self.store.enabled)
        self.assertFalse(self.payloads[-1]['error'])

    def test_new_settings_movie_supports_installed_two_panel_builds(self):
        root = Path(__file__).resolve().parents[3]
        spec = importlib.util.spec_from_file_location('mod_ui', root / 'shared/mod-ui/mod_ui.py')
        bridge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bridge)

        class Window:
            def no_op(self, *args):
                pass

            _populate = _dispose = _SettingsWindow__apply = onSettingsChange = no_op

        class View:
            alias = 'settingsWindow'

            def getDAAPIObject(self):
                return {'url': 'settingsWindow.swf'}

        registry = bridge.SettingsRegistry(Window, View, dict)
        registry.register('frontline.settings', 'frontlineSettings.swf', None)
        registry.register('tankmate.signal', 'tankmateSettings.swf', None)
        self.assertEqual(View().getDAAPIObject()['url'], 'frontlineSettings.swf')
        with patch.dict(sys.modules, {
            'gui.mods.wwii_facts_mod_ui': SimpleNamespace(owner=lambda: SimpleNamespace(
                settings=registry, welcomes=SimpleNamespace(register=lambda *args: None,
                                                            unregister=lambda *args: None))),
            'gui.mods.wwii_facts_store': SimpleNamespace(
                FactStore=Store, get_language=lambda: 'uk', load_catalog=lambda: []),
        }):
            settings = load_settings()
            settings.register('wwii_facts.json')
            self.assertEqual(View().getDAAPIObject()['url'], 'wwiiFactsSettings.swf')
            settings.unregister()
        self.assertEqual(View().getDAAPIObject()['url'], 'frontlineSettings.swf')
