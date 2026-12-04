"""Replay the mounted Crossfire governor strip and compare its native city projection."""
import argparse
import json
from pathlib import Path
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fast


def replay(runtime):
    directory = Path(__file__).parent
    case = json.loads((directory / 'cases/first-city-governor-modes.json').read_text())['cases'][0]
    recording = json.loads((directory / 'observations/smacx-gog-2.0-first-city-governor-modes.json').read_text())
    reference = next(row for row in recording['observations'] if row['id'] == case['id'])
    suite = next(s for s in fast.load_catalog(fast.DEFAULT_CATALOG)['suites'] if s['id'] == 'base-governor')
    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / 'scripts.json'
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        timeout = max(fast.timeout_budget(suite, None)['effective_seconds'], 240)
        result = fast.run_suite(suite, runtime.resolve(), snapshot, Path(work), timeout)
        log = (Path(work) / 'base-governor.log').read_text()
        if result['status'] != 'passed':
            raise ValueError(log)
    projects = {'COLONY_POD': 0, 'FORMERS': 1, 'SCOUT_PATROL': 2}
    actual = []
    for line in log.splitlines():
        if 'GOVERNOR_SAMPLE ' in line:
            step, flags, choice, stock, queue = line.split('GOVERNOR_SAMPLE ', 1)[1].split()
            actual.append((step, int(flags), projects[choice], int(stock), int(queue)))
    expected = [(s['id'], *(s['native_city'][k] for k in ('governor_byte', 'project_id', 'minerals', 'queue_size')))
                for s in reference['output']['trace']]
    if actual != expected:
        raise ValueError(f'Native city replay disagrees: {actual!r} != {expected!r}')
    print(f'{len(actual)}/{len(expected)} recorded governor checkpoints match flags, project, minerals and queue size')
    reports = json.loads((directory / 'observations/smac-gog-classic-city-governor-turn.json').read_text())
    actual_next = {}
    for line in log.splitlines():
        if 'GOVERNOR_COMPLETED ' in line:
            branch, project, cost = line.split('GOVERNOR_COMPLETED ', 1)[1].split()
            actual_next[branch] = (project.replace('_', ' '), int(cost))
    expected_next = {}
    for record in reports['observations']:
        branch = record['id'].rsplit('-', 1)[1]
        row = next(step['paint']['row'] for step in record['output']['trace'] if step['id'] == 'next-project-report')
        expected_next[branch] = (row['project']['label'], row['production']['cost'])
    if actual_next != expected_next or len(actual_next) != 2:
        raise ValueError(f'Next project disagreement: {actual_next!r} != {expected_next!r}')
    print('2/2 Classic Governor turn outcomes match the project and mineral cost')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    replay(parser.parse_args().runtime)
