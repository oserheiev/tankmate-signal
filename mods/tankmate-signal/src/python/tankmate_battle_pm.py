"""Private conversations displayed by the native battle messenger."""

import traceback
import weakref
from collections import OrderedDict


_LABELS = {
    'en': {'battle': 'Battle', 'to': 'To ', 'you': 'You', 'history': 'Private chat with ',
           'empty': 'No messages yet', 'picker': 'Private messages', 'overflow': 'Open conversations',
           'search': 'Search players', 'noResults': 'No conversations found',
           'retry': 'Could not send. Press Enter to retry.', 'unavailable': 'Private chat is unavailable.',
           'menuItem': 'Private message'},
    'uk': {'battle': u'\u0411\u0456\u0439', 'to': u'\u041a\u043e\u043c\u0443: ', 'you': u'\u0412\u0438', 'history': u'\u041f\u0440\u0438\u0432\u0430\u0442\u043d\u0438\u0439 \u0447\u0430\u0442 \u0456\u0437 ',
           'empty': u'\u041f\u043e\u0432\u0456\u0434\u043e\u043c\u043b\u0435\u043d\u044c \u0449\u0435 \u043d\u0435\u043c\u0430\u0454', 'picker': u'\u041f\u0440\u0438\u0432\u0430\u0442\u043d\u0456 \u043f\u043e\u0432\u0456\u0434\u043e\u043c\u043b\u0435\u043d\u043d\u044f', 'overflow': u'\u0412\u0456\u0434\u043a\u0440\u0438\u0442\u0456 \u0447\u0430\u0442\u0438',
           'search': u'\u041f\u043e\u0448\u0443\u043a \u0433\u0440\u0430\u0432\u0446\u0456\u0432', 'noResults': u'\u0427\u0430\u0442\u0456\u0432 \u043d\u0435 \u0437\u043d\u0430\u0439\u0434\u0435\u043d\u043e',
           'retry': u'\u041d\u0435 \u043d\u0430\u0434\u0456\u0441\u043b\u0430\u043d\u043e. Enter \u2014 \u043f\u043e\u0432\u0442\u043e\u0440\u0438\u0442\u0438.', 'unavailable': u'\u041f\u0440\u0438\u0432\u0430\u0442\u043d\u0438\u0439 \u0447\u0430\u0442 \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0438\u0439.',
           'menuItem': u'\u041f\u0440\u0438\u0432\u0430\u0442\u043d\u0435 \u043f\u043e\u0432\u0456\u0434\u043e\u043c\u043b\u0435\u043d\u043d\u044f'},
}


try:
    text_type = unicode
except NameError:
    text_type = str


def _text(value):
    return value.decode('utf-8', 'replace') if isinstance(value, bytes) else text_type(value)


def _escape(value):
    return value.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def roster_recipient(player, own_id, own_name):
    name = _text(player.name) if player.name else ''
    public_name = _text(player.fakeName) if player.fakeName else name
    if (not player.avatarSessionID or not name or public_name != name
            or (player.accountDBID and player.accountDBID == own_id)
            or (own_name and name.lower() == _text(own_name).lower())):
        return None
    return player.accountDBID or 0, name


def exact_roster_account(name, users):
    matches = {}
    for user in users:
        candidate = _text(user.getName())
        if candidate.lower() == name.lower():
            recipient, _ = user.getStorageKey()
            if recipient:
                matches[recipient] = candidate
    return next(iter(matches.items())) if len(matches) == 1 else None


class BattleConversations(object):
    def __init__(self):
        self._open = OrderedDict()
        self._unread = {}
        self._drafts = {}
        self.selected = None

    def open(self, recipient, name):
        self._open[recipient] = name

    def close(self, recipient):
        self._open.pop(recipient, None)
        self._unread.pop(recipient, None)
        self._drafts.pop(recipient, None)
        if recipient == self.selected:
            self.selected = None

    def select(self, recipient):
        if recipient is not None and recipient not in self._open:
            return False
        self.selected = recipient
        self._unread.pop(recipient, None)
        return True

    def receive(self, recipient, name, outgoing):
        self.open(recipient, name)
        if recipient != self.selected and not outgoing:
            self._unread[recipient] = self._unread.get(recipient, 0) + 1

    def tabs(self):
        return [(recipient, name, self._unread.get(recipient, 0))
                for recipient, name in self._open.items()]

    def save_draft(self, recipient, body):
        if recipient in self._open and body:
            self._drafts[recipient] = body
        else:
            self._drafts.pop(recipient, None)

    def draft(self, recipient):
        return self._drafts.get(recipient, '')

    def send(self, recipient, body, deliver):
        if recipient is None or recipient != self.selected or not body.strip():
            return False
        self.save_draft(recipient, body)
        if not deliver(recipient, body):
            return False
        self.save_draft(recipient, '')
        return True


