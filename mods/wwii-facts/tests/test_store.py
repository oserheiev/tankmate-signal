import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / 'python'))

import wwii_facts_store as store


_CATALOG = [
    {'id': 'first', 'source': 'Museum', 'en': 'One', 'ru': 'Один', 'uk': 'Один'},
    {'id': 'second', 'source': 'Archive', 'en': 'Two', 'ru': 'Два', 'uk': 'Два'},
    {'id': 'third', 'source': 'Library', 'en': 'Three', 'ru': 'Три', 'uk': 'Три'},
]


class FactStoreTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'configs' / 'wwii_facts.json'

    def make_store(self, entries=_CATALOG):
        return store.FactStore(str(self.path), entries)

    def write_config(self, value):
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(value), encoding='utf-8')

    def test_rotation_survives_restart_and_uses_each_id_once(self):
        shown = []
        for _ in range(3):
            facts = self.make_store()
            fact_id, _ = facts.next_fact('en')
            facts.record_shown(fact_id)
            shown.append(fact_id)

        self.assertCountEqual(shown, ['first', 'second', 'third'])
        self.assertNotEqual(self.make_store().next_fact('en')[0], shown[-1])

    def test_cycle_boundary_avoids_repeat_when_shuffled_first_matches_last(self):
        with patch.object(store.random, 'shuffle', side_effect=lambda values: values.reverse()):
            facts = self.make_store(_CATALOG[:2])
            self.assertEqual(facts.next_fact('en')[0], 'second')
            facts.record_shown('second')
            self.assertEqual(facts.next_fact('en')[0], 'first')
            facts.record_shown('first')
        with patch.object(store.random, 'shuffle', side_effect=lambda values: None):
            self.assertEqual(self.make_store(_CATALOG[:2]).next_fact('en')[0], 'second')

    def test_selection_and_replay_sample_leave_progress_untouched(self):
        facts = self.make_store()
        fact_id, text = facts.next_fact('en')
        self.assertEqual(facts.sample_fact('en'), 'One')
        self.assertEqual(facts.next_fact('en'), (fact_id, text))
        self.assertFalse(self.path.exists())

    def test_language_choice_keeps_the_same_id_and_falls_back_to_english(self):
        facts = self.make_store(_CATALOG[:1])

        self.assertEqual(facts.next_fact('ru_RU'), ('first', 'Один'))
        self.assertEqual(facts.next_fact('uk-UA'), ('first', 'Один'))
        self.assertEqual(facts.next_fact('de'), ('first', 'One'))
        facts.record_shown('first')
        self.assertEqual(self.make_store(_CATALOG[:1]).next_fact('en'), ('first', 'One'))

    def test_catalog_update_preserves_progress_and_includes_new_ids(self):
        facts = self.make_store()
        shown_id, _ = facts.next_fact('en')
        facts.record_shown(shown_id)
        pending_id, _ = facts.next_fact('en')
        new_entry = {'id': 'new', 'source': 'Archive', 'en': 'New', 'ru': 'Новый', 'uk': 'Новий'}
        updated = [row for row in _CATALOG if row['id'] in (shown_id, pending_id)]
        facts = self.make_store([new_entry] + updated)

        self.assertEqual(facts.next_fact('en')[0], pending_id)
        facts.record_shown(pending_id)
        self.assertEqual(facts.next_fact('en'), ('new', 'New'))

    def test_new_ids_join_when_previous_catalog_was_exhausted(self):
        facts = self.make_store(_CATALOG[:1])
        facts.record_shown(facts.next_fact('en')[0])

        self.assertEqual(self.make_store(_CATALOG[:2]).next_fact('en'), ('second', 'Two'))

    def test_unreadable_config_starts_with_default_settings_and_fresh_rotation(self):
        for value in (b'{invalid JSON', b'[]', b'{"enabled": 0, "rotation": {"remaining": [{}], "seen": null}}'):
            with self.subTest(value=value):
                self.path.parent.mkdir(exist_ok=True)
                self.path.write_bytes(value)
                facts = self.make_store(_CATALOG[:1])

                self.assertTrue(facts.enabled)
                self.assertFalse(facts.replay_sample)
                self.assertEqual(facts.next_fact(None), ('first', 'One'))
                facts.record_shown('first')

    def test_settings_and_rotation_writes_preserve_each_others_changes(self):
        self.write_config({'unrelated': {'keep': True}, 'replay_sample': True})
        settings = self.make_store(_CATALOG[:2])
        runtime = self.make_store(_CATALOG[:2])
        first_id, _ = runtime.next_fact('en')
        runtime.record_shown(first_id)
        second_id, _ = runtime.next_fact('en')
        settings.set_preferences(False, 125)
        self.assertFalse(settings.welcome_read)
        settings.acknowledge_welcome()
        self.assertEqual(self.make_store(_CATALOG[:2]).next_fact('en')[0], second_id)

        runtime.record_shown(second_id)
        reloaded = self.make_store(_CATALOG[:2])
        self.assertFalse(reloaded.enabled)
        self.assertEqual(reloaded.card_scale, 125)
        self.assertTrue(reloaded.replay_sample)
        self.assertTrue(reloaded.welcome_read)
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8'))['unrelated'], {'keep': True})

    def test_failed_config_install_keeps_previous_settings(self):
        facts = self.make_store()
        facts.set_preferences(False, 80)
        rename = store.os.rename

        def fail_temporary_rename(source, target):
            if source.endswith('.tmp'):
                raise OSError('could not replace config')
            rename(source, target)

        with patch.object(store.os, 'rename', side_effect=fail_temporary_rename):
            with self.assertRaises(OSError):
                facts.set_preferences(True, 125)

        self.assertFalse(facts.enabled)
        self.assertFalse(self.make_store().enabled)
        self.assertEqual(self.make_store().card_scale, 80)

    def test_failed_recovery_does_not_replace_valid_backup_with_malformed_config(self):
        self.write_config({'enabled': False, 'card_scale': 80})
        backup = self.path.with_suffix('.json.bak')
        self.path.rename(backup)
        self.path.write_text('{', encoding='utf-8')
        rename = store.os.rename

        def fail_temporary_rename(source, target):
            if source.endswith('.tmp'):
                raise OSError('could not replace config')
            rename(source, target)

        with patch.object(store.os, 'rename', side_effect=fail_temporary_rename):
            with self.assertRaises(OSError):
                self.make_store().set_preferences(True, 125)
        self.assertFalse(self.make_store().enabled)
        self.assertEqual(self.make_store().card_scale, 80)

    def test_card_size_defaults_to_normal_for_missing_or_invalid_values(self):
        self.assertEqual(self.make_store().card_scale, 100)
        for value in (None, True, 80.0, '125', 150, []):
            with self.subTest(value=value):
                self.write_config({'card_scale': value})
                self.assertEqual(self.make_store().card_scale, 100)

    def test_minimum_display_time_defaults_to_ten_and_accepts_larger_integers(self):
        self.assertEqual(self.make_store().min_display_seconds, 10)
        for value, expected in ((8, 10), (10, 10), (16, 16), ('16', 10), (True, 10), (16.5, 10)):
            with self.subTest(value=value):
                self.write_config({'min_display_seconds': value})
                self.assertEqual(self.make_store().min_display_seconds, expected)

    def test_config_initializes_the_minimum_and_preserves_a_custom_value(self):
        self.make_store().set_preferences(True, 100)
        config = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertEqual(config['min_display_seconds'], 10)
        self.write_config({'min_display_seconds': 18})
        self.make_store().set_preferences(False, 80)
        self.assertEqual(self.make_store().min_display_seconds, 18)

    def test_invalid_card_size_preserves_existing_preferences(self):
        facts = self.make_store()
        facts.set_preferences(True, 125)

        with self.assertRaises(ValueError):
            facts.set_preferences(False, 90)

        self.assertTrue(facts.enabled)
        self.assertEqual(facts.card_scale, 125)

    def test_empty_catalog_has_no_facts(self):
        facts = self.make_store([])

        self.assertIsNone(facts.next_fact('en'))
        self.assertIsNone(facts.sample_fact('en'))

    def test_load_catalog_reads_packaged_resource_using_the_client_api(self):
        packaged = {
            'gui/maps/icons/wwii-facts/wwii-facts.json':
                SimpleNamespace(asBinary=json.dumps(_CATALOG).encode('utf-8'))
        }
        with patch.dict(sys.modules, {'ResMgr': SimpleNamespace(openSection=packaged.get)}):
            self.assertEqual(store.load_catalog(), _CATALOG)

    def test_reads_current_client_language(self):
        with patch.dict(sys.modules, {'helpers': SimpleNamespace(getClientLanguage=lambda: 'uk')}):
            self.assertEqual(store.get_language(), 'uk')
