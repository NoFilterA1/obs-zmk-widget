"""Finds which physical key and layer produced the codes the host received.

A keyboard never reports its active layer. What is certain and what is a guess:

- The code itself is certain, and so is a modifier the firmware added on its own: ZMK puts it
  in the same HID report as the key, a modifier pressed by hand arrives in an earlier one.
- The position is certain when all layers emit the code from a single key.
- The layer is a guess: the base layer is preferred, then the lowest layer that emits the code.
"""

from collections import deque

MODIFIERS = {
    'KEY_LEFTSHIFT': 'S', 'KEY_RIGHTSHIFT': 'S', 'KEY_LEFTCTRL': 'C', 'KEY_RIGHTCTRL': 'C',
    'KEY_LEFTALT': 'A', 'KEY_RIGHTALT': 'A', 'KEY_LEFTMETA': 'G', 'KEY_RIGHTMETA': 'G',
}


class KeyTracker:
    def __init__(self, layout: dict, base: int = 0):
        self.layout = layout
        self.set_base(base if 0 <= base < len(layout['layers']) else 0)

    def set_base(self, base: int):
        """Selects the layer the keyboard rests on. The host cannot see it change."""
        self.base = base
        self._find_layers()
        self._build_index()
        self.reset()

    def reset(self):
        self.layer = self.base
        self._held: dict[str, tuple[tuple[int, ...], int]] = {}  # code → (positions, layer)
        self._implicit: set[str] = set()                         # modifiers added by the firmware

    @property
    def settled(self) -> bool:
        """Nothing is held, yet a momentary layer is still shown."""
        return not self._held and self.layer != self.base

    # ── Layers ────────────────────────────────────────────────────────────────
    def _effective(self, stack, pos):
        for layer in stack:
            key = self.layout['layers'][layer]['keys'][pos]
            if key['k'] != 'trans':
                return key
        return key

    def _find_layers(self):
        """Walks the layers reachable by holding keys: `stacks` (top first) and the keys to hold."""
        def activate(active):
            grown = True
            while grown:
                grown = False
                for rule in self.layout['conditional']:
                    if active.issuperset(rule['if']) and rule['then'] not in active:
                        active = active | {rule['then']}
                        grown = True
            return active

        start = activate(frozenset({0, self.base}))
        stacks, holds = {}, {}
        seen, queue = {start}, deque([(start, [])])
        while queue:
            active, path = queue.popleft()
            stack = sorted(active, reverse=True)
            top = stack[0] if path else self.base
            if top not in stacks:
                stacks[top], holds[top] = stack, path
            for pos in range(len(self.layout['keys'])):
                target = self._effective(stack, pos).get('h')
                if target is None or target in active or pos in path:
                    continue
                state = activate(active | {target})
                if state not in seen:
                    seen.add(state)
                    queue.append((state, [*path, pos]))
        self._reachable = [self.base, *sorted(set(stacks) - {self.base})]
        for layer in range(len(self.layout['layers'])):
            if layer not in stacks:
                stacks[layer] = sorted({layer, self.base, 0}, key=lambda n: (n != layer, -n))
                holds[layer] = []
        self.stacks, self.holds = stacks, holds

    def _build_index(self):
        """code → [(modifiers, layer, positions)], the most likely origin first."""
        self._index: dict[str, list[tuple[str, int, tuple[int, ...]]]] = {}
        for layer in self._reachable:
            for pos in range(len(self.layout['keys'])):
                for mods, code in self._effective(self.stacks[layer], pos).get('e', []):
                    self._index.setdefault(code, []).append((mods, layer, (pos,)))
        for combo in self.layout['combos']:
            for mods, code in combo['e']:
                self._index.setdefault(code, []).append((mods, self.base, tuple(combo['pos'])))

    def _locate(self, code):
        found = self._index.get(code)
        if not found:
            return None
        mods = ''.join(sorted({MODIFIERS[m] for m in self._implicit}))
        # Without an exact match the modifier came from a caps-word-like feature.
        candidates = ([c for c in found if c[0] == mods] or [c for c in found if not c[0]] or found)
        best = candidates[0]
        on_layer = any(layer == self.layer for _, layer in self._held.values())
        for candidate in candidates:
            if candidate[1] == self.layer and (on_layer or candidate[2] == best[2]):
                return candidate
        return best

    # ── Events ────────────────────────────────────────────────────────────────
    def report(self, pressed: list[str], released: list[str]) -> list[dict]:
        """Processes one HID report and returns messages for the widget."""
        messages = []
        modifiers = [c for c in pressed if c in MODIFIERS]
        keys = [c for c in pressed if c not in MODIFIERS]
        for code in released:
            if code in self._implicit:
                self._implicit.discard(code)
            else:
                messages += self._release(code)
        if keys:
            self._implicit.update(modifiers)
        else:
            keys = modifiers
        for code in keys:
            messages += self._press(code)
        return messages

    def _press(self, code):
        origin = self._locate(code)
        if not origin or code in self._held:
            return []
        _, self.layer, positions = origin
        self._held[code] = (positions, self.layer)
        return [{'type': 'keydown', 'pos': positions, 'layer': self.layer}]

    def _release(self, code):
        if code not in self._held:
            return []
        positions, _ = self._held.pop(code)
        still_held = {p for held, _ in self._held.values() for p in held}
        return [{'type': 'keyup', 'pos': [p for p in positions if p not in still_held]}]
