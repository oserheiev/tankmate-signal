"""Show one historical fact when the Random Battle HUD becomes visible."""

import logging
import os

import BattleReplay
import BigWorld
import Windowing
from constants import ARENA_BONUS_TYPE, ARENA_GUI_TYPE, ARENA_PERIOD
from ReplayEvents import g_replayEvents
from gui.Scaleform.daapi.view.battle.classic.page import ClassicPage
from gui.Scaleform.genConsts.BATTLE_VIEW_ALIASES import BATTLE_VIEW_ALIASES
from gui.mods.wwii_facts_hud import FactCard, get_hud_scale
from gui.mods.wwii_facts_store import FactStore, get_language, load_catalog


_LOG = logging.getLogger('WWII Facts')
_CONFIG = os.path.join('mods', 'configs', 'wwii_facts.json')
_RANDOM_RULES = ('ctf', 'domination', 'assault')
_HUD_PERIODS = (ARENA_PERIOD.WAITING, ARENA_PERIOD.PREBATTLE, ARENA_PERIOD.BATTLE)
_FADE_SECONDS = 1.0
_FADE_FRAME_INTERVAL = 1.0 / 60.0
_AMMO_PANEL = BATTLE_VIEW_ALIASES.CONSUMABLES_PANEL
_ACTIVE = {}
_ORIGINALS = {}
_settings = None
_replay_message_until = 0.0


def _on_replay_message(message, args):
    global _replay_message_until
    # Stock vehicle messages stay for two seconds and fade out over one second.
    _replay_message_until = BigWorld.time() + 3.0


def _on_window_accessibility_changed(accessible):
    if not accessible:
        now = BigWorld.time()
        for battle in _ACTIVE.values():
            battle.pause(now)


class BattleFact(object):
    def __init__(self, view):
        self.view = view
        self.callback = None
        self.store = None
        self.card = None
        self.fact_id = None
        self.counted = False
        self.enabled = None
        self.replay_sample = False
        self.remaining = 0.0
        self.deadline = None
        self.fade_started = None

    def schedule(self, delay=0.1):
        self.callback = BigWorld.callback(delay, self.tick)

    def stop(self):
        if self.callback is not None:
            BigWorld.cancelCallback(self.callback)
            self.callback = None
        self.pause(BigWorld.time())

    def pause(self, now):
        if self.deadline is not None:
            self.remaining = min(self.remaining, max(0.0, self.deadline - now))
            self.deadline = None
        if self.card is not None:
            self.card.hide()

    def set_enabled(self, enabled):
        was_disabled = self.enabled is False
        self.enabled = enabled
        if not enabled:
            self.stop()
        elif was_disabled:
            self.schedule()

    def tick(self):
        self.callback = None
        try:
            delay = self.refresh()
            if delay is not None:
                self.schedule(delay)
        except Exception:
            _LOG.exception('Could not update the historical fact card')
            self.stop()

    def _opacity(self, period, now):
        if period != ARENA_PERIOD.BATTLE:
            self.fade_started = None
            return 1.0
        if self.fade_started is None:
            if self.deadline is None:
                # The window may have been hidden when the countdown ended.
                return 1.0 if self.remaining > 0 else 0.0
            if now < self.deadline:
                return 1.0
            self.fade_started = now
        return max(0.0, 1.0 - (now - self.fade_started) / _FADE_SECONDS)

    def refresh(self):
        now = BigWorld.time()
        view = self.view
        visitor = view.sessionProvider.arenaVisitor
        arena_type = visitor.getArenaType() if visitor is not None else None
        if arena_type is None:
            return 0.1
        if (visitor.getArenaGuiType() != ARENA_GUI_TYPE.RANDOM
                or visitor.getArenaBonusType() != ARENA_BONUS_TYPE.REGULAR
                or arena_type.gameplayName not in _RANDOM_RULES):
            return None

        replay = BattleReplay.g_replayCtrl if BattleReplay.isPlaying() else None
        period = replay.getArenaPeriod() if replay is not None else visitor.getArenaPeriod()
        if period == ARENA_PERIOD.AFTERBATTLE:
            self.pause(now)
            return None

        if self.store is None:
            self.store = FactStore(_CONFIG, load_catalog())
            self.remaining = self.store.min_display_seconds
            if self.enabled is None:
                self.enabled = self.store.enabled
            self.replay_sample = replay is not None and self.store.replay_sample
        if self.enabled is False or (replay is not None and not self.replay_sample):
            return None

        opacity = self._opacity(period, now)
        if opacity <= 0:
            self.pause(now)
            return None

        if not (period in _HUD_PERIODS
                and (replay is None or not replay.isTimeWarpInProgress)
                and BigWorld.isWindowVisible() and Windowing.isWindowAccessible()
                and view._isDAAPIInited() and not view._isBattleLoading
                and view.isGuiVisible() and view.getComponent(_AMMO_PANEL) is not None
                and view.as_isComponentVisibleS(_AMMO_PANEL)):
            self.pause(now)
            return 0.1

        if self.card is None:
            language = get_language()
            if replay:
                message = self.store.sample_fact(language)
            else:
                selected = self.store.next_fact(language)
                if selected is None:
                    return None
                self.fact_id, message = selected
            if not message:
                return None
            self.card = FactCard(message, self.store.card_scale)

        reserve_help = replay is not None and now < _replay_message_until
        if self.card.show(get_hud_scale(view), reserve_help, opacity):
            if self.deadline is None:
                self.deadline = now + self.remaining
            if not self.counted and replay is None:
                self.counted = True
                self.store.record_shown(self.fact_id)
        else:
            self.pause(now)
        return _FADE_FRAME_INTERVAL if self.fade_started is not None else 0.1


