"""Reads a ZMK .keymap and a ZMK physical layout, returns what the widget draws and the bridge matches.

The result is a plain JSON-serializable dict:

    keys          [{x, y, w, h, r, rx, ry}]   geometry, 1.0 = one key unit, r in degrees
    layers        [{name, keys: [KEY]}]
    combos        [{pos: [int], t, e}]
    conditional   [{if: [int], then: int}]

KEY fields (all but `t` and `k` are optional):

    t    legend            s    second legend (hold / modified)
    k    key | trans | none | layer | other
    e    what the host sees: [[modifiers, evdev name], ...], modifiers is a sorted subset of "ACGS"
    h    layer active while the key is held
    alt  legends for OS layouts other than US: {"russian": "Й"}
"""

import io
import json
import re
import tomllib
from pathlib import Path

from pcpp import Action, OutputDirective, Preprocessor


class LayoutError(Exception):
    """The configuration, keymap or geometry cannot be used. The message is shown to the user."""


# Geometries of the boards ZMK supports, written by tools/update_layouts.py.
BUNDLED_LAYOUTS = Path(__file__).resolve().parents[2] / 'layouts' / 'zmk.json'


# ── Key names ────────────────────────────────────────────────────────────────
# evdev name, legend, ZMK names [| shifted legend, ZMK names of the shifted symbol]
# The evdev names follow drivers/hid/hid-input.c of the Linux kernel.
_KEY_TABLE = """
KEY_1 1 NUMBER_1 N1 NUM_1 | ! EXCLAMATION EXCL BANG
KEY_2 2 NUMBER_2 N2 NUM_2 | @ AT_SIGN AT ATSN
KEY_3 3 NUMBER_3 N3 NUM_3 | # HASH POUND
KEY_4 4 NUMBER_4 N4 NUM_4 | $ DOLLAR DLLR
KEY_5 5 NUMBER_5 N5 NUM_5 | % PERCENT PRCNT PRCT
KEY_6 6 NUMBER_6 N6 NUM_6 | ^ CARET CRRT
KEY_7 7 NUMBER_7 N7 NUM_7 | & AMPERSAND AMPS
KEY_8 8 NUMBER_8 N8 NUM_8 | * ASTERISK ASTRK STAR
KEY_9 9 NUMBER_9 N9 NUM_9 | ( LEFT_PARENTHESIS LPAR LPRN
KEY_0 0 NUMBER_0 N0 NUM_0 | ) RIGHT_PARENTHESIS RPAR RPRN
KEY_MINUS - MINUS | _ UNDERSCORE UNDER
KEY_EQUAL = EQUAL EQL | + PLUS
KEY_LEFTBRACE [ LEFT_BRACKET LBKT | { LEFT_BRACE LBRC LCUR
KEY_RIGHTBRACE ] RIGHT_BRACKET RBKT | } RIGHT_BRACE RBRC RCUR
KEY_BACKSLASH \\ BACKSLASH BSLH NON_US_HASH NUHS | | PIPE
KEY_BACKSLASH # | ~ TILDE2
KEY_SEMICOLON ; SEMICOLON SEMI SCLN | : COLON COLN
KEY_APOSTROPHE ' SINGLE_QUOTE SQT APOSTROPHE APOS QUOT | " DOUBLE_QUOTES DQT
KEY_GRAVE ` GRAVE GRAV | ~ TILDE TILD
KEY_COMMA , COMMA CMMA | < LESS_THAN LT LABT
KEY_DOT . PERIOD DOT | > GREATER_THAN GT RABT
KEY_SLASH / SLASH FSLH | ? QUESTION QMARK
KEY_102ND \\ NON_US_BACKSLASH NON_US_BSLH NUBS | | PIPE2
KEY_ENTER RET RETURN ENTER RET
KEY_ESC ESC ESCAPE ESC
KEY_BACKSPACE BSP BACKSPACE BSPC BKSP
KEY_TAB TAB TAB
KEY_SPACE SPC SPACE SPC
KEY_CAPSLOCK CAPS CAPSLOCK CAPS CLCK
KEY_SYSRQ PSCR PRINTSCREEN PSCRN PRSC
KEY_SCROLLLOCK SLCK SCROLLLOCK SLCK SCLK
KEY_PAUSE PAUS PAUSE_BREAK PAUS
KEY_INSERT INS INSERT INS
KEY_DELETE DEL DELETE DEL
KEY_HOME HOME HOME
KEY_END END END
KEY_PAGEUP PGUP PAGE_UP PG_UP PGUP
KEY_PAGEDOWN PGDN PAGE_DOWN PG_DN PGDN
KEY_LEFT ← LEFT_ARROW LEFT LARW
KEY_RIGHT → RIGHT_ARROW RIGHT RARW
KEY_UP ↑ UP_ARROW UP UARW
KEY_DOWN ↓ DOWN_ARROW DOWN DARW
KEY_COMPOSE MENU K_APPLICATION K_APP K_CONTEXT_MENU K_CMENU GUI
KEY_NUMLOCK NUM KP_NUMLOCK KP_NUM KP_NLCK
KEY_KPSLASH / KP_DIVIDE KP_SLASH KDIV
KEY_KPASTERISK * KP_MULTIPLY KP_ASTERISK KMLT
KEY_KPMINUS - KP_MINUS KP_SUBTRACT KMIN
KEY_KPPLUS + KP_PLUS KPLS
KEY_KPENTER RET KP_ENTER
KEY_KPDOT . KP_DOT
KEY_KPEQUAL = KP_EQUAL
KEY_LEFTCTRL CTL LEFT_CONTROL LCTRL LCTL
KEY_LEFTSHIFT SHF LEFT_SHIFT LSHIFT LSHFT LSFT
KEY_LEFTALT ALT LEFT_ALT LALT
KEY_LEFTMETA GUI LEFT_GUI LGUI LEFT_WIN LWIN LEFT_COMMAND LCMD LEFT_META LMETA
KEY_RIGHTCTRL CTL RIGHT_CONTROL RCTRL RCTL
KEY_RIGHTSHIFT SHF RIGHT_SHIFT RSHIFT RSHFT RSFT
KEY_RIGHTALT ALT RIGHT_ALT RALT
KEY_RIGHTMETA GUI RIGHT_GUI RGUI RIGHT_WIN RWIN RIGHT_COMMAND RCMD RIGHT_META RMETA
KEY_PLAYPAUSE ⏯ C_PLAY_PAUSE C_PP M_PLAY K_PLAY_PAUSE K_PP
KEY_NEXTSONG ⏭ C_NEXT M_NEXT K_NEXT
KEY_PREVIOUSSONG ⏮ C_PREVIOUS C_PREV M_PREV K_PREVIOUS K_PREV
KEY_STOPCD ⏹ C_STOP M_STOP
KEY_FASTFORWARD ⏩ C_FAST_FORWARD C_FF
KEY_REWIND ⏪ C_REWIND C_RW
KEY_EJECTCD ⏏ C_EJECT M_EJCT
KEY_MUTE MUTE C_MUTE M_MUTE K_MUTE
KEY_VOLUMEUP V+ C_VOLUME_UP C_VOL_UP M_VOLU K_VOLUME_UP K_VOL_UP VOLU
KEY_VOLUMEDOWN V− C_VOLUME_DOWN C_VOL_DN M_VOLD K_VOLUME_DOWN K_VOL_DN VOLD
KEY_BRIGHTNESSUP BRI+ C_BRIGHTNESS_INC C_BRI_INC C_BRI_UP
KEY_BRIGHTNESSDOWN BRI− C_BRIGHTNESS_DEC C_BRI_DEC C_BRI_DN
KEY_CALC CALC C_AL_CALCULATOR C_AL_CALC
KEY_HOMEPAGE WWW C_AC_HOME
KEY_BACK BACK C_AC_BACK
KEY_FORWARD FWD C_AC_FORWARD
KEY_SEARCH FIND C_AC_SEARCH
KEY_REFRESH RFSH C_AC_REFRESH K_REFRESH
KEY_CALC CALC K_CALCULATOR K_CALC
KEY_BACK BACK K_BACK
KEY_FORWARD FWD K_FORWARD
KEY_WWW WWW C_AL_WWW C_MEDIA_WWW K_WWW
KEY_POWER PWR C_POWER C_PWR K_POWER K_PWR
KEY_RESTART RSET C_RESET
KEY_SLEEP SLP C_SLEEP C_SLEEP_MODE K_SLEEP
KEY_COFFEE LOCK C_AL_LOCK C_AL_SCREENSAVER C_AL_COFFEE K_LOCK K_SCREENSAVER K_COFFEE
KEY_SCREENSAVER SAVER C_AL_SCREEN_SAVER
KEY_LOGOFF LOGOFF C_AL_LOGOFF
KEY_UNDO UNDO C_AC_UNDO K_UNDO UNDO
KEY_REDO REDO C_AC_REDO
KEY_AGAIN REDO K_AGAIN K_REDO
KEY_CUT CUT C_AC_CUT K_CUT CUT
KEY_COPY COPY C_AC_COPY K_COPY COPY
KEY_PASTE PASTE C_AC_PASTE K_PASTE PSTE
KEY_FIND FIND C_AC_FIND K_FIND K_FIND2
KEY_STOP STOP C_AC_STOP K_STOP K_STOP3
KEY_HELP HELP C_HELP C_AL_HELP K_HELP
KEY_OPEN OPEN C_AC_OPEN K_EXECUTE K_EXEC
KEY_PROPS PROPS C_AC_PROPERTIES C_AC_PROPS K_MENU
KEY_FRONT SEL K_SELECT
KEY_DELETE CLR CLEAR
KEY_DELETE DEL C_AC_DEL
KEY_INSERT INS C_AC_INSERT C_AC_INS
KEY_NEW NEW C_AC_NEW
KEY_CLOSE CLOSE C_AC_CLOSE
KEY_EXIT EXIT C_AC_EXIT C_QUIT
KEY_SAVE SAVE C_AC_SAVE
KEY_PRINT PRINT C_AC_PRINT
KEY_EDIT EDIT C_AC_EDIT K_EDIT
KEY_CANCEL CANCEL C_AC_CANCEL
KEY_GOTO GOTO C_AC_GOTO
KEY_BOOKMARKS FAV C_AC_BOOKMARKS C_AC_FAVORITES C_AC_FAVOURITES
KEY_ZOOMIN ZOOM+ C_AC_ZOOM_IN
KEY_ZOOMOUT ZOOM− C_AC_ZOOM_OUT
KEY_ZOOMRESET ZOOM C_AC_ZOOM
KEY_FULL_SCREEN FULL C_AC_VIEW_TOGGLE
KEY_SCROLLUP SL↑ C_AC_SCROLL_UP K_SCROLL_UP
KEY_SCROLLDOWN SL↓ C_AC_SCROLL_DOWN K_SCROLL_DOWN
KEY_REPLY REPLY C_AC_REPLY
KEY_FORWARDMAIL FWD C_AC_FORWARD_MAIL
KEY_SEND SEND C_AC_SEND
KEY_SCALE WINS C_AC_DESKTOP_SHOW_ALL_WINDOWS
KEY_ALL_APPLICATIONS APPS C_AC_DESKTOP_SHOW_ALL_APPLICATIONS
KEY_KBD_LAYOUT_NEXT GLOBE C_AC_NEXT_KEYBOARD_LAYOUT_SELECT GLOBE
KEY_PLAY ▶ C_PLAY
KEY_PAUSE ⏸ C_PAUSE
KEY_RECORD ⏺ C_RECORD C_REC
KEY_STOPCD ⏹ K_STOP2
KEY_EJECTCD ⏏ K_EJECT
KEY_SHUFFLE SHUF C_RANDOM_PLAY C_SHUFFLE
KEY_MEDIA_REPEAT LOOP C_REPEAT
KEY_SLOW SLOW C_SLOW C_SLOW2 C_SLOW_TRACKING
KEY_BASSBOOST BASS C_BASS_BOOST
KEY_VOICECOMMAND VOICE C_VOICE_COMMAND
KEY_MUTE MUTE K_MUTE2
KEY_VOLUMEUP V+ K_VOLUME_UP2 K_VOL_UP2
KEY_VOLUMEDOWN V− K_VOLUME_DOWN2 K_VOL_DN2
KEY_BRIGHTNESS_TOGGLE BRI C_BACKLIGHT_TOGGLE C_BKLT_TOG
KEY_BRIGHTNESS_MIN BRI↓ C_BRIGHTNESS_MINIMUM C_BRI_MIN
KEY_BRIGHTNESS_MAX BRI↑ C_BRIGHTNESS_MAXIMUM C_BRI_MAX
KEY_BRIGHTNESS_AUTO AUTO C_BRIGHTNESS_AUTO C_BRI_AUTO
KEY_CHANNELUP CH+ C_CHANNEL_INC C_CHAN_INC
KEY_CHANNELDOWN CH− C_CHANNEL_DEC C_CHAN_DEC
KEY_LAST LAST C_RECALL_LAST C_CHAN_LAST
KEY_VIDEO_NEXT MODE C_MEDIA_STEP C_MODE_STEP
KEY_ASPECT_RATIO ASPECT C_ASPECT
KEY_SUBTITLE SUBS C_CAPTIONS C_SUBTITLES
KEY_CAMERA SNAP C_SNAPSHOT
KEY_INFO INFO C_DATA_ON_SCREEN C_AL_OEM_FEATURES C_AL_TIPS C_AL_TUTORIAL
KEY_RED RED C_RED_BUTTON C_RED
KEY_GREEN GREEN C_GREEN_BUTTON C_GREEN
KEY_BLUE BLUE C_BLUE_BUTTON C_BLUE
KEY_YELLOW YELLOW C_YELLOW_BUTTON C_YELLOW
KEY_MENU MENU C_MENU
KEY_SELECT SEL C_MENU_PICK C_MENU_SELECT
KEY_UP ↑ C_MENU_UP
KEY_DOWN ↓ C_MENU_DOWN
KEY_LEFT ← C_MENU_LEFT
KEY_RIGHT → C_MENU_RIGHT
KEY_ESC ESC C_MENU_ESCAPE C_MENU_ESC
KEY_KPPLUS + C_MENU_INCREASE C_MENU_INC
KEY_KPMINUS - C_MENU_DECREASE C_MENU_DEC
KEY_PC PC C_MEDIA_COMPUTER
KEY_TV TV C_MEDIA_TV
KEY_TV2 CABLE C_MEDIA_CABLE
KEY_SAT SAT C_MEDIA_SATELLITE
KEY_DVD DVD C_MEDIA_DVD
KEY_CD CD C_MEDIA_CD
KEY_VCR VCR C_MEDIA_VCR
KEY_VCR2 VCR+ C_MEDIA_VCR_PLUS
KEY_TAPE TAPE C_MEDIA_TAPE
KEY_TUNER TUNER C_MEDIA_TUNER
KEY_PVR HOME C_MEDIA_HOME
KEY_PHONE PHONE C_MEDIA_PHONE
KEY_VIDEOPHONE VPHONE C_MEDIA_VIDEOPHONE
KEY_PROGRAM GUIDE C_MEDIA_GUIDE
KEY_GAMES GAMES C_MEDIA_GAMES
KEY_MEMO MSGS C_MEDIA_MESSAGES
KEY_CONFIG MEDIA C_AL_CCC
KEY_WORDPROCESSOR WORD C_AL_WORD
KEY_EDITOR TEXT C_AL_TEXT_EDITOR
KEY_SPREADSHEET SHEET C_AL_SPREADSHEET C_AL_SHEET
KEY_GRAPHICSEDITOR PAINT C_AL_GRAPHICS_EDITOR
KEY_PRESENTATION SLIDES C_AL_PRESENTATION
KEY_DATABASE DB C_AL_DATABASE C_AL_DB
KEY_MAIL MAIL C_AL_EMAIL C_AL_MAIL
KEY_NEWS NEWS C_AL_NEWS
KEY_VOICEMAIL VMAIL C_AL_VOICEMAIL
KEY_ADDRESSBOOK PEOPLE C_AL_CONTACTS C_AL_ADDRESS_BOOK
KEY_CALENDAR CAL C_AL_CALENDAR C_AL_CAL
KEY_TASKMANAGER TASKS C_AL_TASK_MANAGER
KEY_JOURNAL LOG C_AL_JOURNAL
KEY_FINANCE MONEY C_AL_FINANCE
KEY_PLAYER PLAYER C_AL_AV_CAPTURE_PLAYBACK
KEY_FILE FILES C_AL_MY_COMPUTER C_AL_FILE_BROWSER C_AL_FILES
KEY_CHAT CHAT C_AL_NETWORK_CHAT C_AL_CHAT
KEY_MESSENGER IM C_AL_INSTANT_MESSAGING C_AL_IM
KEY_CONTROLPANEL SETUP C_AL_CONTROL_PANEL
KEY_APPSELECT TASK C_AL_SELECT_TASK
KEY_NEXT TASK→ C_AL_NEXT_TASK
KEY_PREVIOUS TASK← C_AL_PREVIOUS_TASK C_AL_PREV_TASK
KEY_DOCUMENTS DOCS C_AL_DOCUMENTS C_AL_DOCS
KEY_SPELLCHECK SPELL C_AL_SPELLCHECK C_AL_SPELL
KEY_KEYBOARD KBD C_AL_KEYBOARD_LAYOUT
KEY_IMAGES IMAGES C_AL_IMAGE_BROWSER C_AL_IMAGES
KEY_AUDIO MUSIC C_AL_AUDIO_BROWSER C_AL_AUDIO C_AL_MUSIC
KEY_VIDEO MOVIES C_AL_MOVIE_BROWSER C_AL_MOVIES
KEY_KBDINPUTASSIST_PREV KBIA← C_KEYBOARD_INPUT_ASSIST_PREVIOUS C_KBIA_PREV
KEY_KBDINPUTASSIST_NEXT KBIA→ C_KEYBOARD_INPUT_ASSIST_NEXT C_KBIA_NEXT
KEY_KBDINPUTASSIST_PREVGROUP KBIA⇤ C_KEYBOARD_INPUT_ASSIST_PREVIOUS_GROUP C_KBIA_PREV_GRP
KEY_KBDINPUTASSIST_NEXTGROUP KBIA⇥ C_KEYBOARD_INPUT_ASSIST_NEXT_GROUP C_KBIA_NEXT_GRP
KEY_KBDINPUTASSIST_ACCEPT KBIA✓ C_KEYBOARD_INPUT_ASSIST_ACCEPT C_KBIA_ACCEPT
KEY_KBDINPUTASSIST_CANCEL KBIA✗ C_KEYBOARD_INPUT_ASSIST_CANCEL C_KBIA_CANCEL
KEY_RO RO INTERNATIONAL_1 INT1 INT_RO
KEY_KATAKANAHIRAGANA かな INTERNATIONAL_2 INT2 INT_KATAKANAHIRAGANA INT_KANA
KEY_YEN ¥ INTERNATIONAL_3 INT3 INT_YEN
KEY_HENKAN 変換 INTERNATIONAL_4 INT4 INT_HENKAN
KEY_MUHENKAN 無変換 INTERNATIONAL_5 INT5 INT_MUHENKAN
KEY_KPJPCOMMA , INTERNATIONAL_6 INT6 INT_KPJPCOMMA
KEY_HANGEUL 한/영 LANGUAGE_1 LANG1 LANG_HANGEUL
KEY_HANJA 한자 LANGUAGE_2 LANG2 LANG_HANJA
KEY_KATAKANA カナ LANGUAGE_3 LANG3 LANG_KATAKANA
KEY_HIRAGANA ひら LANGUAGE_4 LANG4 LANG_HIRAGANA
KEY_ZENKAKUHANKAKU 半角 LANGUAGE_5 LANG5 LANG_ZENKAKUHANKAKU
KEY_KPCOMMA , KP_COMMA
KEY_KPLEFTPAREN ( KP_LEFT_PARENTHESIS KP_LPAR
KEY_KPRIGHTPAREN ) KP_RIGHT_PARENTHESIS KP_RPAR
"""