class PrivateHistory(object):
    def __init__(self):
        self._messages = {}

    def append(self, recipient, key, sent_at, line):
        messages = self._messages.setdefault(recipient, OrderedDict())
        if key in messages:
            return False
        messages[key] = (sent_at, line)
        return True

    def merge(self, recipient, history):
        existing = self._messages.pop(recipient, OrderedDict())
        echoes = {}
        for key, (when, line) in existing.items():
            if isinstance(key, tuple):
                echoes.setdefault(line, []).append((when, key))
        for key, when, line in history:
            candidates = echoes.get(line)
            if not candidates or isinstance(key, tuple) or key in existing:
                continue
            nearest = min(candidates, key=lambda echo: abs(echo[0] - when))
            if abs(nearest[0] - when) <= 2:
                candidates.remove(nearest)
                existing.pop(nearest[1])
        entries = list(history) + [(key, when, line) for key, (when, line) in existing.items()]
        for key, when, line in sorted(entries, key=lambda entry: entry[1]):
            self.append(recipient, key, when, line)

    def lines(self, recipient):
        return [line for _, line in self._messages.get(recipient, {}).values()]

    def close(self, recipient):
        self._messages.pop(recipient, None)


class BattlePrivateMessages(object):
    def __init__(self, storage, users, is_private, get_proto, own_id, own_name, can_message,
                 is_replay, fill_color, log, language='en'):
        self.storage = storage
        self.users = users
        self.is_private = is_private
        self.get_proto = get_proto
        self.own_id = own_id
        self.own_name = own_name
        self.can_message = can_message
        self.is_replay = is_replay
        self.fill_color = fill_color
        self.log = log
        locale = (language or 'en').lower().replace('_', '-').split('-')[0]
        self.labels = _LABELS.get(locale, _LABELS['en'])
        self.view_ref = None
        self.hooks = []
        self.events = []
        self.reset()

    def reset(self, *_):
        self.chats = BattleConversations()
        self.history = PrivateHistory()
        self.recent = OrderedDict()
        self.requested = set()
        self.awaiting_send = None
        self.echoed = False

    def view(self):
        return self.view_ref() if self.view_ref is not None else None

    def attach(self, view):
        if self.is_replay():
            return
        self.chats.select(None)
        for channel in self.storage():
            self.opened(channel)
        self.view_ref = weakref.ref(view)
        if not self.refresh():
            self.view_ref = None

    def detach(self, view):
        if self.view() is view:
            self.view_ref = None
            self.chats.select(None)

    def _channel(self, recipient):
        for channel in self.storage():
            if channel.getID().getDatabaseID() == recipient:
                return channel
        return None

    def opened(self, channel):
        if self.is_private(channel):
            recipient = channel.getID().getDatabaseID()
            name = _text(channel.getName())
            self.recent[recipient] = name
            self.chats.open(recipient, name)
            self.refresh()

    def closed(self, channel):
        if self.is_private(channel):
            recipient = channel.getID().getDatabaseID()
            self.requested.discard(recipient)
            self.chats.close(recipient)
            self.history.close(recipient)
            self.refresh()

    def _entry(self, message, outgoing):
        body = _text(message.body)
        key = message.uuid or (message.accountDBID, message.sentAt, body)
        return key, message.sentAt, (outgoing, body)

    def received(self, message, channel):
        if not self.is_private(channel):
            return
        recipient = channel.getID().getDatabaseID()
        name = _text(channel.getName())
        outgoing = message.accountDBID == self.own_id()
        if outgoing and self.awaiting_send == recipient:
            self.echoed = True
        entry = self._entry(message, outgoing)
        if self.history.append(recipient, *entry):
            self.recent[recipient] = name
            self.chats.receive(recipient, name, outgoing)
            view = self.view()
            if view is not None and view._isDAAPIInited():
                try:
                    own_name = self._own_display_name()
                    sender, recipient_name = (own_name, name) if outgoing else (name, own_name)
                    view.addMessage(u'<font color="#e3ba78">[PM] {0} &gt; {1}:</font> '
                                    u'<font color="#f1ead9">{2}</font>'.format(
                                        _escape(sender), _escape(recipient_name), _escape(entry[2][1])),
                                    self.fill_color)
                except Exception:
                    self.log('could not display a private message in the battle feed')
                    traceback.print_exc()
            self.refresh()

    def history_received(self, history, channel):
        if self.is_private(channel):
            own_id = self.own_id()
            self.history.merge(channel.getID().getDatabaseID(),
                               [self._entry(msg, msg.accountDBID == own_id) for msg in history])
            self.refresh()

    def _flash(self, method, *args):
        view = self.view()
        if view is not None and view._isDAAPIInited():
            try:
                getattr(view.flashObject, method)(*args)
                return True
            except Exception:
                self.log('battle private message bridge failed: ' + method)
                traceback.print_exc()
        return False

    def _own_display_name(self):
        return _text(self.own_name() or self.labels['you'])

    def refresh(self):
        if self.view() is None:
            return False
        recipient = self.chats.selected
        tabs = [[str(db_id), name, unread] for db_id, name, unread in self.chats.tabs()]
        state = {'tabs': tabs, 'selected': str(recipient) if recipient is not None else '',
                 'draft': self.chats.draft(recipient), 'labels': self.labels, 'ownName': self._own_display_name(),
                 'lines': [list(line) for line in self.history.lines(recipient)]}
        return self._flash('as_setTankmateConversations', state)

    def picker(self):
        contacts = dict(self.recent)
        contacts.update(self.users())
        contacts.pop(self.own_id(), None)
        ordered = sorted(contacts.items(), key=lambda item: item[1].lower())
        self._flash('as_openTankmatePicker', [[str(db_id), name] for db_id, name in ordered])

    def select(self, recipient, focus=False):
        if not self.chats.select(recipient):
            return False
        self.refresh()
        if recipient is not None and recipient not in self.requested:
            channel = self._channel(recipient)
            if channel is not None and self.get_proto().isConnected():
                self.requested.add(recipient)
                self.get_proto().messages.requestChatSessionHistory(channel.getID())
        if focus:
            self._flash('as_focusTankmateConversation')
        return True

    def open_player(self, recipient, name):
        if not self.can_message(recipient) or not self.get_proto().isConnected():
            return False
        channel = self._channel(recipient)
        if channel is None:
            self.get_proto().messages.startChatSession(recipient, name)
            channel = self._channel(recipient)
        if channel is None:
            return False
        self.opened(channel)
        return self.select(recipient, focus=True)

    def _deliver(self, recipient, body):
        proto = self.get_proto()
        if not self.can_message(recipient) or not proto.isConnected() or proto.messages.isInCooldown():
            return False
        channel = self._channel(recipient)
        if channel is None or not channel.isJoined():
            return False
        self.awaiting_send = recipient
        self.echoed = False
        try:
            proto.messages.sendChatMessage(channel.getID(), body)
            return self.echoed
        finally:
            self.awaiting_send = None

    def action(self, view, action, payload):
        if view is not self.view():
            return False
        payload = _text(payload)
        if action == -100:
            self.picker()
            return True
        key, _, value = payload.partition('\n')
        recipient = int(key) if key.isdigit() else None
        if action == -101:
            return self.select(recipient)
        if recipient is None:
            return False
        if action == -102:
            names = dict(self.recent)
            names.update(self.users())
            return recipient in names and self.open_player(recipient, names[recipient])
        if action == -103:
            channel = self._channel(recipient)
            if channel is not None:
                self.get_proto().messages.stopChatSession(channel.getID())
            return True
        if action == -104:
            self.chats.save_draft(recipient, value)
            return True
        if action == -105:
            return self.chats.send(recipient, value, self._deliver)
        return False

    def hook(self, cls, name, callback):
        original = getattr(cls, name)
        local = cls.__dict__.get(name)

        def installed(obj, *args):
            return callback(original, obj, *args)

        setattr(cls, name, installed)
        self.hooks.append((cls, name, local, installed))

    def listen(self, target, name, callback):
        event = getattr(target, name)
        event += callback
        self.events.append((target, name, callback))

    def uninstall(self):
        if self.view() is not None:
            self._flash('as_disableTankmateConversations')
            self.detach(self.view())
        for target, name, callback in reversed(self.events):
            event = getattr(target, name)
            event -= callback
        for cls, name, original, installed in reversed(self.hooks):
            if cls.__dict__.get(name) is installed:
                if original is None:
                    delattr(cls, name)
                else:
                    setattr(cls, name, original)
        self.events[:] = []
        self.hooks[:] = []


