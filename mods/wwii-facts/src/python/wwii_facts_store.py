"""Load localized facts and persist only the facts shown in live battles."""

import json
import os
import random
from threading import RLock


_RESOURCE = 'gui/maps/icons/wwii-facts/wwii-facts.json'
_CONFIG_LOCK = RLock()
CARD_SCALES = (80, 100, 125)
DEFAULT_CARD_SCALE = 100
DEFAULT_MIN_DISPLAY_SECONDS = 10

try:
    _STRING_TYPE = basestring
except NameError:
    _STRING_TYPE = str


def load_catalog():
    import ResMgr

    section = ResMgr.openSection(_RESOURCE)
    if section is None:
        return []
    try:
        entries = json.loads(section.asBinary)
    except (TypeError, ValueError):
        return []
    return entries if isinstance(entries, list) else []


def get_language():
    from helpers import getClientLanguage

    return getClientLanguage()


def _read_config_file(path):
    try:
        with open(path, 'rb') as stream:
            config = json.load(stream)
        return config if isinstance(config, dict) else None
    except (IOError, ValueError):
        return None


def _read_config(path):
    config = _read_config_file(path)
    return config if config is not None else (_read_config_file(path + '.bak') or {})


def _write_config(path, config):
    config.setdefault('min_display_seconds', DEFAULT_MIN_DISPLAY_SECONDS)
    directory = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(directory):
        os.makedirs(directory)
    temporary, backup = path + '.tmp', path + '.bak'
    try:
        with open(temporary, 'wb') as stream:
            stream.write((json.dumps(config, indent=2) + '\n').encode('utf-8'))
        moved_original = False
        if os.path.isfile(path):
            # Windows Python 2.7 cannot rename over an existing destination.
            if _read_config_file(path) is None and _read_config_file(backup) is not None:
                os.remove(path)
            else:
                if os.path.isfile(backup):
                    os.remove(backup)
                os.rename(path, backup)
                moved_original = True
        try:
            os.rename(temporary, path)
        except OSError:
            if moved_original:
                os.rename(backup, path)
            raise
        if os.path.isfile(backup):
            try:
                os.remove(backup)
            except OSError:
                pass
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def _text(entry, language):
    locale = (language or 'en').lower().replace('_', '-').split('-', 1)[0]
    translated = entry.get(locale) if locale in ('ru', 'uk') else None
    return translated if isinstance(translated, _STRING_TYPE) and translated else entry['en']


def _valid_card_scale(value):
    return isinstance(value, int) and value in CARD_SCALES


class FactStore(object):
    def __init__(self, path, entries):
        self._path = path
        self._entries = {}
        self._ids = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            fact_id, english = entry.get('id'), entry.get('en')
            if (isinstance(fact_id, _STRING_TYPE) and fact_id and fact_id not in self._entries
                    and isinstance(english, _STRING_TYPE) and english):
                self._ids.append(fact_id)
                self._entries[fact_id] = entry
        self._saved_rotation = None
        self._pending_rotation = None

    @property
    def enabled(self):
        with _CONFIG_LOCK:
            return _read_config(self._path).get('enabled') is not False

    @property
    def replay_sample(self):
        with _CONFIG_LOCK:
            return _read_config(self._path).get('replay_sample') is True

    @property
    def card_scale(self):
        with _CONFIG_LOCK:
            value = _read_config(self._path).get('card_scale')
            return value if _valid_card_scale(value) else DEFAULT_CARD_SCALE

    @property
    def min_display_seconds(self):
        with _CONFIG_LOCK:
            value = _read_config(self._path).get('min_display_seconds')
        if isinstance(value, int) and value >= DEFAULT_MIN_DISPLAY_SECONDS:
            return value
        return DEFAULT_MIN_DISPLAY_SECONDS

    @property
    def welcome_read(self):
        with _CONFIG_LOCK:
            return _read_config(self._path).get('welcome_read') is True

    def acknowledge_welcome(self):
        with _CONFIG_LOCK:
            config = _read_config(self._path)
            config['welcome_read'] = True
            _write_config(self._path, config)

    def set_preferences(self, enabled, card_scale):
        if not _valid_card_scale(card_scale):
            raise ValueError('Unsupported fact card scale: %r' % card_scale)
        with _CONFIG_LOCK:
            config = _read_config(self._path)
            config.update(enabled=bool(enabled), card_scale=card_scale)
            _write_config(self._path, config)

    def sample_fact(self, language):
        if self._ids:
            return _text(self._entries[self._ids[0]], language)
        return None

    def next_fact(self, language):
        if not self._ids:
            return None
        with _CONFIG_LOCK:
            config = _read_config(self._path)
            remaining, _ = self._rotation(config)
            fact_id = remaining[0]
            return fact_id, _text(self._entries[fact_id], language)

    def record_shown(self, fact_id):
        if not isinstance(fact_id, _STRING_TYPE) or fact_id not in self._entries:
            return
        with _CONFIG_LOCK:
            config = _read_config(self._path)
            remaining, shown = self._rotation(config)
            if fact_id not in remaining:
                return
            config['rotation'] = {
                'remaining': [pending for pending in remaining if pending != fact_id],
                'shown': shown + [fact_id],
            }
            _write_config(self._path, config)

    def _rotation(self, config):
        saved = config.get('rotation')
        if not isinstance(saved, dict):
            saved = {}
        if saved == self._saved_rotation:
            return self._pending_rotation

        known = set()
        shown = self._existing_ids(saved.get('shown'), known)
        remaining = self._existing_ids(saved.get('remaining'), known)
        new_ids = [fact_id for fact_id in self._ids if fact_id not in known]
        random.shuffle(new_ids)
        remaining.extend(new_ids)
        if not remaining:
            remaining = list(self._ids)
            random.shuffle(remaining)
            if len(remaining) > 1 and shown and remaining[0] == shown[-1]:
                # Swap with a random later ID so all allowed first choices stay equally likely.
                index = random.randrange(1, len(remaining))
                remaining[0], remaining[index] = remaining[index], remaining[0]
            shown = []

        self._saved_rotation = saved
        self._pending_rotation = (remaining, shown)
        return self._pending_rotation

    def _existing_ids(self, values, known):
        ids = []
        if isinstance(values, list):
            for fact_id in values:
                if isinstance(fact_id, _STRING_TYPE) and fact_id in self._entries and fact_id not in known:
                    known.add(fact_id)
                    ids.append(fact_id)
        return ids
