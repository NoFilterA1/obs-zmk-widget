#!/usr/bin/env python3
"""Draws docs/banner.svg: the widget with the sample Corne while a text is typed through three layers.

Legends, positions and layers come from the same code the bridge uses.
"""

import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import keymap
from tracker import KeyTracker

UNIT = 54
WIDTH, HEIGHT = 1000, 470
TOP = 150
COLORS = ('#c9ef5b', '#58c4a3', '#75a7d8')
# (typed character, HID report)
TYPED = [('z', ['KEY_Z']), ('m', ['KEY_M']), ('k', ['KEY_K']), (' ', ['KEY_SPACE']),
         ('2', ['KEY_2']), ('0', ['KEY_0']), ('2', ['KEY_2']), ('6', ['KEY_6']),
         ('!', ['KEY_LEFTSHIFT', 'KEY_1']), ('{', ['KEY_LEFTSHIFT', 'KEY_LEFTBRACE']),
         ('+', ['KEY_LEFTSHIFT', 'KEY_EQUAL']), ('}', ['KEY_LEFTSHIFT', 'KEY_RIGHTBRACE'])]
STEP_S, PRESS_S, LAYER_PAUSE_S, END_S = 0.45, 0.3, 0.6, 1.8


class Timeline:
    """CSS animations that show an element during given intervals of one common loop."""

    def __init__(self, length):
        self.length = length
        self.rules = []

    def shown(self, intervals, fade=0.12) -> str:
        """Class name of an element visible during [(start, end), ...]."""
        points = []
        for start, end in intervals:
            points += [(start, 0), (start + 0.04, 1), (end, 1), (min(end + fade, self.length), 0)]
        if not intervals or intervals[0][0] > 0:
            points.insert(0, (0, 0))
        else:
            points[0] = (0, 1)
        if intervals and intervals[-1][1] >= self.length:
            points = [p for p in points if p[0] < self.length] + [(self.length, 1)]
        name = f'a{len(self.rules)}'
        frames = ''.join(f'{100 * t / self.length:.2f}%{{opacity:{value}}}' for t, value in points)
        self.rules.append(f'@keyframes {name}{{{frames}}}.{name}{{animation-name:{name}}}')
        return f't {name}'


def play(tracker):
    """Runs the reports through the tracker: key presses, layer intervals, times of the characters."""
    now, layer, since = 0.5, tracker.base, 0.0
    presses, layers, times = {}, {}, []
    for _, codes in TYPED:
        message = tracker.report(codes, [])[0]
        tracker.report([], codes)
        if message['layer'] != layer:
            now += LAYER_PAUSE_S
            layers.setdefault(layer, []).append((since, now - LAYER_PAUSE_S / 2))
            layer, since = message['layer'], now - LAYER_PAUSE_S / 2
        for pos in message['pos']:
            presses.setdefault(pos, []).append((now, now + PRESS_S, layer))
        times.append(now)
        now += STEP_S
    layers.setdefault(layer, []).append((since, now))
    length = now + END_S
    layers[tracker.base].append((now, length))
    return presses, layers, times, length


def legend(key, x, y, color, opacity=1.0):
    text = key['t']
    if not text:
        return ''
    size = UNIT * min(0.25, 1.35 / max(len(word) for word in text.split(' ')))
    return (f'<text x="{x:.1f}" y="{y + size * 0.35:.1f}" font-size="{size:.1f}" fill="{color}" '
            f'opacity="{opacity}">{escape(text)}</text>')