def install(get_proto, is_replay, log, active_view=None):
    import BigWorld
    from PlayerEvents import g_playerEvents
    from gui.Scaleform.daapi.view.battle.classic import player_menu_handler
    from gui.shared import utils
    from helpers import dependency, getClientLanguage
    from messenger.gui.Scaleform import FILL_COLORS
    from messenger.gui.Scaleform.view.battle.messenger_view import BattleMessengerView
    from messenger.gui.Scaleform.view.lobby.ChannelComponent import ChannelComponent
    from messenger.m_constants import BATTLE_CHANNEL, USER_TAG
    from messenger.proto.events import g_messengerEvents
    from messenger.proto.interfaces import ISearchHandler
    from messenger.proto.shared_find_criteria import FriendsFindCriteria
    from messenger.proto.xmpp.entities import XMPPChatChannelEntity
    from messenger.proto.xmpp.xmpp_search_processors import SearchUsersProcessor
    from messenger.storage import ChannelsStorage, MessengerStorageDescriptor, UsersStorage
    from skeletons.gui.game_control import IGameSessionController

    class PrivateChannels(object):
        @staticmethod
        def filter(channel):
            return isinstance(channel, XMPPChatChannelEntity)

    class Storage(object):
        channels = MessengerStorageDescriptor(ChannelsStorage)
        users = MessengerStorageDescriptor(UsersStorage)

    data = Storage()

    def contacts():
        return [(user.getID(), _text(user.getName()))
                for user in data.users.getList(FriendsFindCriteria())
                if callable(getattr(user, 'isOnline', None)) and not user.isIgnored()]

    def can_message(recipient):
        if not recipient or recipient == utils.getPlayerDatabaseID():
            return False
        session = dependency.instance(IGameSessionController)
        if session.isPrivateMessagesForbidden:
            return False
        contact = data.users.getUser(recipient)
        if contact is not None and contact.isIgnored():
            return False
        return (not session.isNonFriendPrivateMessagesForbidden or
                bool(contact and USER_TAG.filterClosedContactsTags(contact.getTags())))

    pm = BattlePrivateMessages(lambda: data.channels.getChannelsByCriteria(PrivateChannels()),
                               contacts, PrivateChannels.filter, get_proto, utils.getPlayerDatabaseID,
                               utils.getPlayerName, can_message, is_replay, FILL_COLORS.GREEN, log, getClientLanguage())

    class RosterLookup(ISearchHandler):
        processor = None
        pending = None

        def find(self, view, name):
            if self.processor is None:
                self.processor = SearchUsersProcessor()
                self.processor.addHandler(self)
            self.pending = (weakref.ref(view), name)
            self.processor.find(name)

        def finish(self, users):
            pending, self.pending = self.pending, None
            if pending is None or pending[0]() is not pm.view() or pm.view() is None:
                return
            match = exact_roster_account(pending[1], users)
            if match is None or not pm.open_player(*match):
                pm._flash('as_showTankmatePmUnavailable')

        def onSearchComplete(self, users):
            self.finish(users)

        def onSearchFailed(self, reason):
            self.finish(())

        def clear(self):
            self.pending = None
            if self.processor is not None:
                self.processor.removeHandler(self)
                self.processor.fini()
                self.processor = None

    lookup = RosterLookup()

    def populate(original, view):
        original(view)
        if not is_replay():
            for index, (_, settings, _) in enumerate(view._BattleMessengerView__receivers):
                if (settings is not None and settings.name == BATTLE_CHANNEL.COMMON.name
                        and view._BattleMessengerView__isReceiverAvailable(index)):
                    view._BattleMessengerView__receiverIndex = index
                    view.as_changeReceiverS(index)
                    break
        pm.attach(view)

    def dispose(original, view):
        if pm.view() is view:
            lookup.clear()
        pm.detach(view)
        return original(view)

    def send(original, view, receiver, message):
        if not -105 <= receiver <= -100:
            return original(view, receiver, message)
        try:
            return pm.action(view, receiver, message)
        except Exception:
            log('battle private message action failed')
            traceback.print_exc()
            return False

    def set_garage_controller(original, view, controller):
        channel = controller.getChannel()
        if pm.is_private(channel):
            recipient = channel.getID().getDatabaseID()
            pm.opened(channel)
            controller.setMemInputText(pm.chats.draft(recipient))
        return original(view, controller)

    def remember_garage_draft(original, view):
        controller = view._controller()
        if controller is not None:
            channel = controller.getChannel()
            if pm.is_private(channel) and view.flashObject:
                pm.chats.save_draft(channel.getID().getDatabaseID(), view.as_getLastUnsentMessageS())
        return original(view)

    def garage_draft(original, view, message):
        controller = view._controller()
        if controller is not None:
            channel = controller.getChannel()
            if pm.is_private(channel):
                pm.chats.save_draft(channel.getID().getDatabaseID(), message)
        return original(view, message)

    menu_class = player_menu_handler.PlayerMenuHandler
    handlers = player_menu_handler._OPTIONS_HANDLERS
    action = 'tankmatePrivateMessage'

    def menu_recipient(menu):
        player = menu._PlayerMenuHandler__vInfo.player
        return roster_recipient(player, pm.own_id(), utils.getPlayerName())

    def menu_options(original, menu, context):
        options = original(menu, context)
        if pm.view() is not None and not menu.sessionProvider.isReplayPlaying:
            target = menu_recipient(menu)
            if target is not None:
                recipient, _ = target
                enabled = get_proto().isConnected() and (
                    can_message(recipient) if recipient else
                    not dependency.instance(IGameSessionController).isPrivateMessagesForbidden)
                options.append(menu._makeItem(action, pm.labels['menuItem'],
                                              optInitData=menu._getOptionInitData(action, enabled)))
        return options

    def roster_message(menu):
        target = menu_recipient(menu)
        view = pm.view()
        if target is None or view is None:
            return
        recipient, name = target

        def open_conversation():
            if pm.view() is not view:
                return
            lookup.pending = None
            if not recipient:
                lookup.find(view, name)
            elif not pm.open_player(recipient, name):
                pm._flash('as_showTankmatePmUnavailable')

        BigWorld.callback(0, open_conversation)

    try:
        pm.hook(BattleMessengerView, '_populate', populate)
        pm.hook(BattleMessengerView, '_dispose', dispose)
        pm.hook(BattleMessengerView, 'sendMessageToChannel', send)
        pm.hook(ChannelComponent, 'setController', set_garage_controller)
        pm.hook(ChannelComponent, 'removeController', remember_garage_draft)
        pm.hook(ChannelComponent, 'minimize', remember_garage_draft)
        pm.hook(ChannelComponent, 'setLastUnsentMessage', garage_draft)
        pm.hook(menu_class, '_generateOptions', menu_options)
        pm.listen(g_messengerEvents.channels, 'onChannelInited', pm.opened)
        pm.listen(g_messengerEvents.channels, 'onChannelDestroyed', pm.closed)
        pm.listen(g_messengerEvents.channels, 'onMessageReceived', pm.received)
        pm.listen(g_messengerEvents.channels, 'onHistoryReceived', pm.history_received)
        pm.listen(g_playerEvents, 'onDisconnected', pm.reset)
        handlers[action] = action
        setattr(menu_class, action, roster_message)
        if active_view is not None:
            pm.attach(active_view)
    except Exception:
        pm.uninstall()
        raise

    def uninstall():
        lookup.clear()
        pm.uninstall()
        if menu_class.__dict__.get(action) is roster_message:
            delattr(menu_class, action)
            handlers.pop(action, None)

    return uninstall
