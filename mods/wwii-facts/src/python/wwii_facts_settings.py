"""Stage the display preference in the native Mods settings tab."""

import json
import logging


_LOG = logging.getLogger('WWIIFacts')
_LINK = 'battle.wwii-facts'
_registry = None
_SIZES = (80, 100, 125)
_RESOURCE = 'gui/maps/icons/wwii-facts/settings-labels.json'
_DEFAULT_LABELS = {
    'modsLabel': 'Mods',
    'enabledLabel': 'Show historical facts',
    'sizeLabel': 'Card size',
    'saveErrorLabel': 'Could not save settings.',
}


class SettingsPanel(object):
    def __init__(self, window, store, language, labels):
        self.window = window
        self.store = store
        locale = (language or 'en').lower().replace('_', '-').split('-', 1)[0]
        localized = labels.get(locale, labels.get('en', {}))
        self.labels = dict((key, localized.get(key, default)) for key, default in _DEFAULT_LABELS.items())
        self.saved = self.pending = (store.enabled, store.card_scale)
        self.error = False

    def on_change(self, event):
        action, value, index = event.get('action'), event.get('value'), event.get('index')
        if action == 'enabled' and isinstance(value, bool):
            self.pending = (value, self.pending[1])
            self.error = False
        elif action == 'size' and index in range(len(_SIZES)):
            self.pending = (self.pending[0], _SIZES[int(index)])
            self.error = False
        self.sync_ui()

    def apply(self):
        if self.pending != self.saved:
            try:
                self.store.set_preferences(*self.pending)
            except (IOError, OSError):
                self.error = True
                _LOG.exception('Could not save WWII Facts settings')
            else:
                self.saved = self.pending
                self.error = False
        self.sync_ui()

    def close(self):
        self.pending = self.saved

    def sync_ui(self):
        self.window.flashObject.as_setWwiiFactsSettings(dict(
            self.labels,
            sizeLabels=[u'{}%'.format(scale) for scale in _SIZES],
            enabled=self.pending[0],
            size=_SIZES.index(self.pending[1]),
            dirty=self.pending != self.saved,
            error=self.error))


def _load_labels():
    import ResMgr

    section = ResMgr.openSection(_RESOURCE)
    if section is None:
        return {}
    try:
        labels = json.loads(section.asBinary)
    except (TypeError, ValueError):
        return {}
    return labels if isinstance(labels, dict) else {}


def register(path):
    global _registry
    from gui.mods.wwii_facts_mod_ui import owner
    from gui.mods.wwii_facts_store import FactStore, get_language

    _registry = owner().settings
    # The shared registry picks the first key. This movie supports all three panels,
    # including when an older installation registers one of the other movies.
    _registry.register(_LINK, 'wwiiFactsSettings.swf',
                       lambda window: SettingsPanel(window, FactStore(path, ()), get_language(), _load_labels()))


def unregister():
    global _registry
    if _registry is not None:
        _registry.unregister(_LINK)
        _registry = None