def _populate(view):
    result = _ORIGINALS['_populate'][0](view)
    battle = _ACTIVE.get(view)
    if battle is None:
        battle = _ACTIVE[view] = BattleFact(view)
        battle.schedule()
    return result


def _dispose(view):
    battle = _ACTIVE.pop(view, None)
    try:
        if battle is not None:
            battle.stop()
    except Exception:
        _LOG.exception('Could not remove the historical fact card')
    return _ORIGINALS['_dispose'][0](view)


def _install_hud():
    if _ORIGINALS:
        return
    for name, hook in (('_populate', _populate), ('_dispose', _dispose)):
        _ORIGINALS[name] = (getattr(ClassicPage, name), name in ClassicPage.__dict__)
        setattr(ClassicPage, name, hook)
    g_replayEvents.onWatcherNotify += _on_replay_message
    Windowing.addWindowAccessibilitynHandler(_on_window_accessibility_changed)


def _uninstall_hud():
    global _replay_message_until
    if _ORIGINALS:
        g_replayEvents.onWatcherNotify -= _on_replay_message
        Windowing.removeWindowAccessibilityHandler(_on_window_accessibility_changed)
    _replay_message_until = 0.0
    for battle in _ACTIVE.values():
        battle.stop()
    _ACTIVE.clear()
    for name, hook in (('_populate', _populate), ('_dispose', _dispose)):
        current = getattr(ClassicPage, name)
        if getattr(current, 'im_func', current) is hook:
            original, owned = _ORIGINALS[name]
            if owned:
                setattr(ClassicPage, name, getattr(original, 'im_func', original))
            else:
                delattr(ClassicPage, name)
    _ORIGINALS.clear()


def _apply_enabled(enabled):
    for battle in _ACTIVE.values():
        battle.set_enabled(enabled)


def init():
    global _settings
    _install_hud()
    if _settings is None:
        try:
            from gui.mods import wwii_facts_settings
            wwii_facts_settings.register(_CONFIG, _apply_enabled)
            _settings = wwii_facts_settings
        except Exception:
            _LOG.exception('Could not register the native WWII Facts settings')


def fini():
    global _settings
    try:
        if _settings is not None:
            _settings.unregister()
            _settings = None
    finally:
        _uninstall_hud()