KEYS: dict[str, tuple[str, str, str]] = {}  # ZMK name → (modifiers, evdev name, legend)
_SHIFTED: dict[str, str] = {}               # evdev name → shifted legend


def _build_key_table():
    for line in _KEY_TABLE.strip().splitlines():
        # split at " | " followed by a legend; the legend itself may be "|"
        plain, _, shifted = line.partition(' | ')
        code, legend, *names = plain.split()
        for name in names:
            KEYS[name] = ('', code, legend)
        if shifted:
            legend, *names = shifted.split()
            _SHIFTED.setdefault(code, legend)
            for name in names:
                KEYS[name] = ('S', code, legend)
    for char in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
        KEYS[char] = ('', f'KEY_{char}', char)
    for n in range(1, 25):
        KEYS[f'F{n}'] = ('', f'KEY_F{n}', f'F{n}')
    for n in range(10):
        KEYS[f'KP_NUMBER_{n}'] = KEYS[f'KP_N{n}'] = ('', f'KEY_KP{n}', str(n))


_build_key_table()

MOUSE_BUTTONS = {
    'MB1': ('BTN_LEFT', 'MB1'), 'LCLK': ('BTN_LEFT', 'MB1'),
    'MB2': ('BTN_RIGHT', 'MB2'), 'RCLK': ('BTN_RIGHT', 'MB2'),
    'MB3': ('BTN_MIDDLE', 'MB3'), 'MCLK': ('BTN_MIDDLE', 'MB3'),
    'MB4': ('BTN_SIDE', 'MB4'), 'MB5': ('BTN_EXTRA', 'MB5'),
}

