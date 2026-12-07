"""Compare native city stocks, treasuries and hurry quotes to recorded city projections."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fast


def observation(directory, stem):
    case = json.loads((directory / 'cases' / f'{stem}.json').read_text())['cases'][0]
    recording = json.loads((directory / 'observations' / f'smacx-gog-2.0-{stem}.json').read_text())
    return next(row['output']['trace'] for row in recording['observations'] if row['id'] == case['id'])


def expected_samples(directory):
    expected = {}
    for stem, sample in [('first-city-hurry', 'partial-unit'), ('first-city-hurry-full', 'full-unit')]:
        trace = observation(directory, stem)
        quote = next(row for row in trace if row['screen'] == 'quote')
        expected[f'quote-{sample}'] = (quote['raw_minerals'], quote['energy']['1'], quote['render']['full_cost_energy'])
        # The paid city does not show a new quote.
        expected[sample] = (trace[-1]['raw_minerals'], trace[-1]['energy']['1'])
    trace = observation(directory, 'transcendence-partial-payment')
    for row in trace:
        if row['id'] in {'voice-quote', 'voice-paid', 'ascent-quote', 'ascent-remaining-quote'}:
            city = next(base for base in row['world']['bases'] if base['owner'] == 1)
            sample = (city['raw_minerals'], row['diplomacy']['relationships']['player:1']['energy'])
            if 'price' in row['paint']:
                sample += (row['paint']['price'],)
            expected[row['id']] = sample
    state = directory.parent / 'state_trace'
    case = json.loads((state / 'cases/ai-hurry-energy.json').read_text())['cases'][0]
    recording = json.loads((state / 'observations/smacx-gog-2.0-ai-hurry-energy.json').read_text())
    output = next(row['output'] for row in recording['observations'] if row['id'] == case['id'])
    settled = next(cp['state'] for cp in output['checkpoints'] if cp['id'] == 'year-2103')
    factions = {player['id']: player['faction'] for player in settled['players']}
    for event in settled['hurry_energy_trace']['events']:
        if event['kind'] == 'hurry-debit':
            faction = factions[event['owner']]
            expected['MORGANITES' if faction == 'MORGAN' else faction] = tuple(event[k] for k in ('before', 'credits', 'minerals'))
    reports = json.loads((directory / 'observations/smacx-gog-2.0-transcendence-projects.json').read_text())
    cases = json.loads((directory / 'cases/transcendence-projects.json').read_text())['cases']
    case_ids = {row['id'] for row in cases}
    score = next(cp for row in reports['observations'] if row['id'] in case_ids
                 for cp in row['output']['trace'] if cp['id'] == 'transcendence-score')
    expected['score'] = (int(score['paint']['rows'][-1]['value']['label']),)
    for cp in observation(directory, 'crossfire-city-queue'):
        if cp['id'] in {'map', 'tutorial', 'city-closed'}:
            continue
        native = cp['native']
        queue = native['queues']['1']
        picker = native['picker']
        selected = next((row['slot'] for row in cp['queue_pane']['rows'] if row['selected']), 0)
        expected['queue-' + cp['id']] = (queue['size'], int(queue['governor_active']), native['stock_minerals'],
                                         selected, picker['selected_index'] + 1 if native['picker_visible'] else 0)
    return expected


def replay(runtime):
    expected = expected_samples(Path(__file__).parent)
    suite = next(s for s in fast.load_catalog(fast.DEFAULT_CATALOG)['suites'] if s['id'] == 'base-production-economy')
    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / 'scripts.json'
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, Path(work), 90)
        log = (Path(work) / 'base-production-economy.log').read_text()
        if result['status'] != 'passed':
            raise ValueError(log)
        actual = {}
        for line in log.splitlines():
            if 'CITY_QUEUE ' in line:
                key, *values = line.split('CITY_QUEUE ', 1)[1].split()
                actual['queue-' + key] = tuple(map(int, values))
            if 'ASCENT_SCORE ' in line:
                actual['score'] = (int(line.split('ASCENT_SCORE ', 1)[1]),)
            if 'AI_HURRY_SAMPLE ' in line:
                key, *values = line.split('AI_HURRY_SAMPLE ', 1)[1].split()
                actual[key] = tuple(map(int, values))
            if 'PRODUCTION_SAMPLE ' in line:
                key, *values = line.split('PRODUCTION_SAMPLE ', 1)[1].split()
                actual[key] = tuple(map(int, values[:len(expected[key])]))
    if actual != expected:
        raise ValueError(f'Native production replay disagrees: {actual!r} != {expected!r}')
    print(f'{len(expected)}/{len(expected)} production checkpoints agree on the projected economy or queue and picker state'
          f' ({result["scenarios"]} GSE scenarios, {result["assertions"]} assertions)')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    replay(parser.parse_args().runtime)
