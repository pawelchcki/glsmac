#!/usr/bin/env python3
"""Replay the recorded Council policy projections on a native or WASM game.

The fixture authors the seven capitals, research, commlinks, treasuries and
elapsed date/population. It exercises normal Council events, persisted votes,
weights, agenda, refusal, resolution and award. Supreme Leader uses the mounted
Commlink with the native city editor event, each population readback, ballot
control rectangles and the ending controls. Rasterization, intervening turn
simulation and unrelated actors remain outside these projections.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from fast import create_snapshot
from protocol import fingerprint

MOTIONS = {'salvage-vote': 2, 'charter-vote': 8, 'global-trade-vote': 3,
           'council-cooldown': 3, 'governor-vote': 0, 'council-locations': 0}
TECHS = {'MilAlg': 17, 'PlaEcon': 61, 'MindMac': 41, 'Orbital': 77}
LEADERS = ['deirdre', 'yang', 'zakharov', 'morgan', 'santiago', 'miriam', 'lal']


def literal(value):
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int):
        return str(value) if value >= 0 else f'(0 - {-value})'
    if isinstance(value, str):
        return "'" + value.replace('\\', '\\\\').replace("'", "\\'") + "'"
    return '[' + ','.join(map(literal, value)) + ']'


def play(motion, vote=-1):
    return [f"f.act('open', {motion});", f"f.act('vote', {literal(vote)});", "f.act('ack', 0);"]


def incoming():
    return ["f.game.event('complete_turn', {}); f.process_events();", "f.act('incoming', 1);"]


def fixture(suite, case):
    fixture = case['input'].get('fixture', case['input'])
    technologies = [TECHS[fixture[k]] for k in ('gaian_added_technology', 'gaian_alternate_motion_technology') if k in fixture]
    population = fixture.get('capital_population', 1)
    supreme = suite.startswith('supreme-leader')
    if suite == 'council-elapsed':
        technologies = [61]
    if suite == 'governor-charter-choice':
        technologies, population = [17, 61], 3
    contacts = [n - 1 for n in fixture.get('gaian_known_contacts', range(2, 8))]
    commands = [f'const f = fixture({literal(technologies)}, {1 if supreme else population}, {literal(contacts)});', 'let v = f.view();']
    if supreme:
        commands.append(f"const route = #include('./_supreme_leader_fixture')(f, {population}, {literal(contacts)});")
    if suite in ('incoming-governor', 'council-elapsed'):
        commands.extend(play(3))
    if suite == 'council-elapsed':
        commands.extend(incoming() + ["f.act('vote', 1);", "f.act('ack', 0);"])
    if suite == 'governor-charter-choice':
        commands.extend(play(0, 1) + play(3, -2) + ["f.age(11, 1);", "f.act('open', 8);"])
    if suite == 'governor-vote':
        commands.append("f.act('open', 0);")
    return commands


def act(suite, case, checkpoint):
    motion = MOTIONS.get(suite)
    if checkpoint == 'open-ballot':
        return [f"f.act('open', {motion});"]
    if checkpoint in ('cast-yea', 'cast', '2101-trade-veto', 'cast-vote', 'cast-deirdre', 'cast-deirdre-vote'):
        vote = 1 if checkpoint in ('cast-vote', 'cast-deirdre', 'cast-deirdre-vote') else -2 if 'veto' in checkpoint or case['input'].get('choice') == 'veto' else -1
        return [f"f.act('vote', {literal(vote)});"]
    if checkpoint in ('close-result', 'close-failed-result', 'victory-notice', 'governor-welcome', '2101-trade-return', 'acknowledge-result', 'acknowledge-election'):
        return ["f.act('ack', 0);"]
    if checkpoint == 'turn-complete-yang-call':
        return incoming()[:1]
    if checkpoint == 'acknowledge-call':
        return incoming()[1:]
    if checkpoint in ('open-election', '2101-trade-ballot', '2111-charter-ballot', '2121-ballot'):
        code = {'open-election': 0, '2101-trade-ballot': 3, '2111-charter-ballot': 8, '2121-ballot': 3}[checkpoint]
        return [f"f.act('open', {code});"]
    if checkpoint in ('2110-charter-commlink', '2111-trade-commlink', '2120-commlink', '2121-commlink'):
        return [f'f.age({int(checkpoint[:4]) - 2100}, 1);']
    return []


def project(suite, case, cp, increments=None):
    name = cp['id']
    supreme = suite.startswith('supreme-leader')
    command = [f'route.act({literal(name)});', 'ui = route.sample();'] if supreme else act(suite, case, name)
    assertions = []
    paint = cp.get('paint', cp.get('main_paint')) or {}
    election = cp.get('election', cp.get('native', {}).get('election', {}))
    if 'vote_weights' in election:
        governor = election['governor']
        assertions.extend([('v.proposal', election['proposal_code']), ('v.governor', governor - 1 if governor >= 1 else governor),
                           ('v.outcome', election['outcome_code']), ('v.votes', election['faction_votes']), ('v.weights', election['vote_weights'])])
        candidate = election['candidate_slot'] - 1
        candidate_field = 'v.governor' if election['proposal_code'] == 0 and election['outcome_code'] == 1 else 'v.convener'
        assertions.append((candidate_field, candidate))
        if election['proposal_code'] == 1:
            assertions.append(('v.winner', candidate if election['outcome_code'] == 1 else -1))
    for key, glyph in (paint.get('tally') or {}).items():
        if key in ['yea', 'nay'] + LEADERS and isinstance(glyph, dict) and ': ' in glyph.get('text', ''):
            assertions.append((f'v.{key}' if key in ('yea', 'nay') else f'v.totals[{LEADERS.index(key)}]', int(glyph['text'].split(': ')[1])))
    choices = paint.get('choices') or []
    if choices and ('agenda' in name or name == 'open-council'):
        if all('label' in row for row in choices):
            assertions.append(('agenda(v)', [row['label'] for row in choices]))
    if suite == 'council-locations' and name == 'open-council':
        assertions.append(('v.eligible', not bool(paint.get('reason'))))
    if suite == 'council-locations' and name == 'open-ballot':
        assertions.append(('v.weights', [seat['votes'] for seat in paint['seats']]))
    if name == 'turn-complete-yang-call':
        assertions.extend([('v.phase', 'notice'), ('v.incoming_convener', 1)])
    denied = {'select-blocked-trade-pact': 3, '2120-notice': 3, '2110-charter-notice': 8, '2111-trade-proposal-notice': 3}
    if name in denied:
        message = ' '.join(x['text'] for x in paint['message'])
        assertions.append((f"#uppercase(f.reason('open', {denied[name]}))", message))
    diplomacy = cp.get('world', {}).get('diplomacy', {})
    if supreme:
        diplomacy = cp.get('diplomacy', diplomacy)
    balances = diplomacy.get('relationships', {})
    if balances:
        assertions.append(('f.contacts()', [[bool(value & 8) for value in balances[f'player:{i}']['status'][1:]] for i in range(1,8)]))
    if supreme:
        assertions.extend(supreme_checks(cp, paint))
        if name == 'grown-base':
            assertions.append(('route.sizes', increments))
    if suite == 'salvage-vote':
        assertions.append(('f.credits()', [balances[f'player:{i}']['energy'] for i in range(1,8)]))
    if suite in ('council-locations', 'governor-cooldown', 'governor-vote', 'governor-charter-choice', 'incoming-governor'):
        screen = None
        rows = paint.get('rows', paint.get('choices', []))
        if paint.get('seats'):
            screen = 'board'
            seats = paint['seats']
            assertions.append(('ui.seats', [s['id'].upper() for s in seats]))
            if all('choice' in s for s in seats):
                assertions.append(('ui.votes', [(s['choice'] or {}).get('text', '') for s in seats]))
            effect = paint.get('effect')
            if isinstance(effect, dict):
                assertions.append(('ui.effect', effect['text']))
            heading = paint.get('motion', {}).get('text', paint.get('proposal'))
            if heading:
                assertions.append(('ui.title', heading))
            if isinstance(paint.get('outcome'), dict):
                assertions.append(('ui.outcome', paint['outcome']['text']))
            tally = paint.get('tally') or {}
            if tally:
                groups = ('yea', 'nay') if 'yea' in tally else LEADERS
                lines = [tally[k]['text'] for k in groups if k in tally]
                if lines:
                    assertions.append(('ui.tallies', lines))
        elif name == 'turn-complete-yang-call' or name == 'governor-welcome':
            screen = 'incoming' if name == 'turn-complete-yang-call' else 'welcome'
            assertions.append(('ui.lines', [line['text'] for line in paint['message']]))
        elif rows and (rows[0].get('label', rows[0].get('id', '')).upper() == 'ABSTAIN'):
            screen = 'candidates'
            assertions.append(('ui.rows', [row.get('label', row.get('id')).upper() for row in rows]))
            assertions.append(('ui.row_rectangles', [row['bounds'] for row in rows]))
        elif name == 'open-council':
            screen = 'agenda'
            assertions.append(('ui.title', paint['caption']))
        if screen is not None:
            command.append(f"ui = f.dialog('{screen}');")
            buttons = paint.get('buttons', {})
            if buttons:
                assertions.append(('ui.buttons', [k.upper() for k in sorted(buttons, key=lambda k: buttons[k][0])]))
            if screen in ('board', 'candidates'):
                controls = sorted(buttons.values(), key=lambda box: box[0]) or [paint.get('vote', paint.get('ok'))]
                if all(isinstance(box, list) for box in controls):
                    assertions.append(('ui.rectangles', controls))
    if assertions:
        command.append('v = f.view();')
    if assertions:
        fields = ','.join(field for field, _ in assertions)
        command.append(f"#print('COUNCIL_SAMPLE|{name}|' + #json_text_exact([{fields}]));")
    return command, assertions


def supreme_checks(cp, paint):
    name = cp['id']
    bases = sorted(cp['world']['bases'], key=lambda base: base['owner'])
    checks = [('ui.populations', [base['population'] for base in bases])]
    if 'editor' in cp:
        checks.extend([('ui.editor', cp['editor']['active']), ('ui.editor_used', cp['editor']['used'])])
    if name in ('editor-warning', 'editor-consent'):
        checks.extend([('ui.title', paint['caption']['text']), ('ui.rows', [r['text'] for r in paint['choices']]),
                       ('ui.selected', next(i for i, row in enumerate(paint['choices']) if row['highlighted']))])
    drawer = paint.get('commlink') or {}
    if drawer:
        checks.append(('ui.contacts', [r['id'] for r in drawer['contacts']]))
        if 'votes_text' in drawer:
            checks.append(('ui.commlink_votes', drawer['votes_text']))
    if name in ('open-commlink', 'close-result', 'close-failed-result'):
        checks.append(('ui.screen', 'commlink'))
    if name in ('open-agenda', 'highlight-supreme-leader'):
        checks.extend([('ui.screen', 'agenda'), ('ui.title', paint['caption']),
                       ('ui.selected', next(r['index'] for r in paint['choices'] if r['highlighted']))])
    if name in ('open-ballot', 'cast-yea'):
        buttons = sorted(paint['buttons'], key=lambda k: paint['buttons'][k][0])
        checks.extend([('ui.screen', 'ballot' if name == 'open-ballot' else 'result'),
                       ('ui.title', paint['motion']['text']), ('ui.effect', paint['candidate']['text']),
                       ('ui.buttons', [k.upper() for k in buttons]),
                       ('ui.rectangles', [paint['buttons'][k] for k in buttons]),
                       ('ui.seats', [s['id'] for s in paint['seats']]),
                       ('ui.weights', [s['weight'] for s in paint['seats']]),
                       ('ui.markers', [(s['choice'] or {}).get('label', '') for s in paint['seats']]),
                       ('ui.tallies', [paint['tally'][k]['text'] for k in ('yea', 'nay')])])
        if paint['outcome']:
            checks.append(('ui.message', paint['outcome']['text']))
    if name == 'victory-notice':
        checks.extend([('ui.screen', 'victory'), ('ui.title', paint['caption']['text']),
                       ('ui.lines', [paint['message']['text'], paint['congratulations']['text']])])
    if name in ('victory-chronicle', 'memorial'):
        checks.extend([('ui.screen', 'chronicle' if name == 'victory-chronicle' else 'memorial'),
                       ('ui.buttons', [paint['button']['text']])])
        if 'chronicle' in paint:
            checks.append(('ui.message', {'topics': paint['chronicle']['topics']}))
    return checks


def generate(suite, case, observation):
    commands = fixture(suite, case)
    if suite.startswith('supreme-leader') and case['input']['actions'] != [s['id'] for s in observation['trace']]:
        raise ValueError(f"Recorded actions changed for {case['id']}")
    expected = {}
    for cp in observation.get('trace', observation.get('boundary', [])):
        calls, assertions = project(suite, case, cp, observation.get('population_increments'))
        commands.extend(calls)
        if assertions:
            expected[cp['id']] = assertions
    if not expected:
        raise ValueError(f"Empty candidate projection for {case['id']}")
    commands.extend(['f.retire();', f"#print({literal('COUNCIL_MATCH ' + case['id'])});"])
    source = "const fixture = #include('./_council_fixture');\nlet ui = null;\nconst agenda = (v) => { const names = []; for (row of v.agenda) { names :+ #uppercase(row.label); } return names; };\n" + '\n'.join(commands)
    return source, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--native', type=Path); group.add_argument('--wasm', type=Path)
    parser.add_argument('--suite', action='append', default=[])
    args = parser.parse_args()
    runtime = (args.native or args.wasm).resolve()
    files = [runtime] if args.native else [runtime, runtime.with_suffix('.wasm')]
    def binary_hashes():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    hashes = binary_hashes()
    snapshot = create_snapshot()
    print('Runtime ' + json.dumps(hashes, sort_keys=True) + ', script snapshot ' + fingerprint(snapshot), flush=True)
    totals = [0, 0, 0]
    with tempfile.TemporaryDirectory(prefix='council-replay-') as name:
        work = Path(name)
        if args.native:
            for path, content in snapshot.items():
                dest = work / path; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_text(content)
        script = 'GLSMAC_data/tests/council_replay.gls.js'
        for path in sorted((HERE / 'cases').glob('planetary-*.json')):
            suite = path.stem.removeprefix('planetary-')
            if args.suite and suite not in args.suite:
                continue
            cases = json.loads(path.read_text())['cases']
            observations = json.loads((HERE / 'observations' / ('smacx-gog-2.0-' + path.name)).read_text())['observations']
            for case, observation in zip(cases, observations, strict=True):
                if case['id'] != observation['id'] or observation['case_sha256'] != fingerprint(case):
                    raise ValueError(f"Observation input changed: {case['id']}")
                source, expected = generate(suite, case, observation['output'])
                checks = sum(map(len, expected.values())); count = len(expected)
                if args.native:
                    (work/script).write_text(source)
                    argv = [str(runtime), '--gse-tests', '--gse-tests-script', './' + script, '--quiet', '--prefix', str(work)]
                    request = None
                else:
                    snapshot[script] = source
                    file = work / 'snapshot.json'; file.write_text(json.dumps(snapshot))
                    argv = ['node', str(HERE.parent/'gse-worker.cjs')]
                    request = json.dumps(dict(runtime=str(runtime), snapshot=str(file), script=script, prefix=str(work)))
                p = subprocess.run(argv, input=request, text=True, capture_output=True, cwd=work, timeout=90)
                if p.returncode or 'COUNCIL_MATCH ' + case['id'] not in p.stdout:
                    raise RuntimeError(case['id'] + '\n' + (p.stdout + p.stderr)[-6000:])
                observed = []
                for line in p.stdout.splitlines():
                    if 'COUNCIL_SAMPLE|' not in line: continue
                    cp, data = line.split('COUNCIL_SAMPLE|', 1)[1].split('|', 1)
                    observed.append(cp)
                    actual = json.loads(data)
                    for (field, wanted), got in zip(expected[cp], actual, strict=True):
                        if isinstance(wanted, dict) and 'topics' in wanted:
                            if all(topic in got for topic in wanted['topics']):
                                continue
                        if got != wanted:
                            raise ValueError(f"{case['id']}/{cp} {field}: expected {wanted!r}, got {got!r}")
                if observed != list(expected): raise ValueError(f"Incomplete checkpoints for {case['id']}")
                print(f"{case['id']}  {count} checkpoints, {checks} comparisons", flush=True)
                totals = [totals[0]+1, totals[1]+count, totals[2]+checks]
    if binary_hashes() != hashes: raise RuntimeError('Council runtime changed during replay')
    if not totals[0]: raise SystemExit('No matching Council cases')
    print(f'{totals[0]} Council cases, {totals[1]} projected checkpoints, {totals[2]} comparisons')

if __name__ == '__main__':
    main()
