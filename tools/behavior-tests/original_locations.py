#!/usr/bin/env python3
"""List recorded element rectangles from the pinned original-game probes."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from compare import read_json
from ui.spatial import VIEWPORT_SPACE


ROOT = Path(__file__).resolve().parent
ORIGINALS = {
    '0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01': 'classic',
    '01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf': 'alien-crossfire',
}
UNSPECIFIED = 'unspecified-recorded-space'
LOCAL = 'original-element-local'
NATIVE = 'original-native-unqualified'
HUD_LOCAL = 'original-hud-local'
GEOMETRY_FIELDS = {
    'frame', 'paint', 'plate', 'icon', 'glyph_span', 'bar_track', 'bar_fill',
    'field_outline', 'focus_outline', 'track', 'thumb', 'selection',
}
GEOMETRY_GROUPS = {
    'panes', 'pane_bounds', 'controls', 'side_buttons', 'buttons', 'rectangles',
    'battle_rectangles', 'queue_rows',
}
SPACE_FIELDS = ('coordinate_space', 'bounds_space', 'space')


def is_rectangle(value):
    return (isinstance(value, list) and len(value) == 4 and all(type(n) is int for n in value)
            and value[0] < value[2] and value[1] < value[3])


def json_pointer(parts):
    return '/' + '/'.join(str(part).replace('~', '~0').replace('/', '~1') for part in parts)


def rectangle_field(key):
    return (isinstance(key, str) and
            (key in GEOMETRY_FIELDS or key == 'bounds' or key.endswith(('_bounds', '_frame', '-frame', '_rect'))))


def known_space(key, parent_key, inherited):
    if key == 'viewport_bounds':
        return VIEWPORT_SPACE
    if key == 'local_bounds':
        return LOCAL
    if key == 'native_bounds' or key.startswith('native_'):
        return NATIVE
    if parent_key == 'battle_rectangles':
        return HUD_LOCAL
    return inherited


def walk_rectangles(node, path=(), space=UNSPECIFIED, label=None, checkpoint=None):
    parent_key = path[-1] if path else ''
    if isinstance(node, dict):
        space = next((node[key] for key in SPACE_FIELDS if isinstance(node.get(key), str)), space)
        label = next((node[key] for key in ('label', 'element', 'id') if isinstance(node.get(key), str)), label)
        action = node.get('action')
        phase = action.get('id') if isinstance(action, dict) else node.get('id')
        if any(key in node for key in ('locations', 'state')) and isinstance(phase, str):
            checkpoint = phase
        for key, value in node.items():
            child_path = (*path, key)
            entry_space = known_space(key, parent_key, space)
            if is_rectangle(value) and (rectangle_field(key) or parent_key in GEOMETRY_GROUPS):
                yield child_path, label, checkpoint, entry_space, value
            else:
                yield from walk_rectangles(value, child_path, entry_space, label, checkpoint)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            child_path = (*path, index)
            if (parent_key in GEOMETRY_GROUPS or rectangle_field(parent_key)) and is_rectangle(item):
                yield child_path, label, checkpoint, space, item
            else:
                yield from walk_rectangles(item, child_path, space, label, checkpoint)


def locations(directory):
    for domain in ('ui', 'state_trace'):
        for source in sorted((directory / domain / 'observations').glob('smac*.json')):
            data = read_json(source)
            reference = data.get('reference', {})
            executable = reference.get('executable_sha256')
            if (executable not in ORIGINALS or reference.get('kind') != 'original-executable'
                    or data.get('version') != 1 or not 2 <= data.get('repeat', 0) <= 10):
                continue
            source_name = source.relative_to(directory).as_posix()
            for index, observation in enumerate(data['observations']):
                for path, label, checkpoint, space, bounds in walk_rectangles(observation.get('output')):
                    yield {'source': source_name, 'pointer': json_pointer(('observations', index, 'output', *path)),
                           'edition': ORIGINALS[executable], 'executable_sha256': executable,
                           'repeat': data['repeat'], 'case': observation['id'], 'checkpoint': checkpoint,
                           'label': label, 'space': space, 'bounds': bounds}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--edition', choices=tuple(ORIGINALS.values()))
    parser.add_argument('--case', help='exact recorded case ID')
    parser.add_argument('--space', help='exact recorded coordinate-space name')
    parser.add_argument('--match', help='case-insensitive search across labels and source paths')
    parser.add_argument('--summary', action='store_true', help='count records by coordinate space')
    args = parser.parse_args(argv)
    search = args.match.casefold() if args.match else None
    counts = Counter()
    for entry in locations(ROOT):
        if ((args.edition and entry['edition'] != args.edition) or (args.case and entry['case'] != args.case)
                or (args.space and entry['space'] != args.space)):
            continue
        if search and search not in ' '.join(entry[key] or '' for key in ('label', 'case', 'pointer', 'source')).casefold():
            continue
        if args.summary:
            counts[entry['space']] += 1
        else:
            print(json.dumps(entry, sort_keys=True))
    if args.summary:
        print(json.dumps({'rectangles': counts.total(), 'spaces': dict(sorted(counts.items()))}, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
