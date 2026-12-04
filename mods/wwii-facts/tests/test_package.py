import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('wwii_facts_verify', ROOT / 'tools/verify_package.py')
VERIFY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFY)


class PackageTests(unittest.TestCase):
    def test_catalog_has_1045_complete_facts(self):
        catalog = (ROOT / 'src/translations/wwii-facts.json').read_bytes()
        self.assertEqual(VERIFY.verify_catalog(catalog), 1045)

    def test_catalog_entries_can_omit_sources(self):
        fact = {'id': 'example', 'en': 'One fact.', 'ru': 'Один факт.', 'uk': 'Один факт.'}
        self.assertEqual(VERIFY.verify_catalog(json.dumps([fact])), 1)

    def test_different_ids_cannot_repeat_the_same_fact(self):
        fact = {'id': 'example', 'en': 'One fact.', 'ru': 'Один факт.', 'uk': 'Один факт.'}
        repeated = dict(fact, id='repeated', en='  One Fact!  ')
        with self.assertRaisesRegex(ValueError, 'Duplicate translation'):
            VERIFY.verify_catalog(json.dumps([fact, repeated]))

    def test_local_header_must_match_central_header(self):
        manifest = '<root><id>local.wwii-facts</id><name>WWII Facts</name><version>0.1.0</version></root>'
        with tempfile.TemporaryDirectory() as working:
            path = Path(working) / 'wwii-facts.wotmod'
            with ZipFile(path, 'w') as archive:
                archive.writestr('meta.xml', manifest)
                archive.write(VERIFY.SHARED_ASSETS / 'settings-window.swf', VERIFY.SETTINGS)
                archive.write(VERIFY.SHARED_ASSETS / 'welcome-dialog.swf', VERIFY.WELCOME)
                archive.write(ROOT / 'src/translations/wwii-facts.json', VERIFY.CATALOG)
                archive.write(ROOT / 'src/translations/settings-labels.json', VERIFY.LABELS)
                archive.write(ROOT / 'assets/fonts/wwii_facts.font', VERIFY.FONT)
                archive.write(ROOT / 'assets/hud/card-shade.png', VERIFY.SHADE)
                for module in VERIFY.MODULES:
                    archive.writestr(module, b'\x03\xf3\r\n\x00\x00\x00\x00bytecode')
            self.assertEqual(VERIFY.verify_package(path, '0.1.0'), '0.1.0')
            with path.open('r+b') as stream:
                stream.seek(8)
                stream.write(struct.pack('<H', 8))
            with self.assertRaisesRegex(ValueError, 'Invalid stored ZIP entry'):
                VERIFY.verify_package(path)
