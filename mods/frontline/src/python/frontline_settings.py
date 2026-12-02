"""Stage Frontline preferences until the native Settings window applies them."""

import logging

from gui.mods.frontline_client import LINE_STYLES, read_settings, write_settings
from gui.mods.frontline_labels import get_labels


_LOG = logging.getLogger('Frontline')
_DISTANCES = (50, 100, 150)


class FrontlineSettings(object):
    welcome_key = 'frontline'

    def __init__(self, window, path, applied, welcome_available=False):
        self.window = window
        self.path = path
        self.applied = applied
        self.welcome_available = welcome_available
        self.labels = get_labels()
        self.saved = self.pending = read_settings(path)
        self.error = False

    def on_change(self, event):
        action, index = event.get('action'), event.get('index')
        choices = {'distance': _DISTANCES, 'style': LINE_STYLES}.get(action)
        if choices is not None and index in range(len(choices)):
            self.pending = self.pending._replace(**{action: choices[int(index)]})
            self.error = False
        self.sync_ui()

    def apply(self):
        if self.pending != self.saved:
            try:
                if write_settings(self.path, self.pending):
                    self.saved = self.pending
                    self.applied(self.saved)
            except (IOError, OSError):
                self.error = True
                _LOG.exception('Could not save Frontline settings')
        self.sync_ui()

    def close(self):
        pass

    def sync_ui(self):
        self.window.flashObject.as_setFrontlineSettings({
            'modsLabel': self.labels['modsLabel'],
            'checkDistanceLabel': self.labels['checkDistance'],
            'lineStyleLabel': self.labels['lineStyle'],
            'saveErrorLabel': self.labels['saveError'],
            'welcomeLabel': self.labels['showWelcome'] if self.welcome_available else '',
            'distanceLabels': [self.labels['distanceFormat'].format(distance=value) for value in _DISTANCES],
            'styleLabels': [self.labels[style] for style in LINE_STYLES],
            'distance': _DISTANCES.index(self.pending.distance),
            'style': LINE_STYLES.index(self.pending.style),
            'dirty': self.pending != self.saved,
            'error': self.error,
        })
