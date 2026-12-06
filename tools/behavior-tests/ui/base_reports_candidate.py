"""Compare mounted HQ button bounds and the facility-sale ledger with the recorded UI."""
import argparse
import json
from pathlib import Path
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fast


def trace(directory, filename):
    output = json.loads((directory / 'observations' / filename).read_text())['observations'][0]
    return output['output']['trace']


def replay(runtime):
    directory = Path(__file__).parent
    suite = next(entry for entry in fast.load_catalog(fast.DEFAULT_CATALOG)['suites']
                 if entry['id'] == 'base-management-reports')
    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / 'scripts.json'
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, Path(work), 120)
        log = (Path(work) / (suite['id'] + '.log')).read_text()
        if result['status'] != 'passed':
            raise RuntimeError(log)
    positions = {}
    credits = {}
    for line in log.splitlines():
        if 'HQ_FOOTER ' in line:
            width, label, *values = line.split('HQ_FOOTER ', 1)[1].split()
            positions[int(width), label] = list(map(int, values))
        if 'SCRAP_RESERVE ' in line:
            step, value = line.split('SCRAP_RESERVE ', 1)[1].split()
            credits[step] = int(value)
    labels = ['Lab', 'E', 'Base', 'SP', 'Orb', 'Mil', 'Pts']
    for filename, width, step in [
        ('smac-gog-classic-hq-reports.json', 1024, 'energy-open'),
        ('smac-gog-classic-report-icons.json', 800, 'initial-energy'),
        ('smacx-gog-2.0-crossfire-report-icons.json', 800, 'initial-energy'),
    ]:
        checkpoint = next(row for row in trace(directory, filename) if row['id'] == step)
        icons = checkpoint.get('locations', checkpoint.get('paint'))['report_icons']
        assert len(icons) == len(labels)
        for icon in icons:
            assert positions[width, labels[icon['index']]] == icon['bounds'] + [int(icon['selected'])], (filename, icon)
    expected = {row['id']: row['paint']['reserves']['change_from_opening']
                for row in trace(directory, 'smac-gog-classic-sell-facility.json')
                if row['id'] in {'sale-cancelled', 'sale-confirmed', 'denial-closed'}}
    assert credits == expected and len(credits) == 3, (credits, expected)
    print('21/21 report icon bounds and selections, 3/3 facility treasury checkpoints')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    replay(parser.parse_args().runtime)
