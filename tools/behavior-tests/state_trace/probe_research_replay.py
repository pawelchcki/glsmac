"""Compare adjacent probe mission state, grants, casualties and retreat to two clean observations."""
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


def project(row, rival):
    state = row['state']
    team = next((unit for unit in state['units'] if unit['prototype_id'] == 6), None)
    if rival:
        raw = state['probe_native']
        stage = {'map': 'map', 'download-notice': 'download'}[state['presentation']['view']]
        morale = raw['team']['morale']
        mask = raw['centauri_ecology_owner_mask']
        count = targeted = 0
    else:
        raw = state['research_data']
        stage = state['probe_ui']['view']
        if stage == 'selected':
            stage = 'mission'
        morale = state['probe_context']['probe']['native_morale'] if team else 0
        mask = raw['ownership_mask']
        count = raw['stolen_data_counts']['player:2'][1]
        targeted = int(bool(state['base_state_flags']['bases'][1]['state_flags'] & 0x40))
    return dict(action=row['after_action'], stage=stage, turn=state['turn'], mask=mask,
                unit=[team['x'], team['y'], morale] if team else [], count=count, targeted=targeted)


def run(runtime):
    snapshot = create_snapshot(ROOT)
    script = 'GLSMAC_data/tests/probe_research_replay.gls.js'
    driver = (DIRECTORY / '_probe_research_replay.gls.js').read_text()
    for suite in ('probe-research-data', 'ai-hive-probe-theft'):
        case = json.loads((DIRECTORY / 'cases' / f'{suite}.json').read_text())['cases'][0]
        record = DIRECTORY / 'observations' / f'smacx-gog-2.0-{suite}.json'
        reference = next(row for row in json.loads(record.read_text())['observations'] if row['id'] == case['id'])
        rival = suite == 'ai-hive-probe-theft'
        checkpoints = [project(row, rival) for row in reference['output']['checkpoints']]
        sites = case['input']['fixture'].get('tiles', dict(gaia=[19, 67], hive_home=[1, 3], probe_adjacent=[1, 5]))
        inputs = dict(rival_input=int(rival), actions=case['input']['actions'], checkpoints=checkpoints, sites=sites)
        snapshot[script] = ''.join(f'const {key} = {gse_literal(value)};\n' for key, value in inputs.items()) + driver
        with tempfile.TemporaryDirectory(prefix='probe-research-') as directory:
            filename = Path(directory) / 'snapshot.json'
            filename.write_text(json.dumps(snapshot))
            request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(filename), prefix=directory)
            result = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                                    capture_output=True, text=True, timeout=120)
        output = result.stdout + result.stderr
        if result.returncode or 'All tests passed.' not in output:
            raise RuntimeError(case['id'] + '\n' + output[-5000:])
        markers = [line.split('PROBE_CHECKPOINT ', 1)[1] for line in output.splitlines() if 'PROBE_CHECKPOINT ' in line]
        if markers != [row['action'] for row in checkpoints]:
            raise RuntimeError('Missing or reordered checkpoints in ' + case['id'])
        print(f"PASS {case['id']}: {len(markers)} probe checkpoints, {parse_output(output)['assertions']} assertions")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    run(parser.parse_args().runtime)
