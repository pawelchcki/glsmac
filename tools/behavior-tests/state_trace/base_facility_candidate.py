"""Replay bounded conquest, facility upkeep/completion and growth state on WASM.

Conquest starts at the declared adjacent unit positions. The growth run supplies
the observed tile yields. The comparison covers the replacement stack's
composition and co-location; its exact restart coordinates are uncalibrated.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fast
from protocol import fingerprint


def recordings(name):
    cases = json.loads((HERE / 'cases' / (name + '.json')).read_text())['cases']
    records = json.loads((HERE / 'observations' / ('smacx-gog-2.0-' + name + '.json')).read_text())
    for case, record in zip(cases, records['observations'], strict=True):
        if record['id'] != case['id'] or record['case_sha256'] != fingerprint(case):
            raise ValueError(f'Observation binding differs for {name}')
        yield case, {cp['id']: cp['state'] for cp in record['output']['checkpoints']}


def capture(state):
    city = next(base for base in state['bases'] if base['x'] == 12 and base['y'] == 8)
    context = state['capture_context']
    fields = context['city_fields'][str(city['native_slot'])]
    buildings = context['installed_facilities'][city['id']]
    owners = Counter(unit['owner'] for unit in state['units'])
    units = [u for u in state['units'] if u['owner'] == 'player:3']
    fleet = Counter(u['prototype'] for u in units)
    players = state['players']
    credits = [context['treasuries'][player['id']]['credits'] for player in players]
    relations = {(a, b): flags for a, b, flags in context['relations']}
    return {
        'owner': int(city['owner'].split(':')[1]),
        'former_owner': fields['former_owner'],
        'turns': fields['assimilation_turns'],
        'city': [city['x'], city['y']],
        'population': city['population'],
        'minerals': city['resources']['minerals'],
        'hq': 1 in buildings,
        'node': 8 in buildings,
        'alive': players[2]['alive'],
        'credits': credits[1:3],
        'all_credits': credits,
        'all_alive': [p['alive'] for p in players],
        'counts': [owners[p['id']] for p in players],
        'inventory': {'pods': fleet['colony-pod'], 'formers': fleet['formers'], 'scouts': fleet['scout-patrol']},
        'colocated': len({(u['x'], u['y']) for u in units}) <= 1,
        'faction_count': len(players),
        'relations': [relations[2, 3], relations[3, 2]],
        'dormant_tech': 2 in state['research']['player:3']['owned_tech_ids'],
    }


def growth(state):
    work = state['university_city_work']
    city = work['base']
    return [city[k] for k in ('population', 'nutrients_stored', 'nutrient_intake', 'nutrient_consumption',
                              'mineral_intake', 'energy_intake')] + [[[p['x'], p['y']] for p in work['worked_tiles']]]


def expected_rows():
    ui = HERE.parent / 'ui'
    case = json.loads((ui / 'cases/classic-headquarters-relocation.json').read_text())['cases'][0]
    record = json.loads((ui / 'observations/smac-gog-classic-headquarters-relocation.json').read_text())['observations'][0]
    if record['id'] != case['id'] or record['case_sha256'] != fingerprint(case):
        raise ValueError('Headquarters recording binding differs')
    panels = {p['id']: p['paint'] for p in record['output']['trace']}

    def installation(key):
        city = panels[key]
        return [any(row['label'] == 'HEADQUARTERS' for row in city['facilities']['rows']), len(city['queue']['waiting'])]

    def orders(key):
        return [[row['project']['label'].replace(' ', '_'), row['stock']['amount'], row['stock']['cost']]
                for row in panels[key]['rows']]

    yield case['id'], 'headquarters', {
        'before': [installation('gaia-original-hq'), installation('grove-without-hq')],
        'after': [installation('gaia-without-hq'), installation('grove-reopened-hq')],
        'start': orders('starting-stocks'), 'ready': orders('both-ready-report'), 'orders': orders('both-after-report'),
    }, 7
    for permanent in (False, True):
        for case, checkpoints in recordings('ai-base-capture' + ('-elimination' if permanent else '')):
            yield case['id'], 'capture-' + str(permanent).lower(), capture(checkpoints['capture-return']), 1
    for case, checkpoints in recordings('ai-facility-maintenance'):
        installed = case['input']['fixture']['hive_facility_input']['installed']
        early = checkpoints['year-2102']['maintenance_state']['treasuries']
        late = checkpoints['year-2103']['maintenance_state']
        finances = late['treasuries']
        grants = late['installed_facilities']
        wanted = {'opening': early['player:2']['facility_maintenance'], 'fee': finances['player:2']['facility_maintenance'],
                  'credits': finances['player:2']['credits'], 'exempt': finances['player:3']['facility_maintenance'],
                  'grants': [4 in grants['base:player:2:1:3:0'], 8 in grants['base:player:3:12:8:0']]}
        yield case['id'], 'maintenance-' + str(installed).lower(), wanted, 2
    for case, checkpoints in recordings('ai-city-growth'):
        yield case['id'], 'growth', [growth(state) for state in checkpoints.values()], len(checkpoints)
    for case, checkpoints in recordings('ai-facility-production'):
        rows = []
        for state in checkpoints.values():
            city = next(b for b in state['bases'] if b['owner'] == 'player:3')
            rows.append([city['project']['name'].replace('-', '_').upper(), city['resources']['minerals'],
                         state['university_facility']['installed']])
        before = {u['native_slot'] for u in checkpoints['year-2112']['units']}
        spawned = [u for u in checkpoints['year-2113']['units'] if u['native_slot'] not in before]
        born = any(u['owner'] == 'player:3' and u['prototype'] == 'scout-patrol' and
                   u['home_base'] == checkpoints['year-2113']['university_facility']['base'] for u in spawned)
        yield case['id'], 'selection', {'rows': rows, 'born': born}, len(checkpoints)
    for case, checkpoints in recordings('ai-facility-completion'):
        before, after = checkpoints['after-mineral-input'], checkpoints['year-2114']
        city = next(b for b in after['bases'] if b['owner'] == 'player:3')
        wanted = {'stock': city['resources']['minerals'], 'project': city['project']['name'].replace('-', '_').upper(),
                  'installed': after['university_facility']['installed'],
                  'delta': [after['university_intake'][k] - before['university_intake'][k] for k in ('nutrients', 'minerals', 'energy')]}
        yield case['id'], 'completion', wanted, 2


def replay(runtime):
    suite = next(row for row in fast.load_catalog(fast.DEFAULT_CATALOG)['suites'] if row['id'] == 'base-facilities-conquest')
    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / 'scripts.json'
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, Path(work), 90)
        log = (Path(work) / (suite['id'] + '.log')).read_text()
        if result['status'] != 'passed':
            raise ValueError(log)
    actual = {}
    for line in log.splitlines():
        if 'BASE_CITY_REPLAY ' in line:
            key, text = line.split('BASE_CITY_REPLAY ', 1)[1].split(' ', 1)
            if key in actual:
                raise ValueError(f'Duplicate sample {key}')
            actual[key] = json.loads(text)
    count = 0
    for case_id, key, expected, checkpoints in expected_rows():
        sample = actual.pop(key)
        if isinstance(expected, dict):
            sample = {name: sample[name] for name in expected}
        if sample != expected:
            raise ValueError(f'{case_id}: expected {expected!r}, received {sample!r}')
        print(f'{case_id}: {checkpoints} projected checkpoints match')
        count += checkpoints
    if actual:
        raise ValueError(f'Unexpected samples {list(actual)}')
    print(f'{count} projected checkpoints matched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    replay(parser.parse_args().runtime)
