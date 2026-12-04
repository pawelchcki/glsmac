"""Compare normal WASM startup and round dispatch with recorded faction projections."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TRACE = Path(__file__).resolve().parent
TOOLS = TRACE.parent
ROOT = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
from fast import create_snapshot, parse_output
from protocol import fingerprint, probe_request


def checkpoints(stem):
    suite = probe_request(json.loads((TRACE / 'cases' / f'{stem}.json').read_text()))
    case = suite['cases'][0]
    evidence = json.loads((TRACE / 'observations' / f'smacx-gog-2.0-{stem}.json').read_text())
    row, = (r for r in evidence['observations'] if r['id'] == case['id'])
    if evidence['suite_sha256'] != fingerprint(suite) or row['case_sha256'] != fingerprint(case):
        raise ValueError(f'{stem}: recording fingerprint differs')
    return row['output']['checkpoints']


def run(runtime, script):
    with tempfile.TemporaryDirectory(prefix='ai-world-round-') as tmp:
        snapshot = Path(tmp) / 'snapshot.json'
        snapshot.write_text(json.dumps(create_snapshot(ROOT)))
        request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(snapshot), prefix=tmp)
        worker = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                                capture_output=True, text=True, timeout=240, cwd=ROOT)
    output = worker.stdout + worker.stderr
    if worker.returncode:
        raise RuntimeError(output[-6000:])
    try:
        parse_output(output)
    except ValueError as exc:
        raise RuntimeError(output[-6000:]) from exc
    return [line[line.index('W07_'):].strip().split() for line in output.splitlines() if 'W07_' in line]


def compare(runtime):
    markers = run(runtime, 'GLSMAC_data/tests/ai_world_round.gls.js')
    names = {'ScoutRover': 'scout-rover', 'ScoutPatrol': 'scout-patrol', 'ColonyPod': 'colony-pod'}
    for difficulty, stem in [('Citizen', 'ai-opening-turns'), ('Transcend', 'ai-difficulty-opening')]:
        opening = checkpoints(stem)[0]['state']
        rows = [r for r in markers if r[:2] == ['W07_CITY', difficulty]]
        expected = [(p['id'], p['faction'], 'human' if p['is_human'] else 'computer',
                     b['project']['name'], b['resources']['minerals'], opening['research'][p['id']]['owned_tech_ids'])
                    for p, b in zip(opening['players'], opening['bases'], strict=True)]
        actual = [('player:' + r[2], r[3], r[4], r[5].lower().replace('_', '-'), int(r[6]), [int(r[7])]) for r in rows]
        if actual != expected:
            raise ValueError(f'{difficulty} city/roster mismatch\n{actual}\n{expected}')
        units = Counter(('player:' + r[2], names[r[3]]) for r in markers if r[:2] == ['W07_UNIT', difficulty])
        if units != Counter((u['owner'], u['prototype']) for u in opening['units']):
            raise ValueError(f'{difficulty} opening unit inventory mismatch: {units}')
        settled = next(cp['state'] for cp in checkpoints(stem) if cp['state']['turn'] == 2)
        for base, row in zip(settled['bases'], (r for r in markers if r[:2] == ['W07_SETTLED', difficulty]), strict=True):
            owner = 'player:' + row[2]
            research = settled['research'][owner]
            actual = owner, row[3].lower().replace('_', '-'), int(row[4]), int(row[5]), int(row[6]), list(map(int, row[7].strip(',').split(',')))
            expected = base['owner'], base['project']['name'], base['resources']['minerals'], research['target_id'], research['accumulated'], research['owned_tech_ids']
            if actual != expected:
                raise ValueError(f'{difficulty} MY2102 {owner}: {actual} vs {expected}')
        print(f'PASS {difficulty}: all seven MY2102 projects, mineral stocks and research ledgers')
        if difficulty == 'Citizen':
            credits = checkpoints('ai-hurry-energy')[0]['state']['energy_credits']
            balances = {'player:' + r[2]: int(r[8]) for r in rows}
            if balances != credits:
                raise ValueError(f'first-city energy mismatch: {balances} vs {credits}')
            print('PASS Citizen: all seven first-city treasuries')
        print(f'PASS {difficulty}: {len(rows)} capitals, factions, project stocks and technology inventories; {units.total()} opening units')
    events = checkpoints('ai-first-round-order')[-1]['state']['turn_trace']['events']
    phases = [(e['kind'], e['active'], e['turn']) for e in events if e['kind'] != 'position-write']
    actual = [(r[2].replace('_', '-'), int(r[3]), int(r[4])) for r in markers if r[:2] == ['W07_PHASE', 'Citizen']]
    if actual != phases:
        raise ValueError(f'round order mismatch\n{actual}\n{phases}')
    print(f'PASS Citizen: {len(phases)} ordered faction, AI and year-boundary entries')

    commits = checkpoints('ai-base-decisions')[-1]['state']['production_trace']['events']
    expected = []
    for event in commits:
        if event['kind'] not in ('production-entry', 'production-return', 'commit-return'):
            continue
        row = (event['kind'], event['owner'], event['project']['name'], event['minerals'])
        expected.append(row)
    actual = [(r[2], 'player:' + r[3], r[4].lower().replace('_', '-'), int(r[5]))
              for r in markers if r[:2] == ['W07_PRODUCTION', 'Citizen']]
    if actual != expected:
        raise ValueError(f'ordered base processing mismatch\n{actual}\n{expected}')
    print(f'PASS {len(expected)} ordered city project/stock samples before and after production and AI commits')
    markers = run(runtime, 'GLSMAC_data/tests/ai_expansion_census.gls.js')
    cities = {(int(year), 'player:' + slot): (int(pop), project.lower().replace('_', '-'), int(minerals))
              for kind, year, slot, pop, project, minerals in (r for r in markers if r[0] == 'W07_CENSUS')}
    pods = {int(year): (int(human), int(rival))
            for kind, year, human, rival in (r for r in markers if r[0] == 'W07_PODS')}
    records = checkpoints('ai-rival-expansion-stock')
    inventories = defaultdict(Counter)
    for _, year, owner, *words in (r for r in markers if r[0] == 'W07_VEHICLE'):
        unit = '-'.join(words).lower()
        if unit == 'synthmetal-garrison':
            unit = 'synthmetal-sentinels'
        inventories[int(year), 'player:' + owner][unit] += 1
    project_matches = 0
    inventory_matches = 0
    for checkpoint in records:
        state = checkpoint['state']
        year = state['turn']
        owners = Counter(u['owner'] for u in state['units'] if u['prototype'] == 'colony-pod')
        if pods[year] != (owners['player:1'], owners.total() - owners['player:1']):
            raise ValueError(f'MY{2100 + year}: human and rival Colony Pod counts {pods[year]} vs {owners}')
        for base in state['bases']:
            owner = base['owner']
            expected_units = Counter(u['prototype'] for u in state['units'] if u['owner'] == owner)
            live_units = inventories[year, owner]
            if live_units == expected_units:
                inventory_matches += 1
            else:
                # The unexplained losses erase four starting Scouts in MY2127
                # and the Believer Scout in MY2128. The Morgan reinforcement
                # depends on the first Sentinel leaving its post.
                missing_patrol = ((year >= 27 and owner in ('player:2', 'player:3', 'player:4', 'player:7'))
                                  or (year >= 28 and owner == 'player:6'))
                surplus = live_units - expected_units
                absent = expected_units - live_units
                if (not missing_patrol or surplus != Counter({'scout-patrol': 1})
                        or (absent and not (owner == 'player:4' and year >= 30 and absent == Counter({'synthmetal-sentinels': 1})))):
                    raise ValueError(f'MY{2100 + year} {owner}: inventory {live_units} vs {expected_units}')
            key = year, base['owner']
            actual = cities[key]
            expected = base['population'], base['project']['name'], base['resources']['minerals']
            if actual[0] != expected[0] or (base['owner'] in ('player:3', 'player:6', 'player:1') and actual != expected):
                raise ValueError(f'{key}: city {actual} vs {expected}')
            project_matches += actual == expected
    print(f'PASS {len(records)} arid checkpoints: {len(records) * 7} populations, '
          f'{len(records) * 3} Gaian/University/Believer queues and mineral stocks, and human/rival Pod counts')
    print(f'All-faction city project/stock agreement: {project_matches}/{len(records) * 7}')
    print(f'All-faction owner/prototype inventory agreement: {inventory_matches}/{len(records) * 7}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    compare(parser.parse_args().runtime)
