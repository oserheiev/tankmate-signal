"""Rebuild the Frontline extension against the installed minimap movies."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT.parent / 'tankmate-signal' / 'tools' / 'CompileScaleformUi.java'
SOURCE = ROOT / 'src' / 'scaleform' / 'MinimapUI.mods.as'
OUTPUT = ROOT / 'assets' / 'scaleform' / 'minimap.swf'
IMPORTS = (
    'flash.display.Graphics', 'flash.display.Shape', 'flash.display.Sprite',
    'flash.text.TextField', 'flash.text.TextFormat',
    'net.wg.gui.components.controls.DropdownMenu',
    'scaleform.clik.data.DataProvider', 'scaleform.clik.events.ListEvent',
)


def extract_movies(game_root, work):
    remaining = {'minimap.swf', 'battle.swf'}
    for package in sorted((game_root / 'res' / 'packages').glob('gui*.pkg')):
        with ZipFile(package) as archive:
            for movie in remaining.copy():
                try:
                    content = archive.read('gui/flash/' + movie)
                except KeyError:
                    continue
                (work / movie).write_bytes(content)
                remaining.remove(movie)
    if remaining:
        raise ValueError('Missing client movies: ' + ', '.join(sorted(remaining)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-root', type=Path, required=True)
    parser.add_argument('--ffdec', type=Path, required=True)
    parser.add_argument('--java', default='java')
    args = parser.parse_args()
    ffdec = args.ffdec.resolve()
    extension = SOURCE.read_text(encoding='utf-8')
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='frontline-swf-') as name:
        work = Path(name)
        extract_movies(args.game_root, work)
        minimap, battle = work / 'minimap.swf', work / 'battle.swf'
        subprocess.run([args.java, '-jar', str(ffdec / 'ffdec-cli.jar'), '-selectclass', 'minimapUI',
                        '-export', 'script', str(work / 'source'), str(minimap)], check=True)
        source = work / 'source' / 'scripts' / 'minimapUI.as'
        stock = source.read_text(encoding='utf-8')
        anchor = '   import net.wg.gui.battle.views.minimap.Minimap;'
        end = stock.rfind('   }')
        if anchor not in stock or end < 0 or 'class minimapUI extends Minimap' not in stock:
            raise ValueError('The installed client no longer uses the expected minimap root')
        imports = '\n'.join('   import ' + name + ';' for name in IMPORTS)
        patched = (stock[:end] + extension + '\n' + stock[end:]).replace(anchor, anchor + '\n' + imports)
        source.write_text(patched, encoding='utf-8')
        classpath = ';'.join((str(ffdec / 'ffdec.jar'), str(ffdec / 'lib' / '*')))
        subprocess.run([args.java, '-cp', classpath, str(COMPILER), str(minimap), str(battle), str(source),
                        str(ffdec / 'flashlib' / 'playerglobal32_0.swc'), str(OUTPUT), 'minimapUI'], check=True)
        checksum = lambda content: hashlib.sha256(content).hexdigest()
        metadata = {'stock_minimap_sha256': checksum(minimap.read_bytes()),
                    'battle_swf_sha256': checksum(battle.read_bytes()),
                    'extension_sha256': checksum(extension.encode('utf-8')),
                    'asset_sha256': checksum(OUTPUT.read_bytes()),
                    'compiler': 'FFDec 26.5.0'}
        OUTPUT.with_suffix('.build.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