# Every evdev key name a keymap can produce; the bridge ignores all others.
EVDEV_NAMES = {code for _, code, _ in KEYS.values()} | {code for code, _ in MOUSE_BUTTONS.values()}

# Legends of the letter area in OS layouts, listed in the order of _US_ROW.
_US_ROW = "qwertyuiop[]asdfghjkl;'`zxcvbnm,./"
_OS_LAYOUTS = {
    'russian': 'йцукенгшщзхъфывапролджэёячсмитьбю.',
    'colemak': "qwfpbjluy;[]arstgmneio'`zxcdvkh,./",
}
_RUSSIAN_SHIFTED = {
    'KEY_2': '"', 'KEY_3': '№', 'KEY_4': ';', 'KEY_6': ':', 'KEY_7': '?',
    'KEY_SLASH': ',', 'KEY_BACKSLASH': '/',
}
_US_CODE = {legend.lower(): code for mods, code, legend in KEYS.values()
            if not mods and len(legend) == 1 and not code.startswith('KEY_KP')}
_OS_LEGENDS = {
    layout: {_US_CODE[us]: char.upper() for us, char in zip(_US_ROW, row, strict=True)}
    for layout, row in _OS_LAYOUTS.items()
}


def _os_legends(mods: str, code: str, us_legend: str) -> dict[str, str]:
    """Legends that differ from the US one, by OS layout."""
    result = {}
    for layout, table in _OS_LEGENDS.items():
        legend = None
        if mods == '':
            legend = table.get(code)
        elif mods == 'S':
            if layout == 'russian' and code in _RUSSIAN_SHIFTED:
                legend = _RUSSIAN_SHIFTED[code]
            elif table.get(code, '').isalpha():
                legend = '⇧' + table[code]
        if legend and legend != us_legend and legend != '⇧' + us_legend:
            result[layout] = legend
    return result


