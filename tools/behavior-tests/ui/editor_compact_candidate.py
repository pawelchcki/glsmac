"""Replay bounded city editor, stock scenario and compact Crossfire transitions."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

UI = Path(__file__).resolve().parent
sys.path.insert(0, str(UI.parent))
import fast

SUITES = ('editor-compact-replay', 'compact-rename-replay', 'compact-report-replay', 'compact-restart-replay')


def trace(name):
    prefix = 'smac-gog' if name.startswith('classic-') else 'smacx-gog-2.0'
    case, = json.loads((UI / 'cases' / f'{name}.json').read_text())['cases']
    record, = json.loads((UI / 'observations' / f'{prefix}-{name}.json').read_text())['observations']
    if case['id'] != record['id']:
        raise ValueError(f'Case and observation differ for {name}')
    return record['output'], {s['id']: s for s in record['output']['trace']}


def run(runtime, directory):
    snapshot = directory / 'snapshot.json'
    snapshot.write_text(json.dumps(fast.create_snapshot()))
    results = {}
    suites = {s['id']: s for s in fast.load_catalog(fast.DEFAULT_CATALOG)['suites']}
    for name in SUITES:
        status = fast.run_suite(suites[name], runtime.resolve(), snapshot, directory, 150)
        lines = (directory / (name + '.log')).read_text().splitlines()
        if status['status'] != 'passed':
            raise RuntimeError(f'{name}: {status.get("reason", "")}\n' + '\n'.join(lines[-15:]))
        for line in lines:
            if 'EDITOR_COMPACT ' in line:
                route, point, value = json.loads(line.split('EDITOR_COMPACT ', 1)[1])
                if (route, point) in results:
                    raise ValueError(f'Duplicate sample {route}/{point}')
                results[route, point] = value
    return results


def profile(directory):
    exe = directory / 'profile'
    subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++23', '-I', str(fast.ROOT / 'src'),
                    str(UI / 'map_preferences_profile.cpp'), '-o', str(exe)], check=True)
    def read(action):
        result = subprocess.check_output([exe, directory, action], text=True)
        return bool(int(result)) if result else None
    opening = read('new')
    read('hide')
    return {'initial-map': opening, 'cold-title': read('title'), 'loaded-map': read('load'), 'new-game-map': read('new')}


def expected_editor():
    name = 'classic-scenario-base-facilities'
    _, points = trace(name)
    for k in ('facilities-baseline', 'recycling-toggled-on', 'install-editor-done', 'installed-city-reopened',
              'installed-reread', 'recycling-toggled-off', 'remove-editor-done', 'removed-city-reopened',
              'removed-reread', 'restored-editor-done'):
        row = points[k]['paint']
        data = {'facilities': [x['label'] for x in row['facilities']['rows']],
                'minerals': sum(x['filled'] for x in row['stock_grid']['cells'])}
        if 'intakes' in row:
            data['intakes'] = [row['intakes'][r]['change_from_start'] for r in ('nutrients','minerals','energy')]
        yield name, 'facilities', k, data
    name = 'classic-scenario-edit-owner'
    _, points = trace(name)
    for k in ('gaian-owner-current', 'hive-owner-focused', 'hive-owner-reread', 'gaian-owner-focused'):
        rows = points[k]['paint']['owner']['rows']
        selected, = (i for i, row in enumerate(rows) if row['selected'])
        yield name, 'owner', k, {'labels': [r['label'] for r in rows], 'selected': selected}
    for k in ('view-mode-unit-picker', 'foreign-scout-picker-focus'):
        picker = points[k]['paint']['unit_picker']
        rows = picker['rows']
        selected, = (i for i, row in enumerate(rows) if row['selected'])
        yield name, 'owner', k, {'selected':selected, 'owners':[r['owner_marker']['owner'] for r in rows],
                                 'title':picker['title']['label']}
    for k in ('support-before-transfer', 'support-during-transfer', 'support-after-restoration'):
        row = points[k]['paint']
        yield name, 'owner', k, {'stationed': {u['name']: u['owner_marker']['owner'] for u in row['stationed']['units']},
                                 'supported': [row['supported']['icon']['label'].removeprefix('Supported ').upper()]}
    name = 'classic-stock-scenario-turn'
    _, points = trace(name)
    for k, point in points.items():
        row = point['locations']
        if 'choices' in row:
            yield name, 'stock', k, {'choices':[c['selected'] for c in row['choices']]}
        if 'campaign' in row:
            campaign = row['campaign']
            yield name, 'stock', k, {'year':int(campaign['year']['label'].split()[-1]),
                                     'credits':int(campaign['energy']['digits']['label'])}
    for k in ('city-two-turns','city-one-turn','new-colony-pod-stationed'):
        row = points[k]['locations']
        yield name, 'stock', k, {'year': int(row['year']['label']), 'credits': int(row['energy']['label']),
            'project': row['project']['label'], 'minerals': sum(c['filled'] for c in row['mineral_cells']),
            'estimate': int(row['estimate']['label'].split()[-1]), 'size': len(row['citizen_portraits']),
            'stationed': len(row['stationed_units']), 'waiting': sum('EMPTY SLOT' not in s['label'] for s in row['queue_rows'])}


def expected_compact():
    name = 'crossfire-city-rename'
    _, points = trace(name)
    for k, row in points.items():
        if k == 'city-tutorial':
            continue
        data = {'name': row['name']}
        if k in ('rename-open','rename-typed','rename-reopened','rename-retyped'):
            paint = row['paint']
            elements = {x['id']: x for x in paint['elements']}
            data.update(frame=elements['name-dialog']['bounds'], ok=paint['controls']['ok']['bounds'],
                        cancel=paint['controls']['cancel']['bounds'])
            data['draft'] = elements.get('typed-name',elements.get('original-name'))['label']
        yield name, 'rename', k, data
    name = 'crossfire-report-navigation'
    _, points = trace(name)
    for k, row in points.items():
        loc = row['locations']
        if 'card' in loc:
            yield name, 'reports', k, {field: loc[field] for field in ('card','tab')}
        if 'lower_tab' in loc:
            data = {field: loc[field] for field in ('tab','lower_tab')}
            if k == 'base-best':
                data['cities'] = [x['label'] for x in loc['elements'] if x['id'].startswith('rank-base-')]
            yield name, 'reports', k, data
        native = row['datalinks_native']
        if native['visible']:
            yield name, 'reports', k, {field: native[field] for field in ('category','history','article')}
    for name in ('crossfire-compact-save-restart', 'crossfire-preferences-restart'):
        output, points = trace(name)
        for k in ('initial-map','game-preferences','map-preferences','names-draft-off','names-applied-off'):
            data = {'show': points[k]['committed']['show_base_names']}
            if k in ('map-preferences','names-draft-off'):
                checkbox, = [r for r in points[k]['panel']['rows'] if r['label'] == 'SHOW BASE NAMES.']
                data['checked'] = checkbox['checked']
            yield name, 'restart', k, data
        for k in ('initial-map','cold-title','loaded-map','new-game-map'):
            if k in points:
                yield name, 'profile', k, {'show': points[k]['committed']['show_base_names']}
        if 'loaded-map' in points:
            save = points['save-open']['save']
            yield name, 'restart', 'save-open', {'field':save['field']['bounds']}
            yield name, 'restart', 'save-typed', {'filename':points['save-typed']['save']['field']['text']['label']}
            load = points['load-open']['load']
            yield name, 'restart', 'load-open', {'frame':load['frame'], 'selected':load['selected_file']['label']}
            summary = points['load-summary']['summary']
            yield name, 'restart', 'load-summary', {'frame':summary['frame'], 'labels':[summary[k]['label'] for k in ('difficulty','leader','year')]}
            world = output['world']
            yield name, 'restart', 'loaded-map', {'turn': world['turn'], **{k:len(world[k]) for k in ('players','bases','units')}}
            yield name, 'restart', 'save-written', {'filename': output['save_filename']}


def replay(runtime):
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        actual = run(runtime, directory)
        for k, show in profile(directory).items():
            actual['profile', k] = {'show': show}
    failures = []
    counts = {}
    covered = {}
    for name, route, point, expected in (*expected_editor(), *expected_compact()):
        success, total = counts.get(name,(0,0))
        values = actual.get((route,point), {})
        covered.setdefault(name,set()).add(point)
        for key, wanted in expected.items():
            value = values.get(key)
            if isinstance(value,str) and (key == 'draft' or (key == 'tab' and route == 'reports')):
                value = value.upper() if key == 'draft' else value.lower()
            total += 1
            if value == wanted:
                success += 1
            else:
                failures.append(f'{name}/{point}/{key}: candidate {value!r}, recorded {wanted!r}')
        counts[name] = success, total
    for name, (success,total) in counts.items():
        print(f'{name}: {success}/{total} field comparisons across {len(covered[name])}/{len(trace(name)[1])} recorded checkpoints')
    if failures:
        raise ValueError('\n'.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    replay(parser.parse_args().runtime)
