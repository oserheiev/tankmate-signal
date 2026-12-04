"""Draw a noninteractive fact card in the classic battle HUD."""

import GUI
from helpers.gui_utils import setPixMode


# The approved HUD mockup uses a 64-pixel-high overlay for two lines at 100%.
_SHADE_WIDTH = 580.0
_TEXT_WIDTH = 512.0
_TEXT_ASPECT = 0.94
_LINE_STEP = 26.0
_FONT_HEIGHT = 22.0
_Y_PADDING = 8.0
# The stock ConsumablesPanel is centered and sits 58 HUD units from the bottom.
_HUD_BOTTOM_GAP = 58.0 + 15.0
# Stock replay help is laid out upward from 111 HUD units above the bottom.
_REPLAY_HELP_BOTTOM_GAP = 108.0
_REPLAY_HELP_TOP_GAP = 153.0
_REPLAY_MIN_AMMO_GAP = 66.0
_SHADE_TEXTURE = 'gui/maps/icons/wwii-facts/card-shade.png'
_TEXT_COLOUR = (242, 242, 242)


def get_hud_scale(view):
    return view.app.settingsCore.interfaceScale.get() or 1.0


def _pixel_layout(component):
    setPixMode(component)
    component.horizontalAnchor = GUI.Simple.eHAnchor.LEFT
    component.verticalAnchor = GUI.Simple.eVAnchor.TOP
    return component


def _label(text):
    label = _pixel_layout(GUI.Text(text))
    label.font = 'wwii_facts.font'
    label.colour = _TEXT_COLOUR + (255,)
    return label


def _wrap(text, metric, limit):
    lines = []
    line = b''
    for word in text.split():
        candidate = line + b' ' + word if line else word
        if line and metric.stringDimensions(candidate)[0] > limit:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines


class FactCard(object):
    def __init__(self, message, card_scale):
        self.card_scale = card_scale / 100.0
        self.visible = False
        self.layout = None
        self.alpha = 255
        self.root = _pixel_layout(GUI.Simple(_SHADE_TEXTURE))
        self.root.materialFX = GUI.Simple.eMaterialFX.BLEND
        self.root.colour = (255, 255, 255, self.alpha)
        metric = _label(b'')
        font_height = metric.stringDimensions(b'Mg')[1]
        text = message if isinstance(message, bytes) else message.encode('utf-8')
        font_scale = _FONT_HEIGHT / float(font_height)
        lines = _wrap(text, metric, _TEXT_WIDTH / font_scale)
        while len(lines) > 3:
            font_scale *= 0.9
            lines = _wrap(text, metric, _TEXT_WIDTH / font_scale)

        self.labels = []
        for index, line in enumerate(lines):
            label = _label(line)
            line_width, line_height = label.stringDimensions(line)
            line_scale = min(font_scale, _TEXT_WIDTH / line_width) if line_width else font_scale
            label.explicitSize = True
            self.root.addChild(label, 'line%d' % index)
            self.labels.append((label, line_width * line_scale, line_height * line_scale))

    def show(self, hud_scale, reserve_replay_help=False, opacity=1.0):
        width, height = GUI.screenResolution()
        if width <= 0 or height <= 0:
            self.hide()
            return False
        layout = (width, height, hud_scale, reserve_replay_help)
        if self.layout != layout:
            self._layout(*layout)
            self.layout = layout
        alpha = int(round(255 * opacity))
        if self.alpha != alpha:
            self.alpha = alpha
            self.root.colour = (255, 255, 255, alpha)
            for label, _, _ in self.labels:
                label.colour = _TEXT_COLOUR + (alpha,)
        if not self.visible:
            GUI.addRoot(self.root)
            self.visible = True
        return True

    def hide(self):
        if self.visible:
            GUI.delRoot(self.root)
            self.visible = False

    def _layout(self, screen_width, screen_height, hud_scale, reserve_replay_help):
        logical_height = _FONT_HEIGHT + _LINE_STEP * (len(self.labels) - 1) + 2 * _Y_PADDING
        scale = min(hud_scale * self.card_scale, screen_width * 0.75 / _SHADE_WIDTH)
        gap = _HUD_BOTTOM_GAP * hud_scale
        if reserve_replay_help:
            below_help = _REPLAY_HELP_BOTTOM_GAP * hud_scale - round(logical_height * scale)
            if below_help >= _REPLAY_MIN_AMMO_GAP * hud_scale:
                gap = min(gap, below_help)
            else:
                gap = _REPLAY_HELP_TOP_GAP * hud_scale
        available_height = max(1.0, screen_height - gap)
        scale = min(scale, available_height / logical_height)
        width = round(_SHADE_WIDTH * scale)
        height = round(logical_height * scale)
        x = round((screen_width - width) / 2.0)
        y = round(available_height - height)
        self.root.size = width, height
        self.root.position = x, y, 0.3
        for index, (label, text_width, text_height) in enumerate(self.labels):
            line_width = round(text_width * scale * _TEXT_ASPECT)
            label.size = line_width, round(text_height * scale)
            label.position = (round((screen_width - line_width) / 2.0),
                              y + round((_Y_PADDING + index * _LINE_STEP) * scale), 0.1)