# ── Devicetree subset ────────────────────────────────────────────────────────
# ZMK_MACRO, ZMK_MACRO1 and ZMK_MACRO2 from ZMK's own dts/behaviors/macros.dtsi
_ZMK_MACROS = [
    f'ZMK_MACRO{suffix}(name,...) name: name {{ compatible = "zmk,behavior-macro{kind}"; __VA_ARGS__ }};'
    for suffix, kind in (('', ''), ('1', '-one-param'), ('2', '-two-param'))
]


class _Preprocessor(Preprocessor):
    """C preprocessor that keeps ZMK names symbolic: headers it cannot find are skipped."""

    def __init__(self, path: Path, files: set[Path]):
        super().__init__()
        self.missing: list[str] = []
        self.files = files
        self.line_directive = '#line'
        for macro in _ZMK_MACROS:
            self.define(macro)
        for directory in (path.parent, path.parent / 'dts', path.parent / 'include'):
            self.add_path(str(directory))

    def on_include_not_found(self, is_malformed, is_system_include, curdir, includepath):
        if not is_system_include:
            self.missing.append(includepath)
        raise OutputDirective(Action.IgnoreAndRemove)

    def on_file_open(self, is_system_include, includepath):
        path = Path(includepath)
        try:
            source = path.read_text(encoding='utf-8')  # on an OSError pcpp tries the next directory
        except UnicodeDecodeError:
            raise LayoutError(f'{path.name}: not a UTF-8 text file') from None
        self.files.add(path.resolve())
        return io.StringIO(source)

    def on_error(self, file, line, msg):
        raise LayoutError(f'{Path(file).name}:{line}: {msg}')


