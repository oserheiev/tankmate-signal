"""Verify the WWII Facts catalog, Settings movie, and stored package entries."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from urllib.parse import urlparse
from xml.etree import ElementTree
from zipfile import BadZipFile, ZIP_STORED, ZipFile
import zlib


ROOT = Path(__file__).resolve().parents[1]
CATALOG = 'res/gui/maps/icons/wwii-facts/wwii-facts.json'
LABELS = 'res/gui/maps/icons/wwii-facts/settings-labels.json'
FONT = 'res/system/fonts/wwii_facts.font'
SHADE = 'res/gui/maps/icons/wwii-facts/card-shade.png'
SETTINGS = 'res/gui/flash/wwiiFactsSettings.swf'
WELCOME = 'res/gui/flash/wwiiFactsWelcome.swf'
SHARED_ASSETS = ROOT.parent / 'tankmate-signal/assets/scaleform'
MODULES = {'res/scripts/client/gui/mods/' + module + '.pyc' for module in (
    'mod_wwii_facts', 'wwii_facts_hud', 'wwii_facts_store', 'wwii_facts_settings', 'wwii_facts_mod_ui')}
ENTRIES = {'meta.xml', CATALOG, FONT, LABELS, SETTINGS, SHADE, WELCOME} | MODULES


def verify_catalog(content):
    catalog = json.loads(content)
    if not isinstance(catalog, list) or not catalog:
        raise ValueError('The fact catalog must be a nonempty array')
    ids = set()
    translations = {language: set() for language in ('en', 'ru', 'uk')}
    fields = {'id', *translations}
    for row in catalog:
        if not isinstance(row, dict) or set(row) - {'source'} != fields:
            raise ValueError('Invalid fact catalog entry')
        if any(not isinstance(value, str) or not value.strip() for value in row.values()):
            raise ValueError('Every fact requires an ID and three translations')
        fact_id = row['id']
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', fact_id) or fact_id in ids:
            raise ValueError('Invalid or duplicate fact ID: ' + fact_id)
        ids.add(fact_id)
        if 'source' in row:
            source = urlparse(row['source'])
            if source.scheme != 'https' or not source.netloc:
                raise ValueError('Invalid fact source: ' + fact_id)
        for language, seen in translations.items():
            text = ' '.join(row[language].casefold().split()).rstrip('.!?')
            if text in seen:
                raise ValueError('Duplicate translation (%s): %s' % (language, fact_id))
            seen.add(text)
    return len(catalog)


def verify_package(path, release_version=None):
    with Path(path).open('rb') as stream, ZipFile(stream) as archive:
        if set(archive.namelist()) != ENTRIES or len(archive.infolist()) != len(ENTRIES):
            raise ValueError('Unexpected archive entries')
        for entry in archive.infolist():
            stream.seek(entry.header_offset)
            signature, _, flags, method, _, _, crc, packed, unpacked = struct.unpack(
                '<4sHHHHHIII', stream.read(26))
            if (signature != b'PK\x03\x04' or flags or entry.flag_bits or
                    method != ZIP_STORED or entry.compress_type != ZIP_STORED or
                    crc != entry.CRC or not entry.file_size or
                    packed != entry.compress_size or unpacked != entry.file_size or packed != unpacked):
                raise ValueError('Invalid stored ZIP entry: ' + entry.filename)
        if archive.testzip() is not None:
            raise ValueError('ZIP integrity check failed')
        for module in MODULES:
            if not archive.read(module).startswith(b'\x03\xf3\r\n\x00\x00\x00\x00'):
                raise ValueError('Invalid Python 2.7 bytecode: ' + module)
        catalog = archive.read(CATALOG)
        if catalog != (ROOT / 'src/translations/wwii-facts.json').read_bytes():
            raise ValueError('Packaged facts differ from the source catalog')
        verify_catalog(catalog)
        if archive.read(LABELS) != (ROOT / 'src/translations/settings-labels.json').read_bytes():
            raise ValueError('Packaged settings translations differ from the source catalog')
        if archive.read(FONT) != (ROOT / 'assets/fonts/wwii_facts.font').read_bytes():
            raise ValueError('Packaged font definition differs from the source asset')
        shade = archive.read(SHADE)
        if not shade.startswith(b'\x89PNG\r\n\x1a\n') or shade != (ROOT / 'assets/hud/card-shade.png').read_bytes():
            raise ValueError('Invalid card shade texture')
        for entry, name, markers in (
                (SETTINGS, 'settings-window', (b'as_setWwiiFactsSettings', b'wwiiFactsWelcome')),
                (WELCOME, 'welcome-dialog', (b'as_setTankmateWelcome', b'buildFactPreview'))):
            movie = archive.read(entry)
            metadata = json.loads((SHARED_ASSETS / (name + '.build.json')).read_text(encoding='utf-8'))
            if (not movie.startswith(b'CWS') or hashlib.sha256(movie).hexdigest() != metadata['asset_sha256']
                    or not all(marker in zlib.decompress(movie[8:]) for marker in markers)):
                raise ValueError('Invalid shared movie: ' + name)
        manifest = ElementTree.fromstring(archive.read('meta.xml'))
        version = manifest.findtext('version', '')
        if (manifest.tag != 'root' or manifest.findtext('id') != 'local.wwii-facts'
                or manifest.findtext('name') != 'WWII Facts'
                or not re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', version)
                or (release_version is not None and version != release_version)):
            raise ValueError('Invalid WWII Facts manifest or release version')
        return version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--release-version')
    args = parser.parse_args()
    try:
        version = verify_package(args.package, args.release_version)
    except (OSError, ValueError, BadZipFile, ElementTree.ParseError, struct.error, zlib.error, KeyError) as error:
        parser.exit(1, f'Package verification failed: {error}\n')
    print(f'Verified WWII Facts {version} ({args.package})')


if __name__ == '__main__':
    main()
