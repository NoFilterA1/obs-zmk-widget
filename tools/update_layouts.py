#!/usr/bin/env python3
"""Rebuilds layouts/zmk.json from a ZMK checkout.

Usage: tools/update_layouts.py PATH_TO_ZMK
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from obs_zmk_widget import keymap

INCLUDE = re.compile(r'#include <layouts/(.+)\.dtsi>')


def collect(app: Path) -> dict[str, dict]:
    """name → {boards: [keymap names], keys: [[w, h, x, y, rot, rx, ry], ...]}"""
    result = {}
    shared = app / 'dts/layouts'
    for path in sorted(shared.rglob('*.dtsi')):
        for keys in keymap.read_physical_layouts(path).values():
            result[path.relative_to(shared).with_suffix('').as_posix()] = {'boards': set(), 'keys': keys}

    for directory in sorted({path.parent for path in (app / 'boards').rglob('*.keymap')}):
        boards = {directory.name} | {path.stem for path in directory.glob('*.keymap')}
        for path in sorted(directory.iterdir()):
            if path.suffix not in ('.dtsi', '.dts', '.overlay'):
                continue
            source = path.read_text(encoding='utf-8')
            for name in INCLUDE.findall(source):
                if name in result:
                    result[name]['boards'] |= boards
            if '"zmk,physical-layout"' not in source:
                continue
            for title, keys in keymap.read_physical_layouts(path).items():
                slug = re.sub(r'\W+', '-', title.lower()).strip('-')
                result[f'{directory.name}/{slug}'] = {'boards': boards, 'keys': keys}
    return result


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    layouts = collect(Path(sys.argv[1]) / 'app')
    lines = [f'{json.dumps(name)}: {json.dumps({**layout, "boards": sorted(layout["boards"])}, separators=(",", ":"))}'
             for name, layout in sorted(layouts.items())]
    keymap.BUNDLED_LAYOUTS.write_text('{\n' + ',\n'.join(lines) + '\n}\n', encoding='utf-8')
    print(f'{len(layouts)} geometries written to {keymap.BUNDLED_LAYOUTS}')


if __name__ == '__main__':
    main()