_TOKEN = re.compile(r'''
    \#line\s+(?P<line>\d+)\s+"(?P<file>[^"]*)"
  | (?P<nl>\n)
  | (?P<ws>[^\S\n]+)
  | (?P<tok> "(?:\\.|[^"\\])*" | /[\w-]+/ | &?[\w#][\w#.+?@-]* | -?\d\w* | [^\s] )
''', re.X)


class _Node:
    def __init__(self, name='', where=''):
        self.name = name
        self.where = where
        self.label = ''
        self.props: dict[str, list[str]] = {}
        self.children: dict[str, _Node] = {}

    def string(self, prop):
        value = self.props.get(prop)
        return value[0][1:-1] if value and value[0].startswith('"') else None

    def walk(self):
        yield self
        for child in self.children.values():
            yield from child.walk()


class _Tree:
    """Nodes of one devicetree source, with everything the parser does not need skipped."""

    def __init__(self, path: Path, files: set[Path]):
        try:
            source = path.read_text(encoding='utf-8')
        except OSError as e:
            raise LayoutError(f'{path.name}: {e.strerror}') from None
        except UnicodeDecodeError:
            raise LayoutError(f'{path.name}: not a UTF-8 text file') from None
        pre = _Preprocessor(path, files)
        pre.parse(source, str(path))
        out = io.StringIO()
        pre.write(out)
        self.missing = pre.missing
        self.root = _Node('/')
        self.labels: dict[str, _Node] = {}
        self._tokens = self._tokenize(out.getvalue(), path.name)
        self._at = 0
        while self._at < len(self._tokens):
            self._statement(self.root)

    @staticmethod
    def _tokenize(text, name):
        tokens, line = [], 1
        for m in _TOKEN.finditer(text):
            if m['tok']:
                tokens.append((m['tok'], f'{name}:{line}'))
            elif m['nl']:
                line += 1
            elif m['line']:
                line, name = int(m['line']) - 1, Path(m['file']).name
        return tokens

    def _statement(self, parent: _Node):
        """Property, child node or directive; leaves the position after its end."""
        start = self._at
        where = self._tokens[start][1]
        head = []
        while self._at < len(self._tokens):
            token = self._tokens[self._at][0]
            self._at += 1
            if token == '{':
                self._body(self._open_node(parent, head, where), where)
                return
            if token == '=':
                parent.props[''.join(head)] = self._value(where)
                return
            if token == ';':
                if head and not head[0].startswith('/'):
                    parent.props[''.join(head)] = []
                return
            if token == '}':
                raise LayoutError(f'{self._tokens[self._at - 1][1]}: unexpected "}}"')
            head.append(token)
        raise LayoutError(f'{where}: unfinished statement, ";" is missing')

    def _open_node(self, parent, head, where):
        if head == ['/']:
            return self.root
        if len(head) == 1 and head[0].startswith('&'):
            # An override of a node defined elsewhere; unknown ones belong to ZMK itself.
            return self.labels.get(head[0][1:]) or _Node(head[0], where)
        labels = head[:-1:2]
        name = head[-1] if head else ''
        if not name or head[1::2] != [':'] * len(labels):
            raise LayoutError(f'{where}: cannot read the node header "{" ".join(head)}"')
        node = parent.children.setdefault(name, _Node(name, where))
        for label in labels:
            self.labels[label] = node
            node.label = node.label or label
        return node

    def _body(self, node, where):
        while self._at < len(self._tokens):
            if self._tokens[self._at][0] == '}':
                self._at += 1
                if self._at < len(self._tokens) and self._tokens[self._at][0] == ';':
                    self._at += 1
                    return
                raise LayoutError(f'{self._tokens[self._at - 1][1]}: ";" is missing after "}}"')
            self._statement(node)
        raise LayoutError(f'{where}: "{{" is never closed')

    def _value(self, where):
        value = []
        while self._at < len(self._tokens):
            token = self._tokens[self._at][0]
            self._at += 1
            if token == ';':
                return value
            if token in '{}':
                break
            value.append(token)
        raise LayoutError(f'{where}: ";" is missing after the property value')


