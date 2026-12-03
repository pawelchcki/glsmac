"""Compare Pact uploads to the original tile indices for every faction.

Initialize only the pre-negotiation actor positions and declared contact.
The visibility maps come exclusively from the runtime.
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


def run(runtime):
    case = json.loads((DIRECTORY / 'cases/ai-hive-gift-pact.json').read_text())['cases'][0]
    reference = DIRECTORY / 'observations/smacx-gog-2.0-ai-hive-gift-pact.json'
    recording = json.loads(reference.read_text())['observations'][0]
    assert recording['id'] == case['id']
    checkpoints = {row['after_action']: row['state'] for row in recording['output']['checkpoints']}
    start = checkpoints['treaty-further-business']
    bases = [[int(base['owner'].split(':')[1]) - 1, base['x'], base['y']] for base in start['bases']]
    scouts = [[int(unit['owner'].split(':')[1]) - 1, unit['x'], unit['y']] for unit in start['units']]
    def visible(action):
        groups = checkpoints[action]['map_knowledge']['nonzero_tile_masks']
        return [sorted(i for group in groups if group['mask'] & (2 << player)
                       for i in group['indices']) for player in range(7)]
    inputs = dict(bases=bases, scouts=scouts, fixture=case['input']['fixture'],
                  before=visible('pact-accepted'), after=visible('map-upload-notice'))
    snapshot = create_snapshot(ROOT)
    script = 'GLSMAC_data/tests/pact_maps_replay.gls.js'
    driver = (DIRECTORY / '_pact_maps_replay.gls.js').read_text()
    snapshot[script] = ''.join(f'const {key} = {gse_literal(value)};\n' for key, value in inputs.items()) + driver
    with tempfile.TemporaryDirectory(prefix='pact-maps-') as tmp:
        path = Path(tmp) / 'snapshot.json'
        path.write_text(json.dumps(snapshot))
        request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(path), prefix=tmp)
        proc = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                              text=True, capture_output=True, timeout=180)
    output = proc.stdout + proc.stderr
    if proc.returncode or 'All tests passed.' not in output:
        raise RuntimeError(output[-6000:])
    print(f"PASS {case['id']}, seven faction maps, two recorded checkpoints and undo, "
          f"{parse_output(output)['assertions']} assertions")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    run(parser.parse_args().runtime)
