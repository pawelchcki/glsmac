"""Exercise the actual negotiation controller and native settlement at recorded checkpoints.

A lightweight widget adapter accepts the controller's Return and arrow dispatch.
It does not render frame, portrait, text glyph or audio observations.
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

SUITES = ('first-contact-active-channel', 'first-contact-tech-expenses', 'first-contact-tech-for-truce',
          'ai-hive-joint-attack', 'ai-hive-gift-pact')

# Action names come from input cases. Every command drives a live menu or applies a
# declared scenario input. Expected treasury, inventory, terms and focus come from the recording.
ROUTES = {
    'natural-start': ('hold', 'map'), 'hidden-hive-scout': ('hold', 'map'),
    'incoming-contact': ('incoming', 'incoming'), 'hive-greeting': ('confirm', 'greeting'),
    'technology-offer': ('confirm', 'barter'), 'select-technology-exchange': (1, 'barter'),
    'acquired-doctrine-loyalty': ('confirm', 'acquired'), 'map-exchange-offer': ('confirm', 'maps'),
    'declared-vendetta': ('vendetta', 'incoming'), 'opened-hostile-channel': ('confirm', 'greeting'),
    'initial-barter': ('confirm', 'barter'), 'charter-request': ('confirm', 'request'),
    'expenses-highlighted': (2, 'request'), 'cannot-afford': ('confirm', 'expenses'),
    'free-transfer-highlighted': (1, 'expenses'), 'counterbarter-highlighted': (3, 'request'),
    'counterbarter-refused': ('confirm', 'refused'), 'treaty-offer': ('confirm', 'offer_treaty'),
    'ai-tech-demand': ('confirm', 'demand'), 'transmit-highlighted': (1, 'demand'),
    'blood-truce-offer': ('confirm', 'peace'), 'free-truce-offer': ('confirm', 'peace'),
    'accepted-blood-truce': ('confirm', 'truce_notice'), 'subsequent-treaty-offer': ('confirm', 'offer_treaty'),
    'decline-treaty-highlighted': (1, 'offer_treaty'), 'decline-subsequent-treaty': (1, 'offer_treaty'),
    'further-business': ('confirm', 'business'), 'initial-known-contact': ('hold', 'map'),
    'treaty-further-business': ('treaty', 'business'), 'third-party-readback': ('third_party', 'business'),
    'proposal-selected': (1, 'business'), 'proposal-menu': ('confirm', 'proposals'),
    'joint-selected': (6, 'proposals'), 'target-list': ('confirm', 'targets'),
    'counteroffer-open': ('confirm', 'attack_price'), 'price-selected': (2, 'attack_price'),
    'research-price': ('confirm', 'attack_research'), 'transmit-selected': (1, 'attack_research'),
    'hive-accepts-request': ('confirm', 'attack_notice'), 'joint-further-business': ('confirm', 'business'),
    'gift-selected': (1, 'proposals'), 'gift-categories': ('confirm', 'gift_kind'),
    'all-research-selected': (2, 'gift_kind'), 'gift-received': ('confirm', 'gift_receipt'),
    'post-gift-further-business': ('confirm', 'business'), 'new-proposal-selected': (1, 'business'),
    'new-proposal-menu': ('confirm', 'proposals'), 'pact-selected': (2, 'proposals'),
    'pact-counteroffer': ('confirm', 'pact_price'), 'goodwill-selected': (1, 'pact_price'),
    'pact-accepted': ('confirm', 'pact_notice'), 'map-upload-notice': ('confirm', 'map_upload'),
    'pact-summary-notice': ('confirm', 'pact_summary'), 'pact-further-business': ('confirm', 'business'),
    'returned-to-map': ('close', 'map'), 'commlink-open': ('commlink', 'map'),
}


def project(row, suite):
    action = row['after_action']
    state = row['state']
    ids = [f'player:{i}' for i in range(1, 8)]
    research = [state['research'][key] for key in ids]
    relations = [state['diplomacy']['relationships'][key] for key in ids]
    choices = None
    for part in state.values():
        if isinstance(part, dict):
            choices = (part.get('native_geometry', {}).get('native_list') or
                       part.get('registry', {}).get('native_choices') or choices)
    tiles = []
    if suite in ('ai-hive-gift-pact', 'ai-hive-joint-attack') and 'map_knowledge' in state:
        masks = state['map_knowledge']['nonzero_tile_masks']
        tiles = [sorted(n for group in masks if group['mask'] & (1 << bit) for n in group['indices'])
                 for bit in range(1, 8)]
    return dict(id=action, phase=ROUTES[action][1], list=[choices['count'], choices['selected']] if choices else [],
                words=[[row['status'][target] for target in range(1, 8) if target != i]
                       for i, row in enumerate(relations, 1)],
                tech=[r['owned_tech_ids'] for r in research], energy=[r['energy'] for r in relations],
                targets=[r['target_id'] for r in research], science=[r['accumulated'] for r in research],
                tiles=tiles, counter=relations[1].get('native_counter', [0]*8)[3])


def run(runtime, selected):
    snapshot = create_snapshot(ROOT)
    script = 'GLSMAC_data/tests/research_channel_replay.gls.js'
    driver = (DIRECTORY / '_research_channel_replay.gls.js').read_text()
    for suite in selected or SUITES:
        cases = json.loads((DIRECTORY / 'cases' / f'{suite}.json').read_text())['cases']
        reference = json.loads((DIRECTORY / 'observations' / f'smacx-gog-2.0-{suite}.json').read_text())['observations']
        for case in cases:
            rows = next(row for row in reference if row['id'] == case['id'])['output']['checkpoints']
            checkpoints = [project(row, suite) for row in rows]
            actions = []
            for entry in case['input']['actions']:
                command, _ = ROUTES[entry['id']]
                if entry['kind'] == 'replay-verified-original-incoming-barter':
                    command = 'barter'
                actions.append(dict(id=entry['id'], command='focus' if isinstance(command, int) else command,
                                    index=command if isinstance(command, int) else 0))
            third_party = case['input']['fixture'].get('third_party_relations', [])
            inputs = dict(suite=suite, actions=actions, checkpoints=checkpoints, third_party=third_party)
            snapshot[script] = ''.join(f'const {key} = {gse_literal(value)};\n' for key, value in inputs.items()) + driver
            with tempfile.TemporaryDirectory(prefix='research-channel-') as directory:
                filename = Path(directory) / 'snapshot.json'
                filename.write_text(json.dumps(snapshot))
                request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(filename), prefix=directory)
                result = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                                        capture_output=True, text=True, timeout=120)
            output = result.stdout + result.stderr
            if result.returncode or 'All tests passed.' not in output:
                raise RuntimeError(case['id'] + '\n' + output[-5000:])
            markers = [line.split('CONTACT_CHECKPOINT ', 1)[1] for line in output.splitlines() if 'CONTACT_CHECKPOINT ' in line]
            if markers != [row['id'] for row in checkpoints]:
                raise RuntimeError('Missing or reordered checkpoints in ' + case['id'])
            print(f"PASS {case['id']}: {len(markers)} channel checkpoints, {parse_output(output)['assertions']} assertions", flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    parser.add_argument('--suite', choices=SUITES, action='append')
    options = parser.parse_args()
    run(options.runtime, options.suite)