def _cells(tokens: list[str]) -> list[str]:
    """Contents of <...> groups as cells; a call or a parenthesized expression is one cell."""
    cells, depth, glue = [], 0, False
    for token in tokens:
        if depth == 0 and token in ('<', '>', ','):
            glue = False
            continue
        if token == '(' and depth == 0 and not glue:
            cells.append('')
        if depth or token == '(':
            cells[-1] += token
            depth += (token == '(') - (token == ')')
            glue = False
        else:
            cells.append(token)
            glue = token[0].isalpha() or token[0] == '_'
    return cells


def _bindings(tokens: list[str]) -> list[list[str]]:
    """Splits a bindings property: [['kp', 'A'], ['mo', '1'], ...]."""
    result = []
    for cell in _cells(tokens):
        if cell.startswith('&'):
            result.append([cell[1:]])
        elif result:
            result[-1].append(cell)
        else:
            raise LayoutError(f'"{cell}" stands before the first &behavior')
    return result


def _integers(node: _Node, prop: str) -> list[int]:
    try:
        return [int(cell.strip('()'), 0) for cell in _cells(node.props.get(prop, []))]
    except ValueError as e:
        raise LayoutError(f'{node.where}: "{prop}" must contain numbers ({e})') from None


# ── Behaviors → legends ──────────────────────────────────────────────────────
_MODIFIER_CALL = re.compile(r'[LR]([SCAG])\((.*)\)$')
_HOLD_LAYER = ('mo', 'sl')
_SWITCH_LAYER = ('to', 'tog')
_PLAIN_LEGENDS = {
    'key_repeat': 'RPT', 'caps_word': 'CAPS WORD', 'sys_reset': 'RST', 'reset': 'RST',
    'bootloader': 'BOOT', 'studio_unlock': 'STUDIO', 'soft_off': 'OFF', 'bl': 'BL', 'ext_power': 'PWR',
}


