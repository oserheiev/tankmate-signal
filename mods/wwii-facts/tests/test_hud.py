import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


SOURCE = Path(__file__).resolve().parents[1] / 'src' / 'python'


def load_module(name, stubs):
    path = SOURCE / (name + '.py')
    if not path.is_file():
        raise AssertionError('The %s module is missing' % name)
    with patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class BattleHudTest(unittest.TestCase):
    def setUp(self):
        self.shown = []
        self.recorded = []
        self.drawn = []
        self.replay = False
        self.replay_period = 2
        self.warping = False
        self.gameplay = 'ctf'
        self.gui_type = 1
        self.bonus = 1
        self.period = 2
        self.now = 10
        self.enabled = True
        self.min_display_seconds = 10
        self.replay_sample = False
        self.scale = 125
        self.visible = True
        self.window_visible = True
        self.accessible = True
        self.accessibility_handlers = []
        self.ready = True
        self.registered = True
        self.loading = False
        self.callbacks = {}
        self.next_callback = 0
        self.message_room_reserved = []
        self.opacities = []

        class WatcherNotify(list):
            def __iadd__(event, callback):
                event.append(callback)
                return event

            def __isub__(event, callback):
                event.remove(callback)
                return event

        self.watcher = WatcherNotify()

        class ClassicPage:
            def _populate(page):
                pass

            def _dispose(page):
                pass

            def _isDAAPIInited(page):
                return True

            def isGuiVisible(page):
                return self.visible

            def getComponent(page, alias):
                self.assertEqual('consumablesPanel', alias)
                return object() if self.registered else None

            def as_isComponentVisibleS(page, alias):
                self.assertTrue(self.registered)
                self.assertEqual('consumablesPanel', alias)
                return self.ready

        class Store:
            def __init__(store, path, catalog):
                store.enabled = self.enabled
                store.replay_sample = self.replay_sample
                store.card_scale = self.scale
                store.min_display_seconds = self.min_display_seconds

            def next_fact(store, language):
                if self.recorded:
                    return 'f2', 'Second live fact'
                return 'f1', 'First live fact'

            def sample_fact(store, language):
                return 'Fixed replay sample'

            def record_shown(store, fact):
                self.recorded.append(fact)

        class Card:
            def __init__(card, message, scale):
                card.text = message
                card.scale = scale

            def show(card, hud_scale, reserve_replay_help=False, opacity=1.0):
                self.message_room_reserved.append(reserve_replay_help)
                self.shown.append((card.text, card.scale))
                self.drawn[:] = [card.text]
                self.opacities.append(opacity)
                return True

            def hide(card):
                self.drawn.clear()

        visitor = types.SimpleNamespace(
            getArenaGuiType=lambda: self.gui_type,
            getArenaBonusType=lambda: self.bonus,
            getArenaPeriod=lambda: self.period,
            getArenaType=lambda: types.SimpleNamespace(gameplayName=self.gameplay),
        )
        self.page = ClassicPage()
        type(self.page)._isBattleLoading = property(lambda page: self.loading)
        self.page.sessionProvider = types.SimpleNamespace(arenaVisitor=visitor)
        self.page.app = types.SimpleNamespace()
        self.mod = load_module('mod_wwii_facts', {
            'BattleReplay': types.SimpleNamespace(isPlaying=lambda: self.replay, g_replayCtrl=self),
            'BigWorld': types.SimpleNamespace(callback=self.schedule, cancelCallback=self.callbacks.pop,
                                              time=lambda: self.now,
                                              isWindowVisible=lambda: self.window_visible),
            'Windowing': types.SimpleNamespace(isWindowAccessible=lambda: self.accessible,
                                               addWindowAccessibilitynHandler=self.accessibility_handlers.append,
                                               removeWindowAccessibilityHandler=self.accessibility_handlers.remove),
            'ReplayEvents': types.SimpleNamespace(g_replayEvents=types.SimpleNamespace(onWatcherNotify=self.watcher)),
            'constants': types.SimpleNamespace(ARENA_BONUS_TYPE=types.SimpleNamespace(REGULAR=1),
                                               ARENA_GUI_TYPE=types.SimpleNamespace(RANDOM=1),
                                               ARENA_PERIOD=types.SimpleNamespace(IDLE=0, WAITING=1,
                                                                                 PREBATTLE=2, BATTLE=3, AFTERBATTLE=4)),
            'gui.Scaleform.daapi.view.battle.classic.page': types.SimpleNamespace(ClassicPage=ClassicPage),
            'gui.Scaleform.genConsts.BATTLE_VIEW_ALIASES': types.SimpleNamespace(
                BATTLE_VIEW_ALIASES=types.SimpleNamespace(CONSUMABLES_PANEL='consumablesPanel')),
            'gui.mods.wwii_facts_hud': types.SimpleNamespace(FactCard=Card, get_hud_scale=lambda view: 1.0),
            'gui.mods.wwii_facts_store': types.SimpleNamespace(FactStore=Store, load_catalog=lambda: (),
                                                             get_language=lambda: 'en'),
        })
        self.mod._install_hud()
        self.addCleanup(self.mod._uninstall_hud)

    @property
    def isTimeWarpInProgress(self):
        return self.warping

    def getArenaPeriod(self):
        return self.replay_period

    def schedule(self, delay, callback):
        self.next_callback += 1
        self.callbacks[self.next_callback] = callback
        return self.next_callback

    def advance(self):
        for callback_id in list(self.callbacks):
            self.callbacks.pop(callback_id)()

    def finish_fade(self):
        self.advance()
        self.now += 1
        self.advance()

    def test_selects_late_during_countdown_and_restores_same_fact(self):
        self.scale = 80
        self.ready = False
        self.page._populate()
        self.advance()
        self.assertEqual([], self.recorded)

        self.ready = True
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.assertEqual([('First live fact', 80)], self.shown)
        self.assertEqual(['f1'], self.recorded)

        self.visible = False
        self.advance()
        self.assertEqual([], self.drawn)
        self.visible = True
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.assertEqual(['f1'], self.recorded)

    def test_waits_until_ammunition_component_is_registered(self):
        self.registered = False
        self.page._populate()
        self.advance()
        self.assertEqual([], self.drawn)
        self.registered = True
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)

    def test_supports_standard_encounter_and_assault(self):
        for gameplay in ('ctf', 'domination', 'assault'):
            with self.subTest(gameplay=gameplay):
                self.gameplay = gameplay
                self.page._populate()
                self.advance()
                self.assertEqual(1, len(self.drawn))
                self.page._dispose()
        self.assertEqual(['f1', 'f2', 'f2'], self.recorded)

    def test_bypasses_unsupported_or_disabled_battles(self):
        for gui_type, bonus, gameplay, enabled in ((2, 1, 'ctf', True), (1, 2, 'ctf', True),
                                                  (1, 1, 'domination2', True), (1, 1, 'ctf', False)):
            with self.subTest(gameplay=gameplay, gui_type=gui_type, bonus=bonus, enabled=enabled):
                self.gui_type, self.bonus, self.gameplay, self.enabled = gui_type, bonus, gameplay, enabled
                self.page._populate()
                self.advance()
                self.assertEqual([], self.drawn)
                self.page._dispose()
        self.assertEqual([], self.recorded)

    def test_shows_as_soon_as_hud_is_ready_before_countdown(self):
        self.period = 1
        self.page._populate()
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.assertEqual(['f1'], self.recorded)

    def test_late_load_gets_ten_seconds_after_battle_starts(self):
        self.loading = True
        self.now = 24
        self.page._populate()
        self.advance()
        self.assertEqual([], self.recorded)

        self.period = 3
        self.now = 28
        self.loading = False
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.now = 37
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.now = 38
        self.finish_fade()
        self.assertEqual([], self.drawn)
        self.assertEqual(['f1'], self.recorded)
        self.assertEqual({}, self.callbacks)

    def test_long_countdown_keeps_card_visible_after_minimum_until_battle_starts(self):
        self.page._populate()
        self.advance()
        self.now = 29
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)

        self.now = 30
        self.period = 3
        self.finish_fade()
        self.assertEqual([], self.drawn)
        self.assertEqual({}, self.callbacks)
        self.assertEqual(['f1'], self.recorded)

    def test_card_returns_during_countdown_even_after_minimum_was_seen(self):
        self.page._populate()
        self.advance()
        self.now = 21
        self.accessible = False
        handler, = self.accessibility_handlers
        handler(False)
        self.assertEqual([], self.drawn)

        self.now = 25
        self.accessible = True
        handler(True)
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.period = 3
        self.finish_fade()
        self.assertEqual([], self.drawn)
        self.assertEqual(['f1'], self.recorded)

    def test_uses_configured_minimum_when_countdown_is_shorter(self):
        self.min_display_seconds = 16
        self.page._populate()
        self.advance()

        self.period = 3
        self.now = 25
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.now = 26
        self.finish_fade()
        self.assertEqual([], self.drawn)
        self.assertEqual(['f1'], self.recorded)

    def test_loss_of_window_accessibility_pauses_even_without_background_ticks(self):
        self.now = 22
        self.page._populate()
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)

        self.now = 24
        self.accessible = self.window_visible = False
        handler, = self.accessibility_handlers
        handler(False)
        self.assertEqual([], self.drawn)

        self.now = 45
        self.period = 3
        self.accessible = self.window_visible = True
        handler(True)
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.now = 52
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.now = 53
        self.finish_fade()
        self.assertEqual([], self.drawn)
        self.assertEqual(['f1'], self.recorded)

    def test_loading_while_minimized_waits_for_return(self):
        self.window_visible = False
        self.page._populate()
        self.advance()
        self.assertEqual([], self.drawn)
        self.assertEqual([], self.recorded)
        self.period = 3
        self.now = 28
        self.window_visible = True
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)

    def test_battle_end_stops_pending_display(self):
        self.window_visible = False
        self.page._populate()
        self.advance()
        self.window_visible = True
        self.period = 4
        self.advance()
        self.assertEqual([], self.recorded)
        self.assertEqual({}, self.callbacks)

    def test_hud_disposal_removes_card_and_pending_callback(self):
        self.page._populate()
        self.advance()
        self.assertEqual(1, len(self.drawn))
        self.page._dispose()
        self.assertEqual([], self.drawn)
        self.assertEqual({}, self.callbacks)

    def test_disabling_mid_countdown_hides_the_card_and_reenable_restores_it(self):
        self.page._populate()
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)

        self.mod._apply_enabled(False)
        self.assertEqual([], self.drawn)
        self.assertEqual({}, self.callbacks)

        self.mod._apply_enabled(True)
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.assertEqual(['f1'], self.recorded)

    def test_replay_opt_in_pauses_during_seek_without_consuming_rotation(self):
        self.replay = True
        self.period = 3
        self.page._populate()
        self.advance()
        self.assertEqual([], self.drawn)
        self.page._dispose()

        self.replay_sample = True
        self.page._populate()
        self.advance()
        self.assertEqual(['Fixed replay sample'], self.drawn)
        self.assertEqual([('Fixed replay sample', 125)], self.shown)
        self.warping = True
        self.advance()
        self.assertEqual([], self.drawn)
        self.warping = False
        self.replay_period = 3
        self.advance()
        self.assertEqual(['Fixed replay sample'], self.drawn)
        self.assertEqual([], self.recorded)

    def test_replay_card_stays_after_countdown_until_its_own_timer_expires(self):
        self.replay = True
        self.replay_sample = True
        self.now = 24
        self.page._populate()
        self.advance()
        self.assertEqual(['Fixed replay sample'], self.drawn)
        self.replay_period = 3
        self.now = 25
        self.advance()
        self.assertEqual(['Fixed replay sample'], self.drawn)
        self.now = 34
        self.finish_fade()
        self.assertEqual([], self.drawn)

    def test_completed_hold_fades_linearly_before_the_card_is_removed(self):
        self.page._populate()
        self.advance()
        self.now = 29
        self.advance()
        self.assertEqual(1.0, self.opacities[-1])

        self.period = 3
        self.now = 30
        self.advance()
        self.now = 30.5
        self.advance()
        self.assertEqual(['First live fact'], self.drawn)
        self.assertAlmostEqual(0.5, self.opacities[-1])
        self.now = 31
        self.advance()
        self.assertEqual([], self.drawn)
        self.assertEqual({}, self.callbacks)

    def test_replay_card_returns_to_its_normal_position_after_native_message_fades(self):
        self.replay = True
        self.replay_sample = True
        self.page._populate()
        self.advance()
        self.assertFalse(self.message_room_reserved[-1])
        callback, = self.watcher
        callback('replayControlsHelp1', None)
        self.advance()
        self.assertTrue(self.message_room_reserved[-1])
        self.now += 3
        self.advance()
        self.assertFalse(self.message_room_reserved[-1])


