"""Replay local Hive settlement and rival production/travel on declared native inputs.

The ridge fixture reconstructs the measured climate of its three route tiles.
On the flat fixture the last mineral delivery is supplied at the recorded
production boundary. Earlier economic growth and original AI valuation are
outside these comparisons.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
TOOLS = DIRECTORY.parent
ROOT = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
from fast import create_snapshot, parse_output
from ui.headless import gse_literal


def owner(row):
    return int(row['owner'].split(':')[1]) - 1


def run(runtime, selected):
    snapshot = create_snapshot(ROOT)
    script = 'GLSMAC_data/tests/rival_colony_replay.gls.js'
    driver = (DIRECTORY / '_rival_colony_replay.gls.js').read_text()
    for suite in selected or ('ai-rival-founding', 'ai-rival-pods'):
        case = json.loads((DIRECTORY / 'cases' / f'{suite}.json').read_text())['cases'][0]
        record = DIRECTORY / 'observations' / f'smacx-gog-2.0-{suite}.json'
        reference = next(row for row in json.loads(record.read_text())['observations'] if row['id'] == case['id'])
        rows = reference['output']['checkpoints']
        opening = rows[0]['state']
        capitals = [[b['x'], b['y']] for b in sorted(opening['bases'], key=owner)]
        climate = [[r['x'], r['y'], 1 + ((r['climate'] >> 3) & 3)]
                   for r in opening.get('route_tiles', {}).get('tiles', [])]
        checkpoints = []
        for row in rows:
            state = row['state']
            checkpoints.append(dict(action=row['after_action'], turn=state['turn'],
                                    cities=[[owner(b), b['x'], b['y']] for b in state['bases']],
                                    pods=[[owner(u), u['x'], u['y'], u['home_native_slot']]
                                          for u in state['units'] if u['prototype_id'] == 0]))
        inputs = dict(profile=case['input']['fixture']['profile'], capitals=capitals,
                      climate=climate, checkpoints=checkpoints)
        snapshot[script] = ''.join(f'const {key} = {gse_literal(value)};\n' for key, value in inputs.items()) + driver
        with tempfile.TemporaryDirectory(prefix='rival-colony-') as directory:
            filename = Path(directory) / 'snapshot.json'
            filename.write_text(json.dumps(snapshot))
            request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(filename), prefix=directory)
            process = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                                     capture_output=True, text=True, timeout=120)
        output = process.stdout + process.stderr
        if process.returncode or 'All tests passed.' not in output:
            raise RuntimeError(case['id'] + '\n' + output[-5000:])
        markers = [line.split('COLONY_CHECKPOINT ', 1)[1] for line in output.splitlines() if 'COLONY_CHECKPOINT ' in line]
        if markers != [row['action'] for row in checkpoints]:
            raise RuntimeError('Missing or reordered checkpoints in ' + case['id'])
        print(f"PASS {case['id']}: {len(markers)} projected checkpoints, {parse_output(output)['assertions']} assertions")
        for line in output.splitlines():
            if 'PEACEKEEPER_POSITION ' in line:
                year, x, y = map(int, line.split('PEACEKEEPER_POSITION ', 1)[1].split())
                expected = next(p[1:3] for r in checkpoints if r['turn'] == year for p in r['pods'] if p[0] == 6)
                if [x, y] != expected:
                    print(f'GAP MY{2100 + year} Peacekeeper endpoint {[x, y]}, recorded {expected}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    parser.add_argument('--suite', choices=('ai-rival-founding', 'ai-rival-pods'), action='append')
    options = parser.parse_args()
    run(options.runtime, options.suite)
