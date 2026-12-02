import struct
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from verify_package import LABELS, MINIMAP, MODULES, SETTINGS, SHARED_ASSETS, WELCOME, WELCOME_MAP, verify_package


class PackageTests(unittest.TestCase):
    def test_inconsistent_local_header_is_rejected(self):
        manifest = '<root><id>local.frontline</id><name>Frontline</name><version>0.1.0</version></root>'
        with tempfile.TemporaryDirectory() as working:
            path = Path(working) / 'frontline.wotmod'
            with ZipFile(path, 'w') as archive:
                archive.writestr('meta.xml', manifest)
                archive.write(ROOT / 'assets' / 'scaleform' / 'minimap.swf', MINIMAP)
                archive.write(SHARED_ASSETS / 'settings-window.swf', SETTINGS)
                archive.write(SHARED_ASSETS / 'welcome-dialog.swf', WELCOME)
                archive.write(ROOT / 'assets/welcome/prokhorovka-battle.png', WELCOME_MAP)
                archive.write(ROOT / 'src/translations/frontline-labels.json', LABELS)
                for module in MODULES:
                    archive.writestr(module, b'\x03\xf3\r\n\x00\x00\x00\x00bytecode')
            self.assertEqual(verify_package(path), '0.1.0')
            with path.open('r+b') as stream:
                stream.seek(18)
                stream.write(struct.pack('<I', len(manifest) - 1))
            with self.assertRaisesRegex(ValueError, 'Invalid stored ZIP entry'):
                verify_package(path)
