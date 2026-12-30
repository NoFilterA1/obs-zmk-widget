import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))

from obs_zmk_widget import keymap
from obs_zmk_widget.keymap import LayoutError
from obs_zmk_widget.tracker import KeyTracker

GEOMETRY = ROOT / 'layouts/corne-6col.dtsi'
CUSTOM = ROOT / 'tests/fixtures/custom/corne.keymap'

TWO_KEYS = '''
/ { layout { compatible = "zmk,physical-layout";
    keys = <&key_physical_attrs 100 100 0 0 0 0 0>, <&key_physical_attrs 100 100 100 0 (-1500) 100 50>; }; };
'''


def read(path, geometry=GEOMETRY, labels=None, emits=None):
    return keymap.read_layout(path, geometry, labels or {}, emits or {}, set(), [])


def legends(layout, layer):
    return [key['t'] for key in layout['layers'][layer]['keys']]


class CustomKeymap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = read(CUSTOM, emits={'&ssh': 'LSHIFT'})

    def test_layers(self):
        self.assertEqual([layer['name'] for layer in self.layout['layers']],
                         ['DEFAULT', 'COLEMAK', 'LOWER', 'RAISE', 'ADJUST', 'RGB', 'MOUSE LOCK'])
        self.assertEqual(legends(self.layout, 1)[:12], 'TAB Q W F P B J L U Y ; BSP'.split())
        self.assertEqual(legends(self.layout, 3)[:12], 'TAB ! @ # $ % ^ & * ( ) BSP'.split())

    def test_modified_functions(self):
        lower, adjust = (self.layout['layers'][i]['keys'] for i in (2, 4))
        self.assertEqual((lower[15]['t'], lower[15]['s']), ('⏮', 'DEL'))
        self.assertEqual(lower[15]['e'], [['', 'KEY_PREVIOUSSONG'], ['', 'KEY_DELETE']])
        self.assertEqual([k['t'] for k in adjust[18:22]], ['M←', 'M↓', 'M↑', 'M→'])
        self.assertEqual([k['e'] for k in adjust[31:33]], [[['', 'REL_WHEEL-']], [['', 'REL_WHEEL+']]])

    def test_russian_legends(self):
        base, raised = (self.layout['layers'][i]['keys'] for i in (0, 3))
        self.assertEqual([k['alt']['russian'] for k in base[1:11]], list('ЙЦУКЕНГШЩЗ'))
        self.assertEqual(raised[3]['alt']['russian'], '№')

    def test_layers_reached_by_holding(self):
        tracker = KeyTracker(self.layout)
        self.assertEqual({layer: tracker.holds[layer] for layer in (2, 3, 4)}, {2: [37], 3: [40], 4: [37, 40]})
        self.assertEqual(KeyTracker(self.layout, 1).stacks[4], [4, 3, 2, 1, 0])


class Tracker(unittest.TestCase):
    def setUp(self):
        self.tracker = KeyTracker(read(CUSTOM, emits={'&ssh': 'LSHIFT'}))

    def press(self, *codes):
        messages = self.tracker.report(list(codes), [])
        return [(list(m['pos']), m['layer']) for m in messages]

    def test_base_layer_selects_the_position(self):
        self.assertEqual(self.press('KEY_F'), [([16], 0)])
        self.tracker.set_base(1)
        self.assertEqual(self.press('KEY_F'), [([3], 1)])

    def test_firmware_shift_is_told_from_a_real_one(self):
        self.assertEqual(self.press('KEY_LEFTSHIFT', 'KEY_1'), [([1], 3)])
        self.assertEqual(self.press('KEY_LEFTBRACE'), [([32], 3)])      # "{", the shift is still down
        self.assertEqual(self.tracker.report([], ['KEY_1', 'KEY_LEFTSHIFT']), [{'type': 'keyup', 'pos': [1]}])
        self.tracker.reset()
        self.assertEqual(self.press('KEY_LEFTSHIFT'), [([12], 0)])
        self.assertEqual(self.press('KEY_1'), [([1], 2)])

    def test_caps_word_shift_keeps_the_letter_on_the_base_layer(self):
        self.assertEqual(self.press('KEY_LEFTSHIFT', 'KEY_A'), [([13], 0)])

    def test_modifier_of_a_held_layer(self):
        self.assertEqual(self.press('REL_X-'), [([18], 4)])
        self.assertEqual(self.press('KEY_LEFTCTRL'), [([1], 4)])

    def test_unknown_code_is_ignored(self):
        self.assertEqual(self.press('KEY_KP5'), [])


