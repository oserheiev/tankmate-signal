"""Stage the display preference in the native Mods settings tab."""

import json
import logging


_LOG = logging.getLogger('WWIIFacts')
_LINK = 'battle.wwii-facts'
_WELCOME = 'wwii-facts'
_ui = None
_SIZES = (80, 100, 125)
_RESOURCE = 'gui/maps/icons/wwii-facts/settings-labels.json'
_DEFAULT_LABELS = {
    'modsLabel': 'Mods',
    'enabledLabel': 'Enable mod',
    'sizeLabel': 'Card size',
    'saveErrorLabel': 'Could not save settings.',
    'showWelcome': 'About this mod',
    'gotIt': 'Got it',
    'intro': 'Once the battle HUD is ready, a WWII fact appears above the ammunition and equipment bar for 10 seconds.',
    'details': 'Available in Standard, Encounter, and Assault Random Battles. Use Settings > Mods > WWII Facts to change the card size or turn the mod off.',
    'sampleLabel': 'Example fact',
}


def _localized_labels(language, labels):
    locale = (language or 'en').lower().replace('_', '-').split('-', 1)[0]
    localized = labels.get(locale, labels.get('en', {}))
    return dict((key, localized.get(key, default)) for key, default in _DEFAULT_LABELS.items())


def build_welcome_payload(store, language, labels):
    strings = _localized_labels(language, labels)
    return dict(title='WWII Facts', gotIt=strings['gotIt'], intro=strings['intro'],
                details=strings['details'], sampleLabel=strings['sampleLabel'],
                factSample=store.sample_fact(language) or '')


class SettingsPanel(object):
    welcome_key = _WELCOME

    def __init__(self, window, store, language, labels, welcome_available=False, apply_enabled=None):
        self.window = window
        self.store = store
        self.labels = _localized_labels(language, labels)
        self.welcome_available = welcome_available
        self.apply_enabled = apply_enabled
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
                enabled_changed = self.saved[0] != self.pending[0]
                self.saved = self.pending
                self.error = False
                if enabled_changed and self.apply_enabled is not None:
                    self.apply_enabled(self.saved[0])
        self.sync_ui()

    def close(self):
        self.pending = self.saved

    def sync_ui(self):
        self.window.flashObject.as_setWwiiFactsSettings(dict(
            modsLabel=self.labels['modsLabel'], enabledLabel=self.labels['enabledLabel'],
            sizeLabel=self.labels['sizeLabel'], saveErrorLabel=self.labels['saveErrorLabel'],
            welcomeLabel=self.labels['showWelcome'] if self.welcome_available else '',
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


def register(path, apply_enabled=None):
    global _ui
    from gui.mods.wwii_facts_mod_ui import owner
    from gui.mods.wwii_facts_store import FactStore, get_language, load_catalog

    _ui = owner()
    store = FactStore(path, ())

    def save_welcome():
        try:
            store.acknowledge_welcome()
        except (IOError, OSError):
            _LOG.exception('Could not save the WWII Facts welcome acknowledgement')
            return False
        return True

    def welcome_payload():
        return build_welcome_payload(FactStore(path, load_catalog()), get_language(), _load_labels())

    def register_welcome():
        _ui.welcomes.register(_WELCOME, 30, 'wwiiFactsWelcome.swf',
                              lambda: not store.enabled or store.welcome_read, save_welcome, welcome_payload)

    def update_enabled(enabled):
        if apply_enabled is not None:
            apply_enabled(enabled)
        if enabled:
            register_welcome()

    _ui.settings.register(_LINK, 'wwiiFactsSettings.swf',
                          lambda window: SettingsPanel(window, store, get_language(), _load_labels(),
                                                       _ui.welcomes.can_reopen(), update_enabled))
    register_welcome()


def unregister():
    global _ui
    if _ui is not None:
        _ui.settings.unregister(_LINK)
        _ui.welcomes.unregister(_WELCOME)
        _ui = None
