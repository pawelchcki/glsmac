"""Replay the arid campaign with its observed Scout losses supplied. Compare live jobs, stores and production."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from ai_economy_candidate import ROOT, TRACE, create_snapshot, opening_sites, read_ledger, records, run_worker
from ui.headless import gse_literal


def owner(entity):
    return int(entity['owner'].split(':')[1]) - 1


def checkpoint_inputs(states):
    def scouts(state):
        return Counter(owner(u) for u in state['units'] if u['prototype'] == 'scout-patrol')

    losses, jobs = [], []
    for earlier, later in zip(states, states[1:]):
        if later['turn'] != earlier['turn'] + 1:
            continue
        for slot in (scouts(earlier) - scouts(later)).elements():
            losses.append(dict(owner=slot, year=later['turn']))
        previous = {b['owner']: b for b in earlier['bases']}
        for city in later['bases']:
            old = previous[city['owner']]
            if old['worked_tile_mask'] == 1 and city['worked_tile_mask'] in (5, 257):
                jobs.append(dict(owner=owner(city), year=later['turn'], mask=city['worked_tile_mask']))
    if len(losses) != 5 or len(jobs) != 2:
        raise ValueError(f'Unexpected loss or forest-job inventory: {losses}, {jobs}')
    return losses, jobs


def compare(runtime):
    (case, states), = records('ai-rival-expansion-stock')
    losses, jobs = checkpoint_inputs(states)
    first_loss = min(loss['year'] for loss in losses)
    script = 'GLSMAC_data/tests/ai_late_economy_replay.gls.js'
    scripts = create_snapshot(ROOT)
    scripts[script] = (f'test.economy_starting_sites = {gse_literal(opening_sites())};\n'
                       f'const losses = {gse_literal(losses)};\n'
                       f'const first_loss = {first_loss};\n'
                       + (TRACE / '_ai_late_economy_replay.gls.js').read_text())
    output = run_worker(runtime, scripts, script)
    ledger, _ = read_ledger(output)
    inventory = defaultdict(Counter)
    morgan_posts = defaultdict(Counter)
    formers = defaultdict(Counter)
    for line in output.splitlines():
        if 'LATE_UNIT ' in line:
            year, slot, name = line.split('LATE_UNIT ', 1)[1].split(' ', 2)
            prototype = name.lower().replace(' ', '-').replace('synthmetal-garrison', 'synthmetal-sentinels')
            inventory[int(year), int(slot)][prototype] += 1
        if 'LATE_FORMER ' in line:
            year, slot, x, y, work = line.split('LATE_FORMER ', 1)[1].split()
            formers[int(year)][int(slot), int(x), int(y), work] += 1
        if 'LATE_MORGAN ' in line:
            year, home, order = line.split('LATE_MORGAN ', 1)[1].split()
            morgan_posts[int(year)][home == 'true', order] += 1
    counts = Counter()

    def compare_field(key, group, actual, expected):
        if actual != expected:
            raise ValueError(f'{key} {group}: candidate {actual}, recorded {expected}')
        counts[group] += 1

    first_job = {job['owner'] + 1: job['year'] for job in jobs}
    prior = {s['turn']: s for s in states}
    for state in states:
        year = state['turn']
        # 24 denotes navigation. The work projection measures the location after
        # movement and distinguishes both active terrain orders from idle work.
        work = {0: 'idle', 24: 'idle', 8: 'forest', 13: 'sensor'}
        expected_formers = Counter((owner(u) + 1, u['x'], u['y'], work[u['order_code']])
                                   for u in state['units'] if owner(u) != 0 and u['prototype'] == 'formers')
        compare_field(year, 'rival Former locations and active work', formers[year], expected_formers)
        if year < first_loss:
            continue
        for city in state['bases']:
            slot = owner(city) + 1
            key = year, slot
            expected_units = Counter(u['prototype'] for u in state['units'] if u['owner'] == city['owner'])
            compare_field(key, 'owner inventories', inventory[key], expected_units)
            live = ledger[key]
            if slot == 4:
                posts = Counter(((u['x'], u['y']) == (city['x'], city['y']), {0: 'NO_ORDERS', 2: 'HOLD'}[u['order_code']])
                                for u in state['units'] if u['owner'] == city['owner'])
                compare_field(key, 'Morgan locations (capital or field) and orders', morgan_posts[year], posts)
                compare_field(key, 'Morgan projects', live['project'], city['project']['name'].upper().replace('-', '_'))
                compare_field(key, 'Morgan stocks', live['minerals'], city['resources']['minerals'])
            if slot in first_job and year > first_job[slot]:
                for field in ('nutrients', 'minerals'):
                    compare_field(key, f'post-job {field}', live[field], city['resources'][field])
                compare_field(key, 'post-job worked masks', live['worked_mask'], city['worked_tile_mask'])
                research = state['research'][city['owner']]
                previous = prior[year - 1]['research'][city['owner']]
                if research['target_id'] != previous['target_id']:
                    raise ValueError(f'{key}: unexpected breakthrough in measured lab interval')
                compare_field(key, 'post-job annual labs',
                              live['accumulated'] - ledger[year - 1, slot]['accumulated'],
                              research['accumulated'] - previous['accumulated'])
    print(f"PASS {case['id']} with five supplied Scout losses and autonomous Former work and city assignments")
    for group, n in counts.items():
        print(f'{group}: {n}/{n}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    compare(parser.parse_args().runtime)