class Geometry(unittest.TestCase):
    def read_named(self, name, geometry=None, keymap_text=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, name)
            path.write_text(keymap_text or (ROOT / 'layouts/corne.keymap').read_text())
            return read(path, geometry)

    def test_found_by_the_keymap_name(self):
        self.assertEqual(self.read_named('corne.keymap')['keys'], read(ROOT / 'layouts/corne.keymap')['keys'])

    def test_unknown_name_lists_what_fits(self):
        with self.assertRaisesRegex(LayoutError, '42 keys: "foostan/corne/6column", "kgoh/jian/6column"'):
            self.read_named('mine.keymap')
        self.assertEqual(len(self.read_named('mine.keymap', 'kgoh/jian/6column')['keys']), 42)
        with self.assertRaisesRegex(LayoutError, 'no bundled geometry "corne"'):
            self.read_named('mine.keymap', 'corne')

    def test_several_variants_of_one_board(self):
        def keymap_of(count):
            layer = '&trans ' * count
            return f'/ {{ keymap {{ compatible = "zmk,keymap"; base {{ bindings = <{layer}>; }}; }}; }};'

        # the variants of planck differ in the number of keys, those of boardsource3x4 do not
        self.assertEqual(len(self.read_named('planck.keymap', keymap_text=keymap_of(47))['keys']), 47)
        with self.assertRaisesRegex(LayoutError, 'fits several geometries.*horizontal.*vertical'):
            self.read_named('boardsource3x4.keymap', keymap_text=keymap_of(12))

    def test_config_tells_a_file_from_a_bundled_name(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'config.toml')
            for value, expected in (('foostan/corne/6column', 'foostan/corne/6column'),
                                    ('my/board.dtsi', Path(directory, 'my/board.dtsi')), ('', None)):
                path.write_text(f'keymap = "a.keymap"\ngeometry = "{value}"\n')
                self.assertEqual(keymap.load_config(path)['geometry'], expected)


class Behaviors(unittest.TestCase):
    def read_text(self, bindings, extra='', **options):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'test.keymap')
            path.write_text(f'''{TWO_KEYS} {extra}
                / {{ keymap {{ compatible = "zmk,keymap"; base {{ bindings = <{bindings}>; }};
                               upper_layer {{ bindings = <&trans &none>; }}; }}; }};''')
            return read(path, None, **options)

    def test_hold_tap_combo_and_unknown_behavior(self):
        layout = self.read_text('&hm LCTRL A &mystery', '''
            #define HOLD_TAP(NAME, HOLD) NAME: NAME { compatible = "zmk,behavior-hold-tap"; bindings = <HOLD>, <&kp>; };
            / { behaviors { HOLD_TAP(hm, &kp) }; combos { compatible = "zmk,combos";
                esc { key-positions = <0 1>; bindings = <&kp LC(LS(N1))>; }; }; };''')
        tap_hold, unknown = layout['layers'][0]['keys']
        self.assertEqual((tap_hold['t'], tap_hold['s']), ('A', 'CTL'))
        self.assertEqual(unknown['t'], 'mystery')
        self.assertEqual(layout['combos'], [{'pos': [0, 1], 't': 'C+!', 'e': [['CS', 'KEY_1']]}])

    def test_zmk_macro_helper(self):
        layout = self.read_text('&hello &twice A', '''
            / { macros { ZMK_MACRO(hello, wait-ms = <1>; bindings = <&kp H &kp I>;)
                         ZMK_MACRO1(twice, bindings = <&macro_param_1to1 &kp MACRO_PLACEHOLDER>;) }; };''')
        self.assertEqual(legends(layout, 0), ['hello', 'twice'])

    def test_key_codes_of_every_page(self):
        layout = self.read_text('&kp LC(K_UNDO) &kp C_PIP')
        self.assertEqual(layout['layers'][0]['keys'], [
            {'t': 'C+UNDO', 'k': 'key', 'e': [['C', 'KEY_UNDO']]}, {'t': 'PIP', 'k': 'other'}])

    def test_overrides(self):
        layout = self.read_text('&x 1 &x 2', labels={'&x': 'ANY', '&x 2': 'TWO', 'upper_layer': 'Fn'})
        self.assertEqual(legends(layout, 0), ['ANY', 'TWO'])
        self.assertEqual(layout['layers'][1]['name'], 'Fn')

    def test_errors_name_the_place(self):
        cases = {
            '&kp A': 'layer "base" has 1 keys, the geometry has 2',
            '&kp A &mo 7': 'there is no such layer',
            '&kp A &kp B>; } ; #': 'test.keymap:',
        }
        for bindings, message in cases.items():
            with self.subTest(bindings), self.assertRaisesRegex(LayoutError, message):
                self.read_text(bindings)

    def test_include_in_another_encoding(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'corne.keymap')
            path.write_text('#include "inc.dtsi"\n' + (ROOT / 'layouts/corne.keymap').read_text())
            Path(directory, 'inc.dtsi').write_bytes(b'// \xff\n')
            with self.assertRaisesRegex(LayoutError, 'inc.dtsi: not a UTF-8'):
                read(path)

    def test_truncated_keymap(self):
        text = CUSTOM.read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'corne.keymap')
            for part in (0, 0.3, 0.55, 0.7):
                path.write_text(text[:int(len(text) * part)], encoding='utf-8')
                with self.subTest(part), self.assertRaises(LayoutError):
                    read(path)


if __name__ == '__main__':
    unittest.main()