class CardLayoutTest(unittest.TestCase):
    def setUp(self):
        self.screen = (2557, 1438)
        self.roots = []

        class Simple:
            eMaterialFX = types.SimpleNamespace(BLEND=1)
            eHAnchor = types.SimpleNamespace(LEFT=1)
            eVAnchor = types.SimpleNamespace(TOP=1)

            def __init__(component, value):
                component.children = {}
                component.resource = value

            def addChild(component, child, name):
                component.children[name] = child

            def delChild(component, name):
                del component.children[name]

        class Text(Simple):
            def __init__(component, value):
                super().__init__(value)
                component.text = value

            def stringDimensions(component, value):
                return (8 * len(value.decode('utf-8')), 18)

        self.hud = load_module('wwii_facts_hud', {
            'GUI': types.SimpleNamespace(Simple=Simple, Text=Text, screenResolution=lambda: self.screen,
                                         addRoot=self.roots.append, delRoot=self.roots.remove),
            'helpers.gui_utils': types.SimpleNamespace(setPixMode=lambda component: None),
        })

    def test_fades_text_and_backdrop_together(self):
        card = self.hud.FactCard('A historical fact', 100)
        self.assertTrue(card.show(1.0, opacity=0.5))
        self.assertEqual(128, card.root.colour[3])
        self.assertTrue(all(label.colour[3] == 128 for label, _, _ in card.labels))
        self.assertTrue(card.show(1.0))
        self.assertEqual(255, card.root.colour[3])
        self.assertTrue(all(label.colour[3] == 255 for label, _, _ in card.labels))

    def test_scales_panel_and_font_and_keeps_card_above_consumables(self):
        widths = []
        line_heights = []
        for scale in (80, 100, 125):
            card = self.hud.FactCard('A historical fact for the countdown.', scale)
            self.assertTrue(card.show(1.0))
            root, = self.roots
            left, top, _ = root.position
            width, height = root.size
            self.assertAlmostEqual(self.screen[0] / 2.0, left + width / 2.0, delta=1)
            self.assertLess(top + height, self.screen[1] - 58)
            widths.append(width)
            line_heights.append(root.children['line0'].size[1])
            card.hide()
        self.assertEqual([464, 580, 725], widths)
        self.assertLess(line_heights[0], line_heights[1])
        self.assertLess(line_heights[1], line_heights[2])

    def test_two_line_card_matches_reference_geometry_at_default_scale(self):
        fact = 'У 1944 році союзники збудували плавучі гавані для постачання військ у Нормандії.'
        card = self.hud.FactCard(fact, 100)
        card.show(1.0)
        root, = self.roots
        left, top, _ = root.position
        self.assertEqual((580, 64), root.size)
        self.assertAlmostEqual(1278.5, left + 290, delta=0.5)
        self.assertEqual(1365, top + 64)
        first = root.children['line0']
        second = root.children['line1']
        self.assertEqual('gui/maps/icons/wwii-facts/card-shade.png', root.resource)
        self.assertEqual({'line0', 'line1'}, set(root.children))
        for line in (first, second):
            self.assertAlmostEqual(1278.5, line.position[0] + line.size[0] / 2.0, delta=1)
            natural_width = line.stringDimensions(line.text)[0] * line.size[1] / 18
            self.assertAlmostEqual(natural_width * 0.94, line.size[0], delta=1)
        self.assertEqual(8, first.position[1] - top)
        self.assertEqual(26, second.position[1] - first.position[1])

    def test_wraps_localized_fact_and_refits_when_viewport_changes(self):
        card = self.hud.FactCard(' '.join(['Історія'] * 20), 125)
        card.show(1.0)
        root, = self.roots
        lines = [child for key, child in root.children.items() if key.startswith('line')]
        self.assertEqual(3, len(lines))
        self.assertEqual(' '.join(['Історія'] * 20), b' '.join(line.text for line in lines).decode('utf-8'))
        self.screen = (768, 600)
        card.show(2.0)
        root, = self.roots
        left, top, _ = root.position
        width, height = root.size
        self.assertGreaterEqual(left, 0)
        self.assertLessEqual(left + width, 768)
        self.assertGreater(top, 0)
        self.assertLess(top + height, 600 - 2 * 58)

    def test_replay_card_clears_the_native_replay_help_at_all_sizes(self):
        fact = 'У 1944 році союзники збудували плавучі гавані для постачання військ у Нормандії.'
        for size in (80, 100, 125):
            card = self.hud.FactCard(fact, size)
            card.show(1.0, reserve_replay_help=True)
            root, = self.roots
            top = root.position[1]
            height = root.size[1]
            self.assertTrue(top >= self.screen[1] - 108 or top + height <= self.screen[1] - 153)
            self.assertEqual(root.children['line0'].font, 'wwii_facts.font')
            card.hide()

if __name__ == '__main__':
    unittest.main()
