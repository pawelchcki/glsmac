"""Replay the two classic Explore pod recordings against native actors and mounted HUD controls."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))
from fast import ROOT, create_snapshot, parse_output
from protocol import fingerprint, probe_request

SUITES = ('classic-stock-pod-guide', 'classic-stock-pod-west')
SCRIPT = 'GLSMAC_data/tests/stock_colony_guides.gls.js'


def load(suite):
    request = probe_request(json.loads((HERE / 'cases' / f'{suite}.json').read_text()))
    frozen = json.loads((HERE / 'observations' / f'smac-gog-{suite}.json').read_text())
    case, = request['cases']
    record, = frozen['observations']
    if (fingerprint(request) != frozen['suite_sha256'] or fingerprint(case) != record['case_sha256']
            or record['id'] != case['id'] or case['input']['prefix'] != record['output']['prefix']
            or case['input']['viewport'] != record['output']['size']):
        raise ValueError(f'{suite}: recording and case inputs disagree')
    return record['output']['trace']


def compare(point, actual):
    loc = point['locations']
    hud = loc.get('rover', loc)
    checks = []

    def check(field, seen, expected):
        if seen != expected:
            raise ValueError(f"{point['id']}/{field}: {seen!r} != {expected!r}")
        checks.append(field)

    campaign = hud['campaign']
    check('year', f"MISSION YEAR {actual['year']}", campaign['year']['label'])
    check('treasury', f"ENERGY: {actual['credits']}", campaign['energy']['label'])
    guide = actual['guide']
    check('guide visible', guide is not None, 'highlight' in hud)
    if guide is not None:
        check('highlight', guide['lines'][0], hud['highlight']['label'])
        check('line count', len(guide['lines']), len(hud['text_bounds']))
        check('frame', guide['frame'], hud['frame'])
        buttons = hud.get('buttons', {'close': hud.get('close')})
        check('buttons', dict(guide['buttons']), {b['glyph']['label']: b['bounds'] for b in buttons.values()})
        check('illustration', guide.get('illustration'), hud.get('illustration', {}).get('bounds'))
    else:
        check('selected location', actual['tile'].replace(' ', ''), hud['tile']['label'])
        unit = hud.get('unit', hud)
        if unit.get('name', {}).get('label') == 'COLONY POD':
            x, y = actual['pod']
            check('native Pod position', f'({x},{y})', hud['tile']['label'])
        for key in ('name', 'home', 'strength', 'moves', 'orders'):
            if key in unit:
                check(key, unit[key]['label'] in actual['unit'], True)
        for key in ('elevation', 'terrain'):
            if key in hud:
                check(key, hud[key]['label'] in actual['terrain'], True)
    base = loc.get('map', {}).get('base') or hud.get('base')
    if base:
        check('capital', actual['city'].upper(), base['title']['label'])
        label = base['project']['label']
        check('governor', actual['governor'], label.startswith('(GOV: '))
        check('capital project', "(GOV: " + actual['project'].replace('_', ' ') + ")", label)

    check('founding refusal', actual['notice'], loc.get('build-refusal', {}).get('label', ''))
    return len(checks)


def replay(runtime):
    references = [(suite, load(suite)) for suite in SUITES]
    with tempfile.TemporaryDirectory(prefix='stock-pod-') as tmp:
        snapshot = Path(tmp) / 'snapshot.json'
        snapshot.write_text(json.dumps(create_snapshot()))
        request = dict(script=SCRIPT, runtime=str(runtime.resolve()), snapshot=str(snapshot), prefix=tmp)
        worker = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                                text=True, capture_output=True, timeout=120, cwd=ROOT)
    output = worker.stdout + worker.stderr
    if worker.returncode:
        raise RuntimeError(output[-6000:])
    try:
        parse_output(output)
    except ValueError as exc:
        raise RuntimeError(output[-6000:]) from exc
    rows = [json.loads(line.split('POD_GUIDE ', 1)[1]) for line in output.splitlines() if 'POD_GUIDE ' in line]
    if [r['id'] for r in rows] != [p['id'] for _, points in references for p in points]:
        raise ValueError('Missing, duplicate or reordered candidate checkpoints')
    samples = iter(rows)
    for suite, points in references:
        count = sum(compare(point, next(samples)) for point in points)
        print(f'PASS {suite}: {len(points)} checkpoints, {count} comparisons')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    replay(parser.parse_args().runtime)
