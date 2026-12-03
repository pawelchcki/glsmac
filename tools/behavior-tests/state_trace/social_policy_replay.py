"""Replay the Social Engineering projection of three recorded seven-player cases.

The Morgan replay supplies the independently traced Industrial Economics grant.
Map simulation, research timing, absolute income, and rendered controls are
outside this comparison.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
TOOLS = DIRECTORY.parent
sys.path.insert(0, str(TOOLS))
from fast import create_snapshot, parse_output
from ui.headless import gse_literal

ROOT = TOOLS.parents[1]
FIELDS = ('models', 'pending_models', 'ratings', 'pending_ratings', 'upheaval_cost_paid')


def run(runtime):
    snapshot = create_snapshot(ROOT)
    script = 'GLSMAC_data/tests/social_policy_replay.gls.js'
    driver = (DIRECTORY / '_social_policy_replay.gls.js').read_text()
    for suite in ('social-politics-activation', 'ai-morgan-free-market'):
        cases = json.loads((DIRECTORY / 'cases' / f'{suite}.json').read_text())['cases']
        record = DIRECTORY / 'observations' / f'smacx-gog-2.0-{suite}.json'
        observations = {row['id']: row['output'] for row in json.loads(record.read_text())['observations']}
        for case in cases:
            checkpoints = []
            payment = 0
            for checkpoint in observations[case['id']]['checkpoints']:
                state = checkpoint['state']
                players = state['social_engineering']
                draft = state.get('social_engineering_ui', {}).get('draft')
                checkpoints.append({
                    'action': checkpoint['after_action'], 'turn': state['turn'],
                    'players': [[players[f'player:{i}'][key] for key in FIELDS] for i in range(1, 8)],
                    'draft': [draft['models'], draft['ratings']] if draft else [],
                })
                payment = max(payment, players['player:4']['upheaval_cost_paid'])
            inputs = dict(fixture=case['input']['fixture'], actions=case['input']['actions'],
                          checkpoints=checkpoints, recorded_payment=payment)
            snapshot[script] = ''.join(f'const {key} = {gse_literal(value)};\n' for key, value in inputs.items()) + driver
            with tempfile.TemporaryDirectory(prefix='social-policy-') as directory:
                filename = Path(directory) / 'snapshot.json'
                filename.write_text(json.dumps(snapshot))
                request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(filename), prefix=directory)
                result = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                                        capture_output=True, text=True, timeout=120)
            output = result.stdout + result.stderr
            if result.returncode or 'All tests passed.' not in output:
                raise RuntimeError(case['id'] + '\n' + output[-5000:])
            summary = parse_output(output)
            markers = [line.split('SOCIAL_CHECKPOINT ', 1)[1] for line in output.splitlines() if 'SOCIAL_CHECKPOINT ' in line]
            if markers != [row['action'] for row in checkpoints]:
                raise RuntimeError('Missing or reordered checkpoints in ' + case['id'])
            print(f"PASS {case['id']}: {len(markers)} social checkpoints, seven players, {summary['assertions']} assertions")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    run(parser.parse_args().runtime)