class _Legends:
    def __init__(self, tree: _Tree, layer_names: list[str], labels: dict, emits: dict, warnings: list[str]):
        self.nodes = tree.labels
        self.layer_names = layer_names
        self.labels = labels
        self.emits = emits
        self.warnings = warnings

    def key(self, binding: list[str], depth=0) -> dict:
        text = '&' + ' '.join(binding)
        name = '&' + binding[0]
        key = self._behavior(binding, depth)
        label = self.labels.get(text, self.labels.get(name))
        if label is not None:
            key['t'] = label
            key.pop('s', None)
            key.pop('alt', None)
        code = self.emits.get(text, self.emits.get(name))
        if code is not None:
            key['e'] = self._keycode(code).get('e', [])
        return key

    def _behavior(self, binding, depth):
        name, params = binding[0], binding[1:]
        if depth > 8:
            raise LayoutError(f'behavior &{name} refers to itself')
        node = self.nodes.get(name)
        compatible = (node.string('compatible') or '') if node else ''
        if compatible.startswith('zmk,behavior-'):
            return self._custom(node, compatible.removeprefix('zmk,behavior-'), name, params, depth)

        if name == 'trans':
            return {'t': '', 'k': 'trans'}
        if name == 'none':
            return {'t': '', 'k': 'none'}
        if name in ('kp', 'kt', 'sk') and params:
            return self._keycode(params[0])
        if name in _HOLD_LAYER + _SWITCH_LAYER and params:
            return self._layer(name, params[0])
        if name == 'mt' and len(params) == 2:
            return self._hold_tap(self._keycode(params[0]), self._keycode(params[1]))
        if name == 'lt' and len(params) == 2:
            return self._hold_tap(self._layer('mo', params[0]), self._keycode(params[1]))
        if name == 'gresc':
            return self._alternatives([self._keycode('ESC'), self._keycode('GRAVE')])
        if name == 'mkp' and params and params[0] in MOUSE_BUTTONS:
            code, legend = MOUSE_BUTTONS[params[0]]
            return {'t': legend, 'k': 'key', 'e': [['', code]]}
        if name in ('mmv', 'msc') and params:
            return self._motion(name, params[0])
        if name in ('bt', 'out', 'rgb_ug'):
            prefix = {'bt': 'BT ', 'out': '', 'rgb_ug': ''}[name]
            return {'t': prefix + self._constant(params), 'k': 'other'}
        if name in _PLAIN_LEGENDS:
            return {'t': _PLAIN_LEGENDS[name], 'k': 'other'}
        return self._unknown(name, params, None)

    def _custom(self, node, kind, name, params, depth):
        inner = _bindings(node.props.get('bindings', []))
        title = node.string('display-name') or name.replace('_', ' ')
        if kind == 'macro' or kind.startswith('macro-'):
            return {'t': title, 'k': 'other'}
        if kind == 'hold-tap' and len(inner) == 2 and len(params) == 2:
            hold, tap = ([b[0], p] if len(b) == 1 else b for b, p in zip(inner, params, strict=True))
            return self._hold_tap(self.key(hold, depth + 1), self.key(tap, depth + 1))
        if kind == 'sticky-key' and inner:
            return self.key(inner[0] + params, depth + 1)
        if kind in ('mod-morph', 'tap-dance') and inner:
            return self._alternatives([self.key(b, depth + 1) for b in inner])
        return self._unknown(name, params, node.string('display-name'))

    def _unknown(self, name, params, title):
        """A behavior implemented in C. A key code among its parameters is taken for what it types."""
        codes = [p for p in params if self._resolve(p)]
        if codes:
            keys = [self._keycode(p) for p in codes]
            return self._hold_tap(*keys[:2]) if len(keys) > 1 else keys[0]
        return {'t': title if title and not params else self._constant(params) or name, 'k': 'other'}

    @staticmethod
    def _constant(params):
        """BT_SEL 0 → "0", RGB_BRI_CMD → "BRI"."""
        words = [re.sub(r'^(BT|OUT|RGB|BL|EP)_|_CMD$|^BT_SEL$', '', p) for p in params]
        return ' '.join(w.replace('_', ' ') for w in words if w and w != 'SEL')

    def _layer(self, name, param):
        try:
            layer = int(param.strip('()'), 0)
            title = self.layer_names[layer]
        except (ValueError, IndexError):
            raise LayoutError(f'&{name} {param}: there is no such layer') from None
        if name in _HOLD_LAYER:
            return {'t': title, 'k': 'layer', 'h': layer}
        return {'t': '→' + title, 'k': 'layer'}

    @staticmethod
    def _hold_tap(hold, tap):
        key = {**tap, 's': hold['t'], 'e': tap.get('e', []) + hold.get('e', [])}
        if 'h' in hold:
            key['h'] = hold['h']
        return key

    @staticmethod
    def _alternatives(keys):
        """First binding is the main legend, the next different one goes to the second line."""
        key = dict(keys[0])
        emitted = []
        for k in keys:
            emitted += [e for e in k.get('e', []) if e not in emitted]
        if emitted:
            key['e'] = emitted
        key.pop('s', None)
        if len(keys) > 1 and keys[1]['t'] not in ('', key['t']):
            key['s'] = keys[1]['t']
        return key

    @staticmethod
    def _motion(name, param):
        """&mmv / &msc: direction from MOVE_LEFT, SCRL_UP, MOVE_X(-600)."""
        axis, minus = None, False
        if m := re.match(r'(?:MOVE|SCRL)_(LEFT|RIGHT|UP|DOWN)$', param):
            axis = 'X' if m[1] in ('LEFT', 'RIGHT') else 'Y'
            # a positive wheel value scrolls up, a positive pointer Y moves down
            minus = m[1] in (('LEFT', 'DOWN') if name == 'msc' else ('LEFT', 'UP'))
        elif m := re.match(r'MOVE_([XY])\(\(*(-?)', param):
            axis, minus = m[1], bool(m[2])
        if not axis:
            return {'t': 'MOUSE' if name == 'mmv' else 'SCROLL', 'k': 'other'}
        if name == 'mmv':
            code, arrows = f'REL_{axis}', '←→' if axis == 'X' else '↑↓'
        else:
            code, arrows = ('REL_HWHEEL', '←→') if axis == 'X' else ('REL_WHEEL', '↓↑')
        return {'t': ('M' if name == 'mmv' else 'SL') + arrows[not minus], 'k': 'key',
                'e': [['', code + ('-' if minus else '+')]]}

    @classmethod
    def _resolve(cls, param):
        """LC(LS(N1)) → ('CS', 'KEY_1', 'C+!'), None for anything that is not a key code."""
        if m := _MODIFIER_CALL.match(param):
            inner = cls._resolve(m[2])
            if not inner:
                return None
            mods, code, legend = inner
            legend = _SHIFTED[code] if m[1] == 'S' and not mods and code in _SHIFTED else f'{m[1]}+{legend}'
            return ''.join(sorted(set(mods + m[1]))), code, legend
        while param.startswith('(') and param.endswith(')'):
            param = param[1:-1]
        return KEYS.get(param)

    def _keycode(self, param):
        resolved = self._resolve(param)
        if not resolved:
            self.warnings.append(f'unknown key code "{param}": it will not light up')
            return {'t': re.sub(r'^(C_AL|C_AC|C|K)_', '', param).replace('_', ' '), 'k': 'other'}
        mods, code, legend = resolved
        key = {'t': legend, 'k': 'key', 'e': [[mods, code]]}
        if alt := _os_legends(mods, code, legend):
            key['alt'] = alt
        return key


# ── Files → layout ───────────────────────────────────────────────────────────
def _find(tree: _Tree, compatible: str) -> _Node | None:
    return next((n for n in tree.root.walk() if n.string('compatible') == compatible), None)


def read_physical_layouts(path: Path) -> dict[str, list[list[int]]]:
    """Every physical layout in a devicetree file: name → [[w, h, x, y, rot, rx, ry], ...]."""
    return _physical_layouts(_Tree(path, set()))


def _physical_layouts(tree: _Tree) -> dict[str, list[list[int]]]:
    layouts = {}
    for node in tree.root.walk():
        if node.string('compatible') != 'zmk,physical-layout':
            continue
        keys = []
        for binding in _bindings(node.props.get('keys', [])):
            try:
                w, h, x, y, r, rx, ry = (int(cell.strip('()')) for cell in binding[1:])
            except ValueError:
                raise LayoutError(f'{node.where}: key {len(keys)} must be '
                                  '"&key_physical_attrs w h x y rot rx ry"') from None
            keys.append([w, h, x, y, r, rx, ry])
        if keys:
            layouts[node.string('display-name') or node.name] = keys
    return layouts


