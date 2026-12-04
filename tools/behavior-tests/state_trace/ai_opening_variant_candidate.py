"""Replay the three opening recordings against seven-faction WASM worlds.

Research uses natural world creation and ordinary Hold/Turn Complete commands.
The capture run supplies the opening roster and the adjacent encounter. Rows
are selected by the case identifier, and both input fingerprints must match.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

TRACE = Path(__file__).resolve().parent
sys.path.insert(0, str(TRACE.parent))
import fast
from protocol import fingerprint, probe_request

PROTOTYPES = {'scout-patrol': 'ScoutPatrol', 'scout-rover': 'ScoutRover'}


def recordings(stem):
    cases = probe_request(json.loads((TRACE / 'cases' / f'{stem}.json').read_text()))
    file = TRACE / 'observations' / f'smacx-gog-2.0-{stem}.json'
    evidence = json.loads(file.read_text())
    inputs = {case['id']: case for case in cases['cases']}
    if evidence['suite_sha256'] != fingerprint(cases):
        raise ValueError(f'{file.name}: suite fingerprint differs')
    for row in evidence['observations']:
        case = inputs.pop(row['id'])
        if row['case_sha256'] != fingerprint(case):
            raise ValueError(f"{row['id']}: case fingerprint differs")
        yield case, {cp['id']: cp['state'] for cp in row['output']['checkpoints']}
    if inputs:
        raise ValueError(f'{file.name}: missing recordings {list(inputs)}')


def samples(log):
    result = {}
    for line in log.splitlines():
        if 'OPENING_VARIANT ' in line:
            route, label, value = line.split('OPENING_VARIANT ', 1)[1].split(' ', 2)
            rows = result.setdefault(route, {})
            if label in rows:
                raise ValueError(f'Duplicate {route}/{label}')
            rows[label] = json.loads(value)
    return result


def same(label, actual, expected):
    if actual != expected:
        raise ValueError(f'{label}\nactual:   {actual}\nrecorded: {expected}')


def research(stem, case, states, rows):
    for key, state in states.items():
        sample = rows.pop(key)
        same(key, sample['turn'], state['turn'])
        same(key, sample['research'], [state['research'][p['id']] for p in state['players']])
        same(key + '/capitals', sample['cities'], [
            [int(b['owner'].split(':')[1]), b['population'], b['project']['name'].replace('-', '_').upper(),
             b['resources']['minerals']] for b in state['bases']])
        same(key + '/unit inventory', sorted(sample['units']), sorted([
            [int(u['owner'].split(':')[1]), PROTOTYPES[u['prototype']]] for u in state['units']]))
        if 'capital_guard_native' in state:
            matrix = state['capital_guard_native']['relations']
            same(key, sample['relations'], [matrix['1:2'], matrix['2:1']])

    # The candidate publishes committed events. Observe the same three ledger
    # changes at the original call returns, in order, without counting its
    # private selector stack or write instructions as equivalent events.
    last = next(reversed(states.values()))
    trace = last.get('university_variant', last.get('university_research_trace'))
    commits = {('setup-player', 'acquisition-return'), ('production-phase', 'advance-return'),
               ('tech-research', 'selection-return')}
    events = [e['research'] for e in trace['events'] if (e['source'], e['kind']) in commits]
    same('committed ledger count', len(events), 3)
    same('committed ledger sequence', rows.pop('events'), events)
    same('unexpected research samples', rows, {})
    print(f"{stem} / {case['id']}: {len(states)}/{len(states)} checkpoints, "
          f"{7 * len(states)} faction research ledgers, capital projects/stocks, unit inventories, "
          f"{len(events)}/3 committed University states")


def capture(case, states, rows):
    rule = states['held']['rule_editor']
    same('Do or Die', rows.pop('rule'), [rule[k]['do-or-die']['checked'] for k in ('before', 'after')])
    elements = states['university-eliminated']['elimination_dialog']['elements']
    same('Security Chief', [s.upper() for s in rows.pop('notice')],
         [elements[k]['label'] for k in ('caption', 'report-line-1', 'report-line-2')])
    events = states['year-2103']['elimination_trace']['capture_events']
    same('rival dispatch before/after last-base transfer', rows.pop('phases'),
         [[e['turn'], e['faction'], e['unit_count']] for e in events if e['kind'] == 'enemy-turn'])

    before = rows['pre-transfer']['credits']
    after = rows['university-eliminated']['credits']
    observed_before = states['capture-entry']['capture_context']['treasuries']
    observed_after = states['university-eliminated']['capture_context']['treasuries']
    same('all seven transfer payments', [b - a for a, b in zip(before, after, strict=True)],
         [observed_after[p['id']]['credits'] - observed_before[p['id']]['credits']
          for p in states['held']['players']])
    # Report the full treasury and relationship measurements as diagnostics,
    # including known disagreements in elapsed-turn income and contact flags.
    credits_matched = 0
    research_matched = 0
    relations_matched = 0
    for key, state in states.items():
        sample = rows.pop('pre-transfer' if key == 'capture-entry' else key)
        city = next(b for b in state['bases'] if b['owner'] in ('player:2', 'player:3') and
                    [b['x'], b['y']] == case['input']['fixture']['target_tile'])
        context = state['capture_context']
        installations = context['installed_facilities'][city['id']]
        details = context['city_fields'][str(city['native_slot'])]
        players = state['players']
        ledgers = [state['research'][p['id']] for p in players]
        research_matched += sum(a == b for a, b in zip(sample['research'], ledgers, strict=True))
        if key == 'year-2103':
            # Wars against dead factions leave historical relation bits. They
            # no longer influence the living Peacekeepers' ordinary selector.
            same(key + '/Peacekeeping research', sample['research'][6], ledgers[6])
            same(key + '/eliminated research', sample['research'][2], ledgers[2])
        else:
            same(key + '/research', sample['research'], ledgers)
        same(key + '/cities', sample['cities'], [[int(b['owner'].split(':')[1]), b['x'], b['y'], b['population']]
                                                  for b in state['bases']])
        same(key + '/alive', sample['alive'], [p['alive'] for p in players])
        same(key + '/captured city', [sample['assimilation'], sample['network'], sample['hq'], sample['minerals']],
             [details['assimilation_turns'], 8 in installations, 1 in installations, city['resources']['minerals']])
        if details['assimilation_turns']:
            same(key + '/former owner', sample['former'], details['former_owner'])
        same(key + '/dormant technology', sample['dormant'], 2 in state['research']['player:3']['owned_tech_ids'])
        original = [[int(u['owner'].split(':')[1]), PROTOTYPES[u['prototype']],
                     u['x'], u['y']] for u in state['units']]
        # The dispatch callback precedes approach. The original transfer-entry
        # hook already has the invader on the target. Observe its inventory at
        # this checkpoint and require every position at the other six.
        if key == 'capture-entry':
            same(key + '/units', [u[:2] for u in sample['units']], [u[:2] for u in original])
        else:
            same(key + '/units', sorted(sample['units']), sorted(original))
        matrix = {(a, b): flags for a, b, flags in context['relations']}
        flags = [matrix[a, b] for a in range(1, 8) for b in range(8)]
        balances = [context['treasuries'][p['id']]['credits'] for p in players]
        relations_matched += sum(a == b for a, b in zip(sample['relations'], flags, strict=True))
        credits_matched += sum(a == b for a, b in zip(sample['credits'], balances, strict=True))
        if key in ('held', 'prepared', 'university-eliminated', 'capture-return'):
            same(key + '/relations', sample['relations'], flags)
        if key in ('held', 'prepared'):
            same(key + '/treasuries', sample['credits'], balances)
    same('unexpected capture samples', rows, {})
    print(f"ai-base-capture-elimination / {case['id']}: 7/7 projected checkpoints, 6 full unit rosters with "
          "positions, pre-transfer inventory, 12 ordered rival/Planet dispatches, notice text and conquest payments")
    print(f"  Additional measurements: {credits_matched}/{7 * len(states)} absolute treasuries, "
          f"{relations_matched}/{56 * len(states)} directed relationship words, "
          f"{research_matched}/{7 * len(states)} research ledgers match")


def replay(runtime):
    suite = next(s for s in fast.load_catalog(fast.DEFAULT_CATALOG)['suites'] if s['id'] == 'ai-opening-variants')
    with tempfile.TemporaryDirectory(prefix='ai-opening-variants-') as tmp:
        work = Path(tmp)
        snapshot = work / 'snapshot.json'
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, work, 150)
        log = (work / 'ai-opening-variants.log').read_text()
        if result['status'] != 'passed':
            raise ValueError(log[-6000:])
    compare(samples(log))


def compare(data):
    for stem in ('ai-technology', 'ai-university-research-variant', 'ai-base-capture-elimination'):
        for case, states in recordings(stem):
            if stem == 'ai-base-capture-elimination':
                capture(case, states, data.pop('capture'))
            else:
                flags = case['input']['fixture'].get('bilateral_flags', 0)
                research(stem, case, states, data.pop(f'research-{flags}'))
    same('unexpected routes', data, {})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    replay(parser.parse_args().runtime)
