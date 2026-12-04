"""Replay the three opening recordings against seven-faction WASM worlds.

Research uses natural world creation and ordinary Hold/Turn Complete commands.
The capture run supplies the capital sites and the adjacent encounter. Rows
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

    before = rows['capture-entry']['credits']
    after = rows['university-eliminated']['credits']
    observed_before = states['capture-entry']['capture_context']['treasuries']
    observed_after = states['university-eliminated']['capture_context']['treasuries']
    same('all seven transfer payments', [b - a for a, b in zip(before, after, strict=True)],
         [observed_after[p['id']]['credits'] - observed_before[p['id']]['credits']
          for p in states['held']['players']])
    differences = []
    exact_checkpoints = 0
    matches = {'treasuries': 0, 'relations': 0, 'research': 0, 'network nodes': 0}

    def compare_rows(key, field, identifiers, actual, expected):
        for identity, value, recorded in zip(identifiers, actual, expected, strict=True):
            if value == recorded:
                matches[field] += 1
            else:
                differences.append(f'{key}/{field}/{identity}: candidate {value}, recorded {recorded}')

    for key, state in states.items():
        prior_count = len(differences)
        sample = rows.pop(key)
        city = next(b for b in state['bases'] if b['owner'] in ('player:2', 'player:3') and
                    [b['x'], b['y']] == case['input']['fixture']['target_tile'])
        context = state['capture_context']
        installations = context['installed_facilities'][city['id']]
        details = context['city_fields'][str(city['native_slot'])]
        players = state['players']
        ledgers = [state['research'][p['id']] for p in players]
        ids = [p['id'] for p in players]
        compare_rows(key, 'research', ids, sample['research'], ledgers)
        same(key + '/cities', sample['cities'], [[int(b['owner'].split(':')[1]), b['x'], b['y'], b['population']]
                                                  for b in state['bases']])
        compare_rows(key, 'network nodes', [b['id'] for b in state['bases']], sample['nodes'],
                     [8 in context['installed_facilities'][b['id']] for b in state['bases']])
        same(key + '/alive', sample['alive'], [p['alive'] for p in players])
        same(key + '/captured city', [sample['assimilation'], sample['network'], sample['hq'], sample['minerals']],
             [details['assimilation_turns'], 8 in installations, 1 in installations, city['resources']['minerals']])
        same(key + '/captured city workers', sample['workers'], city['jobs']['workers'])
        if details['assimilation_turns']:
            same(key + '/former owner', sample['former'], details['former_owner'])
        same(key + '/dormant technology', sample['dormant'], 2 in state['research']['player:3']['owned_tech_ids'])
        original = [[int(u['owner'].split(':')[1]), PROTOTYPES[u['prototype']],
                     u['x'], u['y']] for u in state['units']]
        same(key + '/units', sorted(sample['units']), sorted(original))
        matrix = {(a, b): flags for a, b, flags in context['relations']}
        flags = [matrix[a, b] for a in range(1, 8) for b in range(8)]
        balances = [context['treasuries'][p['id']]['credits'] for p in players]
        compare_rows(key, 'relations', [f'{a}->{b}' for a in range(1, 8) for b in range(8)],
                     sample['relations'], flags)
        compare_rows(key, 'treasuries', ids, sample['credits'], balances)
        exact_checkpoints += len(differences) == prior_count
    same('unexpected capture samples', rows, {})
    print(f"ai-base-capture-elimination / {case['id']}: {exact_checkpoints}/{len(states)} complete checkpoints match, "
          f"{len(states)}/{len(states)} complete unit-position rosters, 12 ordered rival/Planet dispatches, "
          "notice text and conquest payments match")
    print(f"  {matches['treasuries']}/{7 * len(states)} absolute treasuries, "
          f"{matches['relations']}/{56 * len(states)} directed relationship words, "
          f"{matches['research']}/{7 * len(states)} research ledgers match, "
          f"{matches['network nodes']}/{sum(len(s['bases']) for s in states.values())} Network Node installations match")
    if differences:
        raise ValueError('Capture checkpoint differences\n' + '\n'.join(differences))


def replay(runtime):
    suite = next(s for s in fast.load_catalog(fast.DEFAULT_CATALOG)['suites'] if s['id'] == 'ai-opening-variants')
    with tempfile.TemporaryDirectory(prefix='ai-opening-variants-') as tmp:
        work = Path(tmp)
        snapshot = work / 'snapshot.json'
        sources = fast.create_snapshot()
        script = 'GLSMAC_data/tests/ai_opening_variants.gls.js'
        (_, rounds), = recordings('ai-university-social-completion')
        last_year = max(s['turn'] for s in rounds.values())
        sources[script] = f'test.relationship_years = {last_year};\n' + sources[script]
        snapshot.write_text(json.dumps(sources))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, work, 150)
        log = (work / 'ai-opening-variants.log').read_text()
        if result['status'] != 'passed':
            raise ValueError(log[-6000:])
    compare(samples(log))


def compare(data):
    (_, rounds), = recordings('ai-university-social-completion')
    sampled = data.pop('relationships')
    years = sorted({s['turn'] for s in rounds.values() if s['turn'] > 3})
    for year in years:
        state = rounds[f'resolved-{2100 + year}']
        matrix = state['capital_guard_native']['relations']
        expected = [matrix[f'{a}:{b}'] for a in range(1, 8) for b in range(8)]
        same(f'MY{2100 + year} relationship words', sampled.pop(str(year)), expected)
    same('unexpected annual relationship samples', sampled, {})
    print(f'{len(years) * 56}/{len(years) * 56} relationship words across the extended Vendetta opening')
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