def _choose_geometry(tree: _Tree, keymap: Path, geometry: Path | str | None, count: int,
                     files: set[Path]) -> list[list[int]]:
    """Geometry with `count` keys: from a file, by its bundled name, or found by the keymap name."""
    if isinstance(geometry, Path) or (geometry is None and _find(tree, 'zmk,physical-layout')):
        source = geometry or keymap
        if geometry:
            files.add(geometry)
            tree = _Tree(geometry, files)
        layouts = _physical_layouts(tree)
        if not layouts:
            raise LayoutError(f'{source.name}: no node with compatible = "zmk,physical-layout" and keys')
        # a file may describe several variants of a keyboard; a wrong count is reported with the layer
        return next((keys for keys in layouts.values() if len(keys) == count), next(iter(layouts.values())))

    bundled = json.loads(BUNDLED_LAYOUTS.read_text(encoding='utf-8'))
    if geometry:
        if geometry not in bundled:
            raise LayoutError(f'there is no bundled geometry "{geometry}", see layouts/README.md')
        return bundled[geometry]['keys']
    fitting = {name: layout for name, layout in bundled.items() if len(layout['keys']) == count}
    own = [name for name, layout in fitting.items() if keymap.stem in layout['boards']]
    if len(own) == 1:
        return fitting[own[0]]['keys']
    names = ', '.join(f'"{name}"' for name in own or fitting)
    if own:
        raise LayoutError(f'{keymap.name} fits several geometries, set "geometry" to one of: {names}')
    hint = f' or to a bundled one with {count} keys: {names}' if names else ''
    raise LayoutError(f'no bundled geometry is known for {keymap.name}, set "geometry" to a file '
                      f'(see layouts/README.md){hint}')


def _layer_name(node: _Node, labels: dict) -> str:
    if node.name in labels:
        return labels[node.name]
    name = node.string('display-name') or node.string('label') or node.name
    return re.sub(r'[ _-]layer$', '', name, flags=re.I).replace('_', ' ').upper()


def read_layout(keymap: Path, geometry: Path | str | None, labels: dict, emits: dict,
                files: set[Path], warnings: list[str]) -> dict:
    """Parses the files. `files` collects every file read, `warnings` what was skipped.

    `geometry` is a file, the name of a bundled geometry, or None to find a suitable one.
    """
    files.add(keymap)
    tree = _Tree(keymap, files)
    warnings += [f'{keymap.name}: include "{name}" not found, skipped' for name in tree.missing]
    node = _find(tree, 'zmk,keymap')
    if not node:
        raise LayoutError(f'{keymap.name}: no node with compatible = "zmk,keymap"')
    layer_nodes = [n for n in node.children.values() if 'bindings' in n.props]
    if not layer_nodes:
        raise LayoutError(f'{keymap.name}: the keymap has no layers')
    count = len(_bindings(layer_nodes[0].props['bindings']))
    keys = [{'x': x / 100, 'y': y / 100, 'w': w / 100, 'h': h / 100, 'r': r / 100, 'rx': rx / 100, 'ry': ry / 100}
            for w, h, x, y, r, rx, ry in _choose_geometry(tree, keymap, geometry, count, files)]

    legends = _Legends(tree, [_layer_name(n, labels) for n in layer_nodes], labels, emits, warnings)
    layers = []
    for n, name in zip(layer_nodes, legends.layer_names, strict=True):
        try:
            layer_keys = [legends.key(b) for b in _bindings(n.props['bindings'])]
        except LayoutError as e:
            raise LayoutError(f'{n.where}: layer "{n.name}": {e}') from None
        if len(layer_keys) != len(keys):
            raise LayoutError(f'{n.where}: layer "{n.name}" has {len(layer_keys)} keys, '
                              f'the geometry has {len(keys)}')
        layers.append({'name': name, 'keys': layer_keys})

    combos = []
    if parent := _find(tree, 'zmk,combos'):
        for n in parent.children.values():
            positions = _integers(n, 'key-positions')
            bindings = _bindings(n.props.get('bindings', []))
            if not positions or not bindings or max(positions) >= len(keys):
                raise LayoutError(f'{n.where}: combo "{n.name}" has no bindings or a wrong key position')
            key = legends.key(bindings[0])
            combos.append({'pos': positions, 't': key['t'], 'e': key.get('e', [])})

    conditional = []
    if parent := _find(tree, 'zmk,conditional-layers'):
        for n in parent.children.values():
            sources, target = _integers(n, 'if-layers'), _integers(n, 'then-layer')
            if not sources or len(target) != 1 or max(sources + target) >= len(layers):
                raise LayoutError(f'{n.where}: conditional layer "{n.name}" refers to a missing layer')
            conditional.append({'if': sources, 'then': target[0]})

    return {'keys': keys, 'layers': layers, 'combos': combos, 'conditional': conditional}


def load_config(path: Path) -> dict:
    """config.toml with file paths made absolute."""
    try:
        config = tomllib.loads(path.read_text(encoding='utf-8'))
    except OSError as e:
        raise LayoutError(f'{path.name}: {e.strerror}') from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise LayoutError(f'{path.name}: {e}') from None

    for name, kind in (('keymap', str), ('geometry', str), ('device', str), ('base_layer', int),
                       ('labels', dict), ('emits', dict)):
        if name in config and not isinstance(config[name], kind):
            raise LayoutError(f'{path.name}: "{name}" has a wrong type')
    for table in ('labels', 'emits'):
        if not all(isinstance(value, str) for value in config.get(table, {}).values()):
            raise LayoutError(f'{path.name}: values in [{table}] must be strings')
    if not config.get('keymap'):
        raise LayoutError(f'{path.name}: "keymap" is not set')

    def resolve(value):
        try:
            return path.parent / Path(value).expanduser()
        except RuntimeError as e:  # "~name" of a user that does not exist
            raise LayoutError(f'{path.name}: {value}: {e}') from None

    geometry = config.get('geometry') or None
    if geometry and Path(geometry).suffix:  # names of bundled geometries have no suffix
        geometry = resolve(geometry)
    return {
        'keymap': resolve(config['keymap']),
        'geometry': geometry,
        'device': config.get('device', 'auto'),
        'base_layer': config.get('base_layer', 0),
        'labels': config.get('labels', {}),
        'emits': config.get('emits', {}),
    }
