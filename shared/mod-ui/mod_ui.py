"""Own the native Settings bridge and the classic Garage welcome queue."""

import logging
import sys
from types import ModuleType


_LOG = logging.getLogger('NativeModUI')
_WELCOME_ALIAS = 'localModsWelcome'
_SHARED_KEY = 'gui.mods._native_mod_ui_v1'


class WelcomeQueue(object):
    def __init__(self):
        self.active = None
        self._entries = {}
        self._shown = set()
        self._requested = []
        self.active_requested = False

    def register(self, key, acknowledged, priority):
        self._entries[key] = (priority, acknowledged)

    def unregister(self, key):
        self._entries.pop(key, None)
        if key in self._requested:
            self._requested.remove(key)
        if self.active == key:
            self.active = None
            self.active_requested = False

    def request(self, key):
        if key in self._entries and key != self.active and key not in self._requested:
            self._requested.append(key)

    def has_request(self):
        return bool(self._requested)

    def pending(self):
        return self._requested + [
            key for key, entry in sorted(self._entries.items(), key=lambda item: (item[1][0], item[0]))
            if key != self.active and key not in self._requested and key not in self._shown and not entry[1]()]

    def next(self):
        candidates = self.pending() if self.active is None else ()
        if candidates:
            self.active = candidates[0]
            self.active_requested = self.active in self._requested
            if self.active_requested:
                self._requested.remove(self.active)
            return self.active
        return None

    def finish(self, key):
        if self.active == key:
            self._shown.add(key)
            self.active = None
            self.active_requested = False


class SettingsRegistry(object):
    def __init__(self, window_class, view_class, convert, request_welcome=None):
        self._window_class = window_class
        self._view_class = view_class
        self._convert = convert
        self._request_welcome = request_welcome
        self._registrations = {}
        self._windows = {}
        self._hooks = {}

    def register(self, key, movie, panel):
        if not self._registrations:
            self._install()
        self._registrations[key] = (movie, panel)

    def unregister(self, key):
        self._registrations.pop(key, None)
        for panels in self._windows.values():
            panel = panels.pop(key, None)
            if panel is not None:
                panel.close()
        if not self._registrations:
            for name, (original, hook) in self._hooks.items():
                cls = self._view_class if name == 'getDAAPIObject' else self._window_class
                current = getattr(cls, name)
                if getattr(current, 'im_func', current) is hook:
                    setattr(cls, name, original)
            self._hooks.clear()
            self._windows.clear()

    def _install(self):
        originals = dict((name, getattr(self._window_class, name)) for name in (
            '_populate', '_dispose', '_SettingsWindow__apply', 'onSettingsChange'))
        original_asset = self._view_class.getDAAPIObject

        def asset(view):
            result = original_asset(view)
            if view.alias == 'settingsWindow' and self._registrations:
                result = dict(result, url=self._registrations[sorted(self._registrations)[0]][0])
            return result

        def populate(window, *args, **kwargs):
            result = originals['_populate'](window, *args, **kwargs)
            panels = self._windows[window] = {}
            for key, (_, create) in sorted(self._registrations.items()):
                panel = panels[key] = create(window)
                panel.sync_ui()
            return result

        def dispose(window, *args, **kwargs):
            panels = self._windows.pop(window, {})
            try:
                for panel in panels.values():
                    panel.close()
            except Exception:
                _LOG.exception('Could not close the mod settings')
            return originals['_dispose'](window, *args, **kwargs)

        def apply(window, *args, **kwargs):
            for key, panel in sorted(self._windows.get(window, {}).items()):
                try:
                    panel.apply()
                except Exception:
                    _LOG.exception('Could not apply %s', key)
            return originals['_SettingsWindow__apply'](window, *args, **kwargs)

        def preview(window, name, value):
            if name in self._registrations:
                panel = self._windows.get(window, {}).get(name)
                if panel is not None:
                    event = self._convert(value)
                    if event.get('action') == 'show_welcome':
                        key = getattr(panel, 'welcome_key', None)
                        if key is not None and self._request_welcome is not None:
                            self._request_welcome(key)
                    else:
                        panel.on_change(event)
                return
            return originals['onSettingsChange'](window, name, value)

        for name, hook in (('_populate', populate), ('_dispose', dispose),
                           ('_SettingsWindow__apply', apply), ('onSettingsChange', preview),
                           ('getDAAPIObject', asset)):
            cls = self._view_class if name == 'getDAAPIObject' else self._window_class
            self._hooks[name] = (getattr(cls, name), hook)
            setattr(cls, name, hook)


