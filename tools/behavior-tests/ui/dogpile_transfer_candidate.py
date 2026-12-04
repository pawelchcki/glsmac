"""Replay Dogpile actor censuses, turn-file transfer, round and Believer UI.

World rows come from live native actors. The candidate seed is applied at the
Spartan confirmation. Compare the complete Believer roster to the witnessed
outcomes of the same starting world, with an optional exact per-seed check.
"""
import argparse
from collections import Counter
from functools import reduce
import json
from operator import and_
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast
from classic_dogpile_home_slots_contract import corrected_world

FACTIONS = [None, 'GAIANS', 'HIVE', 'UNIVERSITY', 'MORGANITES', 'SPARTANS', 'BELIEVERS', 'PEACEKEEPERS']
SCRIPT = 'GLSMAC_data/tests/dogpile_transfer.gls.js'


def load(name):
    cases = json.loads((DIRECTORY / 'cases' / f'classic-{name}.json').read_text())['cases']
    records = json.loads((DIRECTORY / 'observations' / f'smac-gog-classic-{name}.json').read_text())['observations']
    assert [r['id'] for r in records] == [c['id'] for c in cases]
    return [(c['input'], r['output']) for c, r in zip(cases, records, strict=True)]


def run(runtime, location, snapshot, mode):
    process = subprocess.run(['node', str(DIRECTORY / 'queue_persistence_worker.cjs'), str(runtime),
                              str(location), mode, 'PBEM.SAV'],
                             input=json.dumps(dict(runtime=str(runtime), prefix=str(location),
                                                   snapshot=str(snapshot), script=SCRIPT)),
                             text=True, capture_output=True, timeout=220)
    log = process.stdout + process.stderr
    if process.returncode or 'All tests passed.' not in log:
        raise RuntimeError(log[-4500:])
    result = {}
    for line in log.splitlines():
        if 'DOGPILE ' in line:
            key, value = json.loads(line.split('DOGPILE ', 1)[1])
            assert key not in result, key
            result[key] = value
    return result


def compare_world(actual, expected, *, movement=True, homes=False):
    """Match all seven slots, base and vehicle positions, census and per-tile occupancy."""
    factions, cities, units, occupancy, width, height = actual
    measured = expected.get('map_dimensions') or [expected['map']['width'], expected['map']['height']]
    assert [width, height] == measured and sorted(factions) == sorted(FACTIONS[1:])
    assert len(expected['players']) == len(factions)
    expected_cities = [[FACTIONS[r['owner']], r['name'], r['x'], r['y'], r['population']] for r in expected['bases']]
    assert cities == expected_cities, 'base roster'
    ref_units = expected['units']
    assert len(units) == len(ref_units)
    for row, u in zip(units, ref_units, strict=True):
        assert row[:4] == [FACTIONS[u['owner']], u['name'], u['x'], u['y']], (row, u)
        if movement:
            assert row[4] == u['raw_moves_spent'], (row, u)
        if u['raw_order'] in (0, 2):
            assert row[5] == ('HOLD' if u['raw_order'] == 2 else 'NO_ORDERS')
        if u['raw_order'] in (4, 9):
            assert row[5] == 'TERRAFORM' and row[9] == ('farm' if u['raw_order'] == 4 else 'road')
        assert row[7] == u['raw_damage']
        if 'prototype_id' in u:
            standard = {'ColonyPod': 0, 'Formers': 1, 'ProbeTeam': 6}
            assert standard.get(row[8]) == u['prototype_id'] or row[8] == f"Dogpile{u['prototype_id']}"

        if homes:
            slot = u['home_slot']
            assert row[6] == ('Independent' if slot < 0 else expected_cities[slot][1])
    counts = Counter((r['x'], r['y']) for r in ref_units)
    base_tiles = {(r[2], r[3]) for r in expected_cities}
    reference = sorted((x, y, (x, y) in base_tiles, counts[x, y]) for x, y in (base_tiles | set(counts)))
    assert sorted(map(tuple, occupancy)) == reference
    if 'map' in expected:
        locations = {(x, y): (base, count > 0) for x, y, base, count in occupancy}
        for x, y, items, _ in expected['map']['tiles']:
            assert locations.get((x, y), (False, False)) == (bool(items & 1), bool(items & 2))
    for p in expected['players']:
        owner = FACTIONS[p['id']]
        assert sum(c[0] == owner for c in cities) == len(p['base_ids'])
        assert sum(u[0] == owner for u in units) == len(p['unit_ids'])


