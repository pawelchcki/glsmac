"""Replay the three multiplayer setup/transport recordings through the GSE menus.

The UI worker supplies a failed-connect callback. The test compares modal state
and centered outer frames, and does not infer a provider or painted glyphs.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast


def recording(name):
    cases = json.loads((DIRECTORY / 'cases' / f'{name}.json').read_text())['cases']
    records = json.loads((DIRECTORY / 'observations' / f'smacx-gog-2.0-{name}.json').read_text())['observations']
    assert [r['id'] for r in records] == [c['id'] for c in cases]
    return records[0]['output']


def state(raw):
    title, texts, buttons, selected, entries, _, _ = raw
    if title is None:
        caption = buttons[0] if len(selected) == 2 else None
        return dict(kind='sliding-menu', caption=caption, entries=buttons[int(bool(caption)):], selected=selected[-1:])
    return dict(kind='transport' if title == 'MULTIPLAYER SETUP' else 'host-or-join',
                caption=title, prompt=texts[0], entries=entries, selected=selected, buttons=buttons)


def window(size):
    w, h = size
    x, y = (1024 - w) // 2, (768 - h) // 2
    return [x, y, x + w, y + h]


def compare_checkpoint(raw, cp):
    got = state(raw)
    assert got == cp['state'], (got, cp['state'])
    frames = [r for r in cp['locations']['elements'] if r['role'] == 'window']
    for frame in frames:
        assert window(raw[-1]) == frame['bounds']
    for row in cp['locations']['elements']:
        if row['role'] == 'option':
            assert row['label'] in got['entries'] and row['selected'] == (row['label'] in got['selected'])
    return len(frames)


def replay(runtime):
    suite = dict(id='wave10-multiplayer', script='GLSMAC_data/tests/multiplayer_trace.gls.js',
                 domains=['ui'], evidence='glsmac-regression')
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        snapshot = path / 'scripts.json'
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, path, 90)
        output = (path / 'wave10-multiplayer.log').read_text()
        if result['status'] != 'passed':
            raise RuntimeError(output)
    rows = {}
    for line in output.splitlines():
        if 'MP_UI ' in line:
            key, *data = json.loads(line.split('MP_UI ', 1)[1])
            assert key not in rows
            rows[key] = data
    keys = ['title', 'transport', 'transport-end', 'role', 'selected-join', 'cancel', 'reopen',
            'selected-hotseat', 'hotseat', 'escape']
    trace = recording('multiplayer-setup')['trace']
    assert [state(rows[k]) for k in keys] == trace
    print(f'multiplayer-setup: {len(trace)}/10 complete semantic checkpoints')
    locations = recording('multiplayer-locations')['checkpoints']
    frames = sum(compare_checkpoint(rows[k], cp) for k, cp in zip(keys, locations, strict=True))
    print(f'multiplayer-locations: {len(locations)}/10 states, {frames}/79 element rectangles (outer windows)')
    route = ['title', 'transport', 'role', 'host-form', 'host-first-name', 'host-both-names', 'host-returned',
             'title', 'transport', 'role', 'selected-join', 'join-form', 'join-first-name', 'not-found',
             'after-retry', 'join-returned']
    frames = 0
    checkpoints = recording('tcp-loopback')['checkpoints']
    for key, cp in zip(route, checkpoints, strict=True):
        raw = rows[key]
        if 'surface' not in cp:
            frames += compare_checkpoint(raw, cp)
            continue
        surface = cp['surface']
        title, labels, buttons, _, _, fields, size = raw
        assert title == surface['caption']
        assert buttons == [x['label'] for x in surface['buttons']]
        assert fields == [x['value'] or '' for x in surface['fields']]
        expected_labels = [x['label'] for x in surface['fields']]
        if 'message' in surface:
            expected_labels.append(surface['message']['label'])
        assert labels == expected_labels
        assert window(size) == surface['window_bounds']
        frames += 1
    print(f'tcp-loopback: {len(checkpoints)}/16 semantic checkpoints, {frames} outer frames; injected provider failures')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    replay(parser.parse_args().runtime)