class ClassicWelcomes(object):
    def __init__(self):
        import BigWorld
        self._clock = BigWorld
        self._queue = WelcomeQueue()
        self._entries = {}
        self._view = None
        self._factory = None
        self._timer = None
        self._deadline = None

    def register(self, key, priority, movie, acknowledged, acknowledge, payload):
        self._entries[key] = (movie, acknowledge, payload, acknowledged)
        self._queue.register(key, acknowledged, priority)
        self._schedule()

    def displayed(self):
        return self._view is not None

    def can_reopen(self):
        return self._garage_app() is not None

    def request(self, key):
        if self.can_reopen():
            self._queue.request(key)
            self._schedule()

    def unregister(self, key):
        if self._queue.active == key and self._view is not None:
            view, self._view = self._view, None
            view.destroy()
        self._queue.unregister(key)
        self._entries.pop(key, None)
        if not self._entries:
            if self._timer is not None:
                self._clock.cancelCallback(self._timer)
                self._timer = None
            self._remove_view()

    def _schedule(self):
        waiting = self._queue.active is not None and self._view is None
        if self._timer is None and (waiting or self._queue.pending()):
            self._timer = self._clock.callback(0.35, self._tick)

    def _remove_view(self):
        if self._factory is not None:
            self._factory.removeSettings(_WELCOME_ALIAS)
            self._factory = None

    def _tick(self):
        import Windowing
        from gui.Scaleform.framework.managers.loaders import SFViewLoadParams

        self._timer = None
        try:
            if self._view is not None:
                return
            key = self._queue.active
            if key is not None:
                if self._clock.time() < self._deadline:
                    return
                _LOG.warning('Timed out opening welcome for %s', key)
                self._queue.finish(key)
            app = self._garage_app()
            if (app is None or (app.isModalViewShown() and not self._queue.has_request()) or
                    not self._clock.isWindowVisible() or not Windowing.isWindowAccessible()):
                return
            key = self._queue.next()
            if key is not None:
                self._deadline = self._clock.time() + 10.0
                self._register_view(key, *self._entries[key])
                app.loadView(SFViewLoadParams(_WELCOME_ALIAS))
        except Exception:
            _LOG.exception('Could not open the classic welcome')
            self._queue.finish(self._queue.active)
        finally:
            self._schedule()

    @staticmethod
    def _garage_app():
        from frameworks.wulf import WindowLayer
        from gui.app_loader.settings import APP_NAME_SPACE
        from gui.Scaleform.daapi.settings.views import VIEW_ALIAS
        from gui.shared.personality import ServicesLocator

        loader = ServicesLocator.appLoader
        if loader.getApp(APP_NAME_SPACE.SF_BATTLE) is not None:
            return None
        app = loader.getApp(APP_NAME_SPACE.SF_LOBBY)
        if app is not None and app.containerManager is not None:
            view = app.containerManager.getView(WindowLayer.SUB_VIEW)
            if view is not None and view.alias in (VIEW_ALIAS.LOBBY_HANGAR, VIEW_ALIAS.LEGACY_LOBBY_HANGAR):
                return app
        return None

    def _register_view(self, key, movie, acknowledge, payload, acknowledged):
        from frameworks.wulf import WindowLayer
        from gui.Scaleform.daapi.view.dialogs.SimpleDialog import SimpleDialog
        from gui.Scaleform.framework import GroupedViewSettings, ScopeTemplates
        from helpers import dependency
        from skeletons.gui.impl import IGuiLoader

        self._remove_view()
        owner = self
        reopened = self._queue.active_requested

        class ModWelcome(SimpleDialog):
            def __init__(self, **kwargs):
                self._content = payload()
                buttons = [{'id': 'submit', 'label': self._content['gotIt'], 'focused': True}]
                SimpleDialog.__init__(self, '', self._content['title'], buttons, lambda unused: None,
                                      ScopeTemplates.DEFAULT_SCOPE, 0, **kwargs)

            def _populate(self):
                SimpleDialog._populate(self)
                if owner._queue.active != key:
                    self.destroy()
                    return
                owner._view = self
                try:
                    self.flashObject.as_setTankmateWelcome(self._content)
                    _LOG.info('Opened classic welcome for %s', key)
                except Exception:
                    _LOG.exception('Could not display the welcome for %s', key)
                    self.destroy()

            def onButtonClick(self, button_id):
                if button_id == 'submit' and ((reopened and acknowledged()) or acknowledge()):
                    self.destroy()

            def _dispose(self):
                if owner._view is self:
                    owner._view = None
                    owner._queue.finish(key)
                try:
                    SimpleDialog._dispose(self)
                finally:
                    owner._schedule()

        factory = dependency.instance(IGuiLoader).entitiesFactory
        factory.addSettings(GroupedViewSettings(_WELCOME_ALIAS, ModWelcome, movie, WindowLayer.TOP_WINDOW,
                                                '', None, ScopeTemplates.DYNAMIC_SCOPE,
                                                isModal=True, canDrag=False))
        self._factory = factory


def owner():
    shared = sys.modules.get(_SHARED_KEY)
    if shared is None:
        from gui.Scaleform.daapi.view.common.settings.SettingsWindow import SettingsWindow
        from gui.Scaleform.framework import GroupedViewSettings
        from gui.shared.utils import flashObject2Dict
        shared = ModuleType(_SHARED_KEY)
        shared.welcomes = ClassicWelcomes()
        shared.settings = SettingsRegistry(SettingsWindow, GroupedViewSettings, flashObject2Dict,
                                           shared.welcomes.request)
        sys.modules[_SHARED_KEY] = shared
    return shared
