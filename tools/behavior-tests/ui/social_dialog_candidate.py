"""Replay the recorded funded Politics and energy-allocation routes in the mounted popup.

Synthetic starting participants, technology ownership and balances isolate the
dialog actions from world generation. Widget rectangles are layout properties.
The native registry, glyph pixels, unrelated actors and audio are outside scope.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fast import create_snapshot
from protocol import fingerprint
from council_candidate import literal

FIELDS = ('models', 'pending_models', 'ratings', 'pending_ratings', 'upheaval_cost_paid', 'energy')
LANES = ('economy', 'psych', 'labs')
MODELS = {'frontier': '0-0', 'police-state': '0-1', 'simple': '1-0', 'survival': '2-0', 'none': '3-0'}
BUTTONS = {'choose-police-state': 'social-model-0-1', 'confirm': 'social-ok',
           'cancel': 'social-cancel', 'reset': 'social-reset'}


def control_id(name):
    if name in MODELS:
        return 'social-model-' + MODELS[name]
    return name if name.startswith('rating-') else 'social-' + name


def project(output, step, sample):
    factions = output.get('factions') or step['factions']
    world = output.get('world') or step['world']
    expected = dict(turn=world['turn'], screen=step.get('view', step.get('screen')),
                    factions=[[factions[str(i)][k] for k in FIELDS] for i in range(1, 8)])
    if 'draft' in step:
        draft = step['draft']
        expected.update(draft=[draft['models'], draft['ratings']] if draft else None,
                        politics_labels=step['politics_labels'])
    else:
        native = step['native']
        expected.update(allocations=[[native['percentages'][str(i)][lane] for lane in LANES] for i in range(1, 8)],
                        locks=[native['locks'][lane] for lane in LANES])
        visible = native['controls'] + native['dialog_controls']
        expected['controls'] = {control_id(n['id']): n['viewport_bounds'] for n in visible if n['subtree_visible']}
        if step['paint']:
            buttons = step['paint']['buttons']
            expected['labels'] = {control_id(k): v['label'] for k, v in buttons.items()}
            labels = sample['labels']
            sample['labels'] = {k: (v.split('  ')[0] if k.startswith('rating-') else v)
                                for k, v in labels.items() if k in expected['labels']}
            lanes = step['paint']['lanes']
            expected.update(tracks=[lanes[lane]['bar_track'] for lane in LANES],
                            fills=[lanes[lane]['bar_fill'] for lane in LANES if lanes[lane]['bar_fill']],
                            captions=[lanes[lane]['caption']['text'] for lane in LANES])
            sample['captions'] = [s for s in sample['captions'] if s.endswith('%')]
            selected = []
            for lane in LANES:
                selected.extend(control_id(f'{lane}-{action}') for action in lanes[lane]['highlighted_arrows'])
                if lanes[lane]['locked']:
                    selected.append(control_id(lane + '-lock'))
            selected.extend(control_id(k) for k, v in step['paint']['buttons'].items() if v.get('highlighted'))
            expected['selected'] = sorted(selected)
            sample['selected'] = sorted(k for k in sample['selected'] if not k.startswith('rating-'))
    for field, value in expected.items():
        if sample[field] != value:
            raise ValueError(f"{step['action']} {field}: expected {value!r}, got {sample[field]!r}")
    return len(expected)


def replay(runtime):
    script = 'GLSMAC_data/tests/social_dialog_replay.gls.js'
    snapshot = create_snapshot()
    driver = (HERE / '_social_dialog_replay.gls.js').read_text()
    for suite in ('social-engineering-politics', 'social-energy-allocation'):
        cases = json.loads((HERE / 'cases' / f'{suite}.json').read_text())['cases']
        records = json.loads((HERE / 'observations' / f'smacx-gog-2.0-{suite}.json').read_text())['observations']
        for case, record in zip(cases, records, strict=True):
            if record['id'] != case['id'] or record['case_sha256'] != fingerprint(case):
                raise ValueError('Mismatched recording for ' + case['id'])
            inputs = case['input']
            actions = inputs['actions']
            output = record['output']
            steps = output.get('trace', output.get('checkpoints'))
            if suite == 'social-energy-allocation':
                if [s['action'] for s in steps] != [{'id': 'initial'}, *actions]:
                    raise ValueError('Allocation input sequence disagrees with the recording')
                commands = [a['click'] if 'click' in a else 'open' for a in actions]
            else:
                if [s['action'] for s in steps] != ['initial', *actions]:
                    raise ValueError('Politics input sequence disagrees with the recording')
                commands = [BUTTONS.get(a, a) for a in actions]
            settings = dict(funding=inputs.get('added_starting_energy', 100),
                            loyalty=inputs['profile'] == 'doctrine-loyalty', actions=['initial', *commands])
            snapshot[script] = ''.join(f'const {k} = {literal(v)};\n' for k, v in settings.items()) + driver
            with tempfile.TemporaryDirectory(prefix='social-dialog-') as name:
                path = Path(name) / 'snapshot.json'
                path.write_text(json.dumps(snapshot))
                request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(path), prefix=name)
                proc = subprocess.run(['node', str(HERE.parent / 'gse-worker.cjs')], input=json.dumps(request),
                                      text=True, capture_output=True, timeout=120)
            if proc.returncode or 'All tests passed.' not in proc.stdout:
                raise RuntimeError(case['id'] + '\n' + (proc.stdout + proc.stderr)[-5000:])
            samples = [json.loads(s.split('SOCIAL_SAMPLE|', 1)[1]) for s in proc.stdout.splitlines() if 'SOCIAL_SAMPLE|' in s]
            checks = sum(project(output, step, sample) for step, sample in zip(steps, samples, strict=True))
            print(f"{suite}/{case['id']}  {len(steps)} checkpoints, {checks} comparisons", flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    replay(parser.parse_args().runtime)
