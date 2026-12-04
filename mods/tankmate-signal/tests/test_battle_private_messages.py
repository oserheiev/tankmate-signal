import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


SOURCE = Path(__file__).resolve().parents[1] / 'src' / 'python' / 'tankmate_battle_pm.py'


def load_battle_pm():
    spec = importlib.util.spec_from_file_location('tankmate_battle_pm', SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def battle_pm():
    return load_battle_pm().BattleConversations()


class BattleConversationsTests(unittest.TestCase):
    def test_incoming_message_keeps_recipient_and_draft(self):
        chats = battle_pm()
        chats.open(10, 'Alex')
        chats.select(10)
        chats.save_draft(10, 'Hold on')

        chats.receive(20, 'Mira', outgoing=False)

        self.assertEqual(chats.selected, 10)
        self.assertEqual(chats.draft(10), 'Hold on')
        self.assertEqual(chats.tabs(), [(10, 'Alex', 0), (20, 'Mira', 1)])

    def test_switching_tabs_clears_only_the_selected_unread_count(self):
        chats = battle_pm()
        chats.receive(10, 'Alex', outgoing=False)
        chats.receive(20, 'Mira', outgoing=False)
        chats.save_draft(10, 'One minute')

        chats.select(10)

        self.assertEqual(chats.tabs(), [(10, 'Alex', 0), (20, 'Mira', 1)])
        self.assertEqual(chats.draft(10), 'One minute')

    def test_closing_selected_chat_discards_its_draft(self):
        chats = battle_pm()
        chats.open(10, 'Alex')
        chats.select(10)
        chats.save_draft(10, 'One minute')

        chats.close(10)

        self.assertIsNone(chats.selected)
        self.assertEqual(chats.tabs(), [])
        self.assertEqual(chats.draft(10), '')

    def test_rejected_send_leaves_the_draft_for_retry(self):
        chats = battle_pm()
        chats.open(10, 'Alex')
        chats.select(10)

        self.assertFalse(chats.send(10, 'One minute', lambda recipient, body: False))

        self.assertEqual(chats.draft(10), 'One minute')

    def test_send_rejects_stale_recipient(self):
        chats = battle_pm()
        chats.open(10, 'Alex')
        chats.open(20, 'Mira')
        chats.select(20)
        deliveries = []

        self.assertFalse(chats.send(10, 'For Alex', lambda *args: deliveries.append(args)))

        self.assertEqual(deliveries, [])


class PrivateHistoryTests(unittest.TestCase):
    def test_native_history_merge_does_not_duplicate_live_message(self):
        history = load_battle_pm().PrivateHistory()
        history.append(10, 'live', 20, '[PM] Alex → You: Ready?')

        history.merge(10, [('earlier', 10, '[PM] You → Alex: After this battle.'),
                           ('live', 20, '[PM] Alex → You: Ready?')])

        self.assertEqual(history.lines(10), ['[PM] You → Alex: After this battle.',
                                            '[PM] Alex → You: Ready?'])

    def test_server_history_replaces_the_matching_local_echo_once(self):
        history = load_battle_pm().PrivateHistory()
        line = '[PM] You → Alex: Ready?'
        history.append(10, (99, 10.5, 'Ready?'), 10.5, line)
        history.append(10, (99, 13.5, 'Ready?'), 13.5, line)

        history.merge(10, [('server-id', 11, line)])

        self.assertEqual(history.lines(10), [line, line])


class BattleMessengerSetupTests(unittest.TestCase):
    def test_populate_preserves_the_native_battle_chat_recipient(self):
        class BattleMessengerView:
            def _populate(self):
                self._BattleMessengerView__receiverIndex = 0
                self._BattleMessengerView__receivers = [
                    (0, SimpleNamespace(name='team'), None),
                    (1, SimpleNamespace(name='common'), None),
                ]

            _BattleMessengerView__isReceiverAvailable = Mock(return_value=True)
            as_changeReceiverS = Mock()
            _dispose = Mock()
            sendMessageToChannel = Mock()

        class PlayerMenuHandler:
            _generateOptions = Mock()

        class ChannelComponent:
            setController = removeController = minimize = setLastUnsentMessage = Mock()

        module = load_battle_pm()
        modules = {
            'BigWorld': Mock(),
            'PlayerEvents': Mock(),
            'gui.Scaleform.daapi.view.battle.classic': SimpleNamespace(
                player_menu_handler=SimpleNamespace(PlayerMenuHandler=PlayerMenuHandler, _OPTIONS_HANDLERS={})),
            'gui.shared': Mock(),
            'helpers': Mock(getClientLanguage=lambda: 'en'),
            'messenger.gui.Scaleform': Mock(),
            'messenger.gui.Scaleform.view.battle.messenger_view': SimpleNamespace(BattleMessengerView=BattleMessengerView),
            'messenger.gui.Scaleform.view.lobby.ChannelComponent': SimpleNamespace(ChannelComponent=ChannelComponent),
            'messenger.m_constants': SimpleNamespace(
                BATTLE_CHANNEL=SimpleNamespace(COMMON=SimpleNamespace(name='common')), USER_TAG=Mock()),
            'messenger.proto.events': Mock(),
            'messenger.proto.interfaces': SimpleNamespace(ISearchHandler=object),
            'messenger.proto.shared_find_criteria': Mock(),
            'messenger.proto.xmpp.entities': Mock(),
            'messenger.proto.xmpp.xmpp_search_processors': Mock(),
            'messenger.storage': Mock(),
            'skeletons.gui.game_control': Mock(),
        }
        with patch.dict(sys.modules, modules), patch.object(module.BattlePrivateMessages, 'listen'), \
                patch.object(module.BattlePrivateMessages, 'attach') as attach:
            self.addCleanup(module.install(Mock(), lambda: False, Mock()))
            view = BattleMessengerView()

            view._populate()

        self.assertEqual(view._BattleMessengerView__receiverIndex, 0)
        view.as_changeReceiverS.assert_not_called()
        attach.assert_called_once_with(view)


class PrivateMessageRoutingTests(unittest.TestCase):
    def setUp(self):
        self.alex = self.channel(10, 'Alex')
        self.mira = self.channel(20, 'Mira')
        self.channels = [self.alex, self.mira]
        self.messages = Mock(isInCooldown=Mock(return_value=False))
        self.proto = SimpleNamespace(messages=self.messages, isConnected=lambda: True)
        self.bridge = load_battle_pm().BattlePrivateMessages(
            lambda: self.channels, lambda: [], lambda channel: channel in self.channels,
            lambda: self.proto, lambda: 99, lambda: 'Shket2022',
            lambda recipient: True, lambda: False, 'green', Mock())
        self.view = Mock()
        self.view._isDAAPIInited.return_value = True
        self.bridge.attach(self.view)
        self.bridge.select(10)

    @staticmethod
    def channel(recipient, name):
        return SimpleNamespace(getID=lambda: SimpleNamespace(getDatabaseID=lambda: recipient),
                               getName=lambda: name, isJoined=lambda: True)

    @staticmethod
    def message(sender, body):
        return SimpleNamespace(accountDBID=sender, body=body, uuid='msg-1', sentAt=10)

    def test_conversation_state_uses_native_flash_objects(self):
        self.bridge.action(self.view, -104, '10\nDraft for Alex')
        self.bridge.refresh()

        state = self.view.flashObject.as_setTankmateConversations.call_args.args[0].copy()
        self.assertEqual(state.pop('labels')['you'], 'You')
        self.assertEqual(state, {
            'selected': '10', 'draft': 'Draft for Alex', 'lines': [], 'ownName': 'Shket2022',
            'tabs': [['10', 'Alex', 0], ['20', 'Mira', 0]],
        })

    def test_uninstall_restores_stock_messenger_in_the_active_battle(self):
        self.bridge.uninstall()
        self.view.flashObject.as_disableTankmateConversations.assert_called_once_with()
        self.assertIsNone(self.bridge.view())
        self.assertFalse(self.bridge.action(self.view, -105, '10\nDo not send'))
        self.messages.sendChatMessage.assert_not_called()

    def test_picker_uses_native_flash_arrays(self):
        self.bridge.picker()

        self.view.flashObject.as_openTankmatePicker.assert_called_once_with([
            ['10', 'Alex'], ['20', 'Mira'],
        ])

    def test_send_clears_draft_when_the_game_echoes_it(self):
        self.messages.sendChatMessage.side_effect = lambda jid, body: self.bridge.received(
            self.message(99, body), self.alex)

        self.assertTrue(self.bridge.action(self.view, -105, '10\nHello'))

        jid, body = self.messages.sendChatMessage.call_args.args
        self.assertEqual((jid.getDatabaseID(), body), (10, 'Hello'))
        self.assertEqual(self.bridge.chats.draft(10), '')

    def test_native_rejection_keeps_text_even_when_send_returns_none(self):
        self.messages.sendChatMessage.return_value = None

        self.assertFalse(self.bridge.action(self.view, -105, '10\nHello'))

        self.assertEqual(self.bridge.chats.draft(10), 'Hello')

    def test_inline_message_is_escaped_without_changing_the_compose_recipient(self):
        self.bridge.action(self.view, -104, '10\nDraft for Alex')

        self.bridge.received(self.message(20, '<b>Hello</b>'), self.mira)

        self.view.addMessage.assert_called_once_with(
            '<font color="#e3ba78">[PM] Mira &gt; Shket2022:</font> '
            '<font color="#f1ead9">&lt;b&gt;Hello&lt;/b&gt;</font>', 'green')
        self.assertEqual(self.bridge.chats.selected, 10)
        self.assertEqual(self.bridge.chats.draft(10), 'Draft for Alex')

    def test_outgoing_inline_message_starts_with_account_nickname(self):
        self.bridge.received(self.message(99, 'Ready?'), self.alex)

        self.view.addMessage.assert_called_once_with(
            '<font color="#e3ba78">[PM] Shket2022 &gt; Alex:</font> '
            '<font color="#f1ead9">Ready?</font>', 'green')

    def test_history_sends_direction_and_body_without_an_inline_label(self):
        self.bridge.received(self.message(10, 'Ready?'), self.alex)

        state = self.view.flashObject.as_setTankmateConversations.call_args.args[0]

        self.assertEqual(state['lines'], [[False, 'Ready?']])


class BattleRosterRecipientTests(unittest.TestCase):
    def test_public_player_with_duplicate_display_name_is_available(self):
        player = SimpleNamespace(accountDBID=10, avatarSessionID=11, name='Alex', fakeName='Alex')

        self.assertEqual(load_battle_pm().roster_recipient(player, 99, 'Me'), (10, 'Alex'))

    def test_public_player_without_id_can_be_looked_up_by_visible_name(self):
        player = SimpleNamespace(accountDBID=0, avatarSessionID=11, name='Alex', fakeName='Alex')

        self.assertEqual(load_battle_pm().roster_recipient(player, 99, 'Me'), (0, 'Alex'))

    def test_masked_player_is_not_resolved_by_their_hidden_name(self):
        player = SimpleNamespace(accountDBID=10, avatarSessionID=11, name='Alex', fakeName='Alias')

        self.assertIsNone(load_battle_pm().roster_recipient(player, 99, 'Me'))

    def test_search_only_accepts_a_unique_exact_match(self):
        similar = SimpleNamespace(getName=lambda: 'Alex1', getStorageKey=lambda: (20, 'xmpp'))
        exact = SimpleNamespace(getName=lambda: 'Alex', getStorageKey=lambda: (10, 'xmpp'))
        ambiguous = SimpleNamespace(getName=lambda: 'Alex', getStorageKey=lambda: (30, 'xmpp'))
        match = load_battle_pm().exact_roster_account

        self.assertIsNone(match('Alex', [similar]))
        self.assertEqual(match('Alex', [similar, exact]), (10, 'Alex'))
        self.assertIsNone(match('Alex', [exact, ambiguous]))