def draw() -> str:
    layout = keymap.read_layout(ROOT / 'layouts/corne.keymap', None, {}, {}, set(), [])
    tracker = KeyTracker(layout)
    presses, layers, times, length = play(tracker)
    line = Timeline(length)
    left = (WIDTH - UNIT * max(k['x'] + k['w'] for k in layout['keys'])) / 2

    body = []
    x = WIDTH / 2 - 150
    for number, layer in enumerate(layout['layers']):
        color = COLORS[number]
        chip = (f'<rect x="{x}" y="108" width="92" height="22" rx="11" fill="none" stroke="{color}"/>'
                f'<text x="{x + 46}" y="123" font-size="11" letter-spacing="1" fill="{color}">{layer["name"]}</text>')
        glow = f'<rect x="{x - 3}" y="105" width="98" height="28" rx="14" fill="{color}" opacity=".25"/>'
        body.append(f'<g opacity=".3">{chip}</g><g class="{line.shown(layers[number])}">{glow}{chip}</g>')
        x += 104

    classes = {number: line.shown(intervals, fade=0.04) for number, intervals in layers.items()}
    for pos, key in enumerate(layout['keys']):
        x, y = left + key['x'] * UNIT, TOP + key['y'] * UNIT
        w, h = key['w'] * UNIT - 4, key['h'] * UNIT - 4
        box = f'x="{x + 2:.1f}" y="{y + 2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="7"'
        middle = x + 2 + w / 2, y + 2 + h / 2
        parts = [f'<rect {box} fill="#151918" stroke="#3d4a43" stroke-opacity=".6"/>']
        for number in range(len(layout['layers'])):
            source = next((n for n in tracker.stacks[number] if layout['layers'][n]['keys'][pos]['k'] != 'trans'), 0)
            text = legend(layout['layers'][source]['keys'][pos], *middle, '#aab8ae', 0.75 if source == number else 0.4)
            # intervals of the layer in which the key is lit, a held layer key is lit all the time
            lit = [(a, b) for a, b, n in presses.get(pos, []) if n == number]
            if pos in tracker.holds[number]:
                lit = layers[number]
            if lit:
                text += (f'<g class="{line.shown(lit)}"><rect {box} fill="none" stroke="{COLORS[number]}" '
                         f'stroke-width="9" opacity=".25"/><rect {box} fill="#151918"/>'
                         f'<rect {box} fill="{COLORS[number]}" fill-opacity=".35" stroke="{COLORS[number]}" '
                         f'stroke-width="1.5"/>'
                         f'{legend(layout["layers"][source]["keys"][pos], *middle, "#fff")}</g>')
            parts.append(f'<g class="{classes[number]}">{text}</g>')
        turn = f' transform="rotate({key["r"]} {left + key["rx"] * UNIT:.1f} {TOP + key["ry"] * UNIT:.1f})"' \
            if key['r'] else ''
        body.append(f'<g{turn}>{"".join(parts)}</g>')

    x = WIDTH / 2 - len(TYPED) * 6.5
    for (char, _), start in zip(TYPED, times, strict=True):
        body.append(f'<text class="{line.shown([(start, length - 0.3)])}" x="{x:.1f}" y="440" font-size="22" '
                    f'fill="#e8eee9">{escape(char)}</text>')
        x += 14

    style = (f"text{{font-family:'JetBrains Mono','Fira Code',ui-monospace,Menlo,Consolas,monospace;font-weight:600;"
             f"text-anchor:middle}}"
             f'.t{{opacity:0;animation:{length:.2f}s linear infinite}}{"".join(line.rules)}'
             # without motion: the first layer, nothing pressed
             f'@media(prefers-reduced-motion:reduce){{.t{{animation:none}}.{classes[0].split()[1]}{{opacity:1}}}}')
    title = 'ZMK Keyboard Widget for OBS'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{title}">'
            f'<title>{title}</title><style>{style}</style>'
            f'<rect width="{WIDTH}" height="{HEIGHT}" rx="14" fill="#0e1110"/>'
            f'<text x="{WIDTH / 2}" y="54" font-size="28" fill="#e8eee9">{title}</text>'
            f'<text x="{WIDTH / 2}" y="82" font-size="14" fill="#819087">'
            'drawn from your own .keymap · live layer state</text>'
            f'{"".join(body)}</svg>\n')


if __name__ == '__main__':
    (ROOT / 'docs/banner.svg').write_text(draw(), encoding='utf-8')
