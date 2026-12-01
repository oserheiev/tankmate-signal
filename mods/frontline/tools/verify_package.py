"""Verify a built Frontline package against its source and minimap metadata."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from xml.etree import ElementTree
from zipfile import BadZipFile, ZIP_STORED, ZipFile
import zlib


ROOT = Path(__file__).resolve().parents[1]
MINIMAP = 'res/gui/flash/minimap.swf'
MODULES = {'res/scripts/client/gui/mods/' + module + '.pyc'
           for module in ('mod_frontline', 'frontline_client', 'frontline_model', 'frontline_style')}
ENTRIES = {'meta.xml', MINIMAP} | MODULES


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
        movie = archive.read(MINIMAP)
        body = zlib.decompress(movie[8:])
        if (movie[:3] != b'CWS' or struct.unpack('<I', movie[4:8])[0] != len(body) + 8
                or not all(symbol in body for symbol in (
                    b'minimapUI', b'as_drawFrontline', b'as_setFrontlineEnabled',
                    b'as_setFrontlineSettings', b'as_takeFrontlineDistance', b'as_takeFrontlineStyle',
                    b'DropdownMenu_ScrollingList', b'DropDownListItemRendererSound',
                    b'drawFrontlineRegions'))):
            raise ValueError('Invalid minimap bridge')
        metadata = json.loads((ROOT / 'assets/scaleform/minimap.build.json').read_text(encoding='utf-8'))
        source = (ROOT / 'src/scaleform/MinimapUI.mods.as').read_text(encoding='utf-8').encode('utf-8')
        if (hashlib.sha256(movie).hexdigest() != metadata['asset_sha256']
                or hashlib.sha256(source).hexdigest() != metadata['extension_sha256']):
            raise ValueError('The minimap movie must match its source and build metadata')
        manifest = ElementTree.fromstring(archive.read('meta.xml'))
        version = manifest.findtext('version', '')
        if (manifest.tag != 'root' or manifest.findtext('id') != 'local.frontline'
                or manifest.findtext('name') != 'Frontline'
                or not re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', version)
                or (release_version is not None and version != release_version)):
            raise ValueError('Invalid Frontline manifest or release version')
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
    print(f'Verified Frontline {version} ({args.package})')


if __name__ == '__main__':
    main()