def compare_map(census, tiles):
    improvements = [0x4, 0x8, 0x200000, 0x8000, 0x80000, 0x40, 0x10,
                    0x400000, 0x800000, 0x1000000, 0x80000000, 0x800, 0x40000]
    landmarks = [(0x10, 15), (4, 3), (8, 4), (0x400, 5), (2, 7), (0x100, 8),
                 (1, 9), (0x8000, 10), (0x40, 14)]
    for index, (candidate, (x, y, items, landmark)) in enumerate(zip(census, tiles, strict=True)):
        assert (x, y) == (2 * (index % 32) + (index // 32) % 2, index // 32)
        features = sum(1 << bit for mask, bit in [(0x80, 0), (0x2000, 1), (0x20, 2)] if items & mask)
        if items & 0x10000000 and not items & 0x102000:
            features |= 1 << 6
        if not landmark & 0x80000000:
            features |= sum(1 << bit for mask, bit in landmarks if landmark & mask)
        terraforming = sum(1 << bit for bit, mask in enumerate(improvements) if items & mask)
        assert candidate == features | (terraforming << 16), (x, y, candidate, features, terraforming)


def covered(actual, paint):
    texts, buttons, opaque = actual
    labels = [paint[k]['label'] for k in ('title', 'heading', 'leader', 'year')]
    labels.append(paint['password']['prompt']['label'])
    assert all(v in texts for v in labels)
    assert all(b['label'] in buttons for b in paint['buttons'])
    assert opaque == paint['campaign_values_hidden']


def campaign(actual, paint):
    _, covered_seat, year, energy = actual
    assert covered_seat is False
    assert f'MISSION YEAR {year}' == paint['campaign']['year']['label']
    return energy == int(paint['campaign']['energy']['digits']['label'])


def native_actor_rows(world):
    # The corrected home distinguishes both probes and all three Chaos Rovers.
    standard = {0: 'ColonyPod', 1: 'Formers', 6: 'ProbeTeam', 11: 'UnityRover'}
    orders = {0: 'NO_ORDERS', 2: 'HOLD', 4: 'farm', 9: 'road', 24: None}
    for u in world['units']:
        home = 'Independent' if u['home_slot'] == -1 else world['bases'][u['home_slot']]['name']
        yield (FACTIONS[u['owner']], u['name'], standard.get(u['prototype_id'], f"Dogpile{u['prototype_id']}"),
               home, u['raw_damage'], u['x'], u['y'], u['raw_moves_spent'], orders[u['raw_order']])


def candidate_actor_rows(census):
    for faction, name, x, y, spent, order, home, damage, design, work in census[2]:
        yield (faction, name, design, home, damage, x, y, spent, work if order == 'TERRAFORM' else order)


def matches_actor_rows(actual, observed):
    # Order code 24 has no established candidate equivalent. All other fields
    # are still required for those rows, including their movement expenditure.
    return (Counter(row[:-1] for row in actual) == Counter(row[:-1] for row in observed)
            and Counter(row for row in observed if row[-1] is not None) <= Counter(actual))


def compare(records, sender, runs, require_exact_ai=False):
    receiver = runs[0]
    inp, transfer = records['pbem-transfer'][0]
    trace = {r['id']: r for r in transfer['trace']}
    for got, name in [(sender['hive-world'], 'sender-hive-map'), (sender['sender-world'], 'sender-spartan-covered'),
                      (sender['sender-world'], 'sender-save-cancelled'), (receiver['recipient-world'], 'recipient-spartan-covered'),
                      (receiver['spartan-world'], 'recipient-spartan-map')]:
        compare_world(got, trace[name]['world'], homes=True)
    for got, name in [(sender['cancelled'], 'sender-save-cancelled'), (sender['spartan-covered'], 'sender-spartan-covered'),
                      (receiver['recipient-covered'], 'recipient-spartan-covered')]:
        covered(got, trace[name]['locations'])
    assert sender['sender-world'] == receiver['recipient-world']
    assert sender['folder-draft'].upper() == trace['sender-save-folder']['locations']['filename']['text']
    assert [r[1].upper() for r in sender['root-list']] == [r['label'] for r in trace['sender-save-root']['locations']['entries'] if r['label'] in ('..', 'SAVES')]
    assert sender['draft'].upper() == trace['sender-save-root']['locations']['filename']['text']
    assert inp['filename'] == receiver['load-selected'] == transfer['transfer']['file']
    assert campaign(sender['hive-map'], trace['sender-hive-map']['locations'])
    assert campaign(receiver['spartan-map'], trace['recipient-spartan-map']['locations'])
    changed = []
    for i, (old, new) in enumerate(zip(receiver['recipient-world'][2], receiver['spartan-world'][2], strict=True)):
        if old[4] != new[4]:
            changed.append((i, old[4], new[4]))
    assert changed == [(r['native_slot'], r['raw_moves_spent_before'], r['raw_moves_spent_after'])
                       for r in transfer['activation_changes']]
    print('pbem-transfer: 5/5 native censuses (all 7 seats, 21 bases, 64 units and home links), '
          '3/3 activation movement changes, covered recipient, draft, cancel, selection and byte-identical transfer')

    world = records['hotseat-dogpile-world'][0][1]
    for cp, got in zip(world['checkpoints'], (sender['hive-world'], receiver['spartan-world']), strict=True):
        compare_world(got, cp['state'])
    for key, data, checkpoint in [('hive-tiles', sender, world['checkpoints'][0]),
                                  ('spartan-tiles', receiver, world['checkpoints'][1])]:
        compare_map(data[key], checkpoint['state']['map']['tiles'])
    print('hotseat-dogpile-world: 2/2 censuses; occupancy, improvements, observed landmarks, explicit pods, '
          'fungus and rivers on 2048/2048 tiles each; actor position, movement and damage. '
          'Other raw tile bits, altitude and order code 24 unverified')

    rounds = {r['id']: r['locations'] for r in records['hotseat-dogpile-round'][0][1]['trace']}
    covered(sender['spartan-covered'], rounds['spartan-covered'])
    covered(receiver['next-hive-covered'], rounds['second-hive-covered'])
    for faction, data in [('hive', sender), ('spartan', receiver)]:
        assert data[f'{faction}-objectives'] == rounds[f'{faction}-objectives']['controlled_bases']
        review = data[f'{faction}-review']
        assert review[0].upper() == rounds[f'{faction}-objectives']['title']['label']
        assert review[1] == [f"Objective bases currently under your control: {data[f'{faction}-objectives']}"]
        assert campaign(data[f'{faction}-map'], rounds[f'{faction}-objectives'])
    for source, key, checkpoint in [
        (sender, 'hive-cancel-default', 'hive-warning-default'), (sender, 'hive-warning-default', 'hive-warning-reopened'),
        (sender, 'hive-warning-yes', 'hive-warning-yes'), (receiver, 'spartan-warning-default', 'spartan-warning-default'),
        (receiver, 'spartan-warning-yes', 'spartan-warning-yes'),
    ]:
        choices = rounds[checkpoint]['choices']
        assert source[key] == [choices[0]['label'], choices[0]['selected'], choices[1]['label'], choices[1]['selected']]
    assert campaign(sender['hive-cancelled'], rounds['hive-turn-canceled'])
    final_energy = campaign(receiver['next-hive'], rounds['second-hive-incoming-call'])
    assert final_energy
    print(f'hotseat-dogpile-round: both objective counts, two privacy screens and MY2251 campaigns match; '
          f'MY2252 Hive energy {receiver["next-hive"][3]}, match={final_energy}')

    seeded = records['hotseat-dogpile-seeded']
    homes = {case['seed']: out['checkpoints'][0] for case, out in records['dogpile-home-slots'] if 'seed' in case}
    observed = [list(native_actor_rows(corrected_world(out['checkpoints'][0]['state'], homes[case['seed']])))
                for case, out in seeded]
    rivals = [[row for row in actors if row[0] == 'BELIEVERS'] for actors in observed]
    inventories = [Counter(row[:5] for row in actors) for actors in rivals]
    positions = [Counter(row[:7] for row in actors) for actors in rivals]
    stable_positions = reduce(and_, positions)
    stable_spent = reduce(and_, (Counter(row[:8] for row in actors) for actors in rivals))
    exact = []
    witnessed = []
    for ((case, output), run_data, reference, rival, projected) in zip(seeded, runs, observed, rivals, positions, strict=True):
        expected = output['checkpoints'][0]['state']
        got = run_data['next-world']
        ref_bases = [[FACTIONS[b['owner']], b['name'], b['x'], b['y'], b['population']] for b in expected['bases']]
        assert got[1] == ref_bases, 'post-round base population/position'
        actors = list(candidate_actor_rows(got))
        assert matches_actor_rows([row for row in actors if row[0] != 'BELIEVERS'],
                                  [row for row in reference if row[0] != 'BELIEVERS']), 'post-round human or neutral actor'
        actual = [row for row in actors if row[0] == 'BELIEVERS']
        inventory = Counter(row[:5] for row in actual)
        at = Counter(row[:7] for row in actual)
        spent = Counter(row[:8] for row in actual)
        assert inventory in inventories, ('unobserved whole Believer inventory', inventory)
        assert stable_positions <= at, ('missing invariant Believer endpoint', stable_positions - at)
        exact.append(matches_actor_rows(actual, rival))
        # Membership of a whole recorded outcome proves reachability under the
        # shared prefix; independently mixing endpoints across seeds would not.
        witnessed.append(any(matches_actor_rows(actual, branch) for branch in rivals))
        print(f'hotseat-dogpile-seeded seed {case["seed"]}: 21/21 bases, 44/44 human units, '
              f'inventory witnessed, {stable_positions.total()}/{stable_positions.total()} invariant home/design/positions, '
              f'{(spent & stable_spent).total()}/{stable_spent.total()} invariant movement rows; '
              f'per-seed positions {(at & projected).total()}/{projected.total()}, candidate total {len(actual)}')
        if not exact[-1]:
            print('  missing:', sorted((projected - at).elements()))
            print('  extra:', sorted((at - projected).elements()))
        for missing in sorted((stable_spent - spent).elements()):
            actual_spent = [row[7] for row in actual if row[:7] == missing[:7]]
            print(f'  {missing[1]} ({missing[3]}) spent {actual_spent} thirds, expected {missing[7]}')

    believer = {r['id']: r['locations'] for r in records['hotseat-dogpile-believer'][0][1]['trace']}
    for key, name in [('invitation', 'invitation-default'), ('profile-selected', 'profile-option-selected'),
                      ('profile-closed', 'profile-closed')]:
        _, message, rows, selected = receiver[key]
        ref = believer[name]
        assert [x.upper() for x in rows] == [r['label'] for r in ref['choices']]
        assert ref['choices'][selected]['selected']
        assert rounds['second-hive-incoming-call']['speaker'] in message
    for key, name in [('greeting', 'greeting'), ('reply', 'hostile-reply')]:
        title, message, *_ = receiver[key]
        assert title.upper() == believer[name]['title']['label']
        assert message.upper().startswith(believer[name]['opening_phrase'])
    title, leader, agreement, credits, cities, techs, votes, models, relationships, overview = receiver['profile']
    ref = believer['profile-open']
    assert [title, leader, agreement.upper()] == [ref['title']['label'], ref['leader']['label'], ref['overview'][0]['value']['label']]
    assert [(b['name'], b['size'], [b['x'], b['y']]) for b in cities] == [(b['name']['label'], b['population'], b['tile_xy']) for b in ref['bases']]
    expected_techs = [r['label'] for r in ref['technologies']]
    assert techs[:9] == expected_techs
    assert [r[1].upper() for r in overview] == [r['value']['label'] for r in ref['overview'][1:6]]
    names = [['FRONTIER', 'POLICE STATE', 'DEMOCRATIC', 'FUNDAMENTALIST'],
             ['SIMPLE', 'FREE MARKET', 'PLANNED', 'GREEN'], ['SURVIVAL', 'POWER', 'KNOWLEDGE', 'WEALTH'],
             ['NONE', 'CYBERNETIC', 'EUDAIMONIC', 'THOUGHT CONTROL']]
    assert [names[i][v] for i, v in enumerate(models)] == [r['value']['label'] for r in ref['policies']]
    assert relationships == [r['label'] for r in ref['relationships']]
    assert credits == ref['overview'][6]['value']['value'] and votes == ref['overview'][7]['value']['value']
    print(f'hotseat-dogpile-believer: 6/6 stages, 5/5 base rows, 9/9 technology rows; '
          f'profile energy {credits}, expected {ref["overview"][6]["value"]["value"]}')
    print(f'Complete witnessed Believer outcomes {sum(witnessed)}/{len(witnessed)}, exact by seed {sum(exact)}/{len(exact)}')
    assert all(witnessed), 'Believer roster or movement outside the complete witnessed outcomes'
    if require_exact_ai:
        assert all(exact), 'post-round Believer roster differs at its declared seed'


def replay(runtime, require_exact_ai):
    names = ['pbem-transfer', 'hotseat-dogpile-round', 'hotseat-dogpile-world',
             'hotseat-dogpile-seeded', 'hotseat-dogpile-believer', 'dogpile-home-slots']
    records = {name: load(name) for name in names}
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        origin = root / 'sender'
        origin.mkdir()
        sources = fast.create_snapshot()
        baseline = sources[SCRIPT]
        snapshot = root / 'scripts.json'
        snapshot.write_text(json.dumps(sources))
        sender = run(runtime.resolve(), origin, snapshot, 'write')
        archive = origin / 'saves/PBEM.SAV'
        payload = archive.read_bytes()
        assert payload
        runs = []
        for inputs, _ in records['hotseat-dogpile-seeded']:
            seed = inputs['seed']
            dest = root / f'recipient-{seed}'
            (dest / 'saves').mkdir(parents=True)
            received = dest / 'saves/PBEM.SAV'
            shutil.copyfile(archive, received)
            sources[SCRIPT] = baseline.replace('const round_seed = 1;', f'const round_seed = {int(seed)};')
            snapshot.write_text(json.dumps(sources))
            runs.append(run(runtime.resolve(), dest, snapshot, 'read'))
            assert received.read_bytes() == payload
        compare(records, sender, runs, require_exact_ai)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--require-exact-ai', action='store_true', help='also fail on any post-round Believer roster difference')
    args = parser.parse_args()
    replay(args.runtime, args.require_exact_ai)
