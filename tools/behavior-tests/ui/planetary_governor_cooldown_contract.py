"""Guard actual original human Governorship and the shorter Council interval."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_cooldown_contract as recall
from ui import planetary_council_locations_contract as council
from ui import planetary_global_trade_vote_contract as trade


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-governor-cooldown.json'
DOCUMENT = SOURCE.parent / 'planetary-governor-cooldown.md'
ALGORITHM = 'ui.planetary_governor_cooldown.v1'
SIZE = trade.SIZE
FIXTURE = dict(trade.FIXTURE, capital_population=3, gaian_alternate_motion_technology='MilAlg')
ELECTION_STEPS = ('open-commlink', 'open-agenda', 'open-election', 'open-candidate-picker', 'highlight-deirdre',
                  'cast-deirdre', 'governor-welcome', 'acknowledge-governor')
ELECTION_MODALS = dict(zip(ELECTION_STEPS, (0, 1, 1, 2, 2, 1, 1, 0), strict=True))
ELECTION_VOTES = [1, -3, -3, -3, -3, -3, 7]
ELECTION_WEIGHTS = [3, 1, 1, 1, 1, 1, 2]
WELCOME = (
    'YOU HAVE BEEN ELECTED PLANETARY GOVERNOR! AS GOVERNOR, YOU HOLD',
    'AN EXECUTIVE VETO IN THE PLANETARY COUNCIL WHICH CAN BLOCK ALL BUT',
    'A UNANIMOUS VOTE OF THE REMAINING MEMBERS. YOU GAIN +1 ENERGY',
    'IN COMMERCE TRANSACTIONS AT EACH BASE, FROM THE INCREASED',
    'COMMERCE GLOBAL AGENCIES BRING TO YOUR BASES. YOUR PLANETARY',
    'BUREAUCRACY, THE NOMINAL WORLD GOVERNMENT, PROVIDES YOU WITH',
    'INFILTRATOR INFORMATION ON EACH OF THE OTHER FACTIONS.',
)


def expected_election(result):
    return {'governor': 1 if result else -1, 'proposal_code': 0, 'candidate_slot': 1,
            'outcome_code': int(result), 'previous_governor': -1,
            'faction_votes': [int(result), *ELECTION_VOTES[1:]], 'vote_weights': ELECTION_WEIGHTS,
            'pending': 0, 'proposal_slots': [0] * 8, 'vote_slots': [0] * 8}


def check_electorate(editor, populations):
    if populations != [1, 2, 3] or len(editor) != 9:
        raise ProtocolError('Original editor did not supply the declared population increments')
    first, final = editor[0], editor[-1]
    if (first['editor'] != {'active': False, 'used': False} or final['editor'] != {'active': False, 'used': True}
            or final['paint']['population']['population'] != 3):
        raise ProtocolError('Original Governor electorate did not return to its normal map')
    before, after = first['world'], final['world']
    if before['players'] != after['players'] or before['map'] != after['map'] or before['units'] != after['units']:
        raise ProtocolError('Original Governor electorate moved an actor or changed a player')
    if any(point['world']['turn'] != 1 for point in editor) or before['bases'][1:] != after['bases'][1:]:
        raise ProtocolError('Original Governor electorate affected a year or rival city')
    base = after['bases'][0]
    if (base['x'], base['y'], base['owner'], base['population']) != (19, 67, 1, 3):
        raise ProtocolError('Original Governor electorate altered the declared Gaian base location')


def check_election(trace):
    if [point['id'] for point in trace] != list(ELECTION_STEPS):
        raise ProtocolError('Original human Governor election route differs')
    for index, point in enumerate(trace):
        world = point['world']
        validate_state(world, point['id'])
        if (world['turn'] != 1 or world['diplomacy']['modal'] != ELECTION_MODALS[point['id']]
                or world['players'] != trace[0]['world']['players']
                or point['editor'] != {'active': False, 'used': True}
                or world['map'] != trace[0]['world']['map'] or point['map_census']['tile_count'] != 1600):
            raise ProtocolError('Original human Governor election changed the year or map')
        if index >= 2 and point['native']['election'] != expected_election(index >= 5):
            raise ProtocolError('Original human Governor election vote weights, result or office differs')
    uncast, winner = trace[2], trace[5]
    if (uncast['paint']['tally']['deirdre']['text'] != 'DEIRDRE: 0'
            or winner['paint']['tally']['deirdre']['text'] != 'DEIRDRE: 3'
            or winner['paint']['tally']['lal']['text'] != 'LAL: 2'
            or winner['paint']['outcome']['text'] != 'DEIRDRE ELECTED'
            or len(winner['paint']['seats']) != 7
            or winner['paint']['seats'][3]['id'] != 'deirdre'):
        raise ProtocolError('Original human Governor painted weighted result differs')
    for point, chosen in ((trace[3], 0), (trace[4], 1)):
        paint = point['paint']
        rows = paint['rows']
        if (paint['title']['text'] != 'ELIGIBLE CANDIDATES'
                or [row['label'] for row in rows] != ['ABSTAIN', 'DEIRDRE', 'LAL']
                or [index for index, row in enumerate(rows) if row['highlighted']] != [chosen]
                or any(not council.inside(row['glyph_bounds'], row['bounds']) for row in rows)):
            raise ProtocolError('Original human Governor three-row candidate selection differs')
    welcome = trace[6]
    controls = dip.registry(welcome['native']['popup_widgets'], 'governor-welcome')
    paint = welcome['paint']
    if (set(controls) != {'governor-welcome', 'ok'} or paint['caption']['text'] != 'PLANETARY GOVERNOR'
            or [row['text'] for row in paint['message']] != list(WELCOME)
            or paint['buttons']['ok'] != controls['ok']['viewport_bounds']
            or any(not council.inside(row['glyph_bounds'], controls['governor-welcome']['viewport_bounds'])
                   for row in paint['message'])):
        raise ProtocolError('Original human Governor welcome or its acknowledgment differs')


YEARS = tuple(range(2102, 2112))
MOTIONS = ((trade.MOTIONS[0], trade.AGENDA_EFFECTS[0]), (trade.MOTIONS[1], trade.AGENDA_EFFECTS[1]),
           ('REPEAL U.N. CHARTER', 'ATROCITY PROHIBITIONS LIFTED'))
REPEAT_NOTICE = ('THE SAME PROPOSAL CANNOT BE MADE MORE THAN ONCE IN 20 YEARS.',
                 'THIS MEASURE WAS LAST PROPOSED IN M.Y. 2101.')
POLICY_STEPS = {
    2101: ('agenda', 'selected', 'ballot', 'veto', 'return'),
    2110: ('commlink', 'agenda', 'selected', 'notice', 'return'),
    2111: ('commlink', 'agenda', 'selected', 'proposal-notice', 'return'),
}
POLICY_GROUPS = ((2101, 'trade', POLICY_STEPS[2101]), (2110, 'charter', POLICY_STEPS[2110]),
                 (2111, 'trade', POLICY_STEPS[2111]), (2111, 'charter', ('agenda', 'selected', 'ballot')))
TRACE_IDS = ELECTION_STEPS + tuple(f'{year}-{topic}-{step}' for year, topic, steps in POLICY_GROUPS for step in steps)
DISMISSALS = {
    2102: ('starvation-proceed',), 2103: ('starvation-proceed',), 2105: ('research-priorities',),
    2108: ('biogenetics', 'research-priorities', 'biogenetics-chronicle', 'biogenetics-memorial'),
}


def check_opening(world, prior):
    previous = deepcopy(prior['trace'][0]['world'])
    previous['research']['player:1']['owned_tech_ids'] = [6, 17, 61]
    if world != previous:
        raise ProtocolError('Original Governor starting world differs beyond the declared Charter prerequisite')


def expected_trade(result):
    return dict(expected_election(True), proposal_code=3, previous_governor=1, outcome_code=-int(result),
                faction_votes=[-2 if result else 0, -2, -2, -3, -2, -2, -2])


def check_calendar(calendar):
    if [entry['year'] for entry in calendar] != list(YEARS):
        raise ProtocolError('Original human Governor calendar skipped an ordinary year')
    for index, entry in enumerate(calendar):
        year = entry['year']
        if (entry['turn'] != year - 2100 or entry['paint']['mission_year']['label'] != f'MISSION YEAR {year}'
                or entry['election'] != expected_trade(True)
                or [actor['owner'] for actor in entry['actors']] != [f'player:{owner}' for owner in range(1, 8)]
                or entry['capital_population'] != (2 if index == 0 else 1)
                or entry['paint']['displayed_energy']['value'] != entry['actors'][0]['energy']
                or entry['map_census']['tile_count'] != 1600):
            raise ProtocolError(f'Original settled human Governor year differs at MY{year}')
        if [prompt['id'] for prompt in entry['prompts']] != list(DISMISSALS.get(year, ())):
            raise ProtocolError(f'Original human Governor prompt order differs at MY{year}')


def check_policy_agenda(point, selected):
    native, paint = point['native'], point['paint']
    registry = dip.registry(native['popup_widgets'], 'protocol-director')
    if (native['native_list'] != {'count': 3, 'selected': selected}
            or [row['label'] for row in paint['choices']] != [row[0] for row in MOTIONS]
            or [index for index, row in enumerate(paint['choices']) if row['highlighted']] != [selected]
            or any(not council.inside(row['bounds'], registry['agenda-list']['viewport_bounds']) for row in paint['choices'])
            or any(rect != registry[name]['viewport_bounds'] for name, rect in paint['buttons'].items())):
        raise ProtocolError('Original human Governor agenda selections or rendered controls differ')


def check_policy_ballot(point, outcome):
    native, paint = point['native'], point['paint']
    expected_buttons = {'ok'} if outcome else {'yea', 'veto', 'abstain'}
    if (set(native['buttons']) != expected_buttons or set(paint['buttons']) != expected_buttons
            or len(paint['seats']) != 7 or paint['seats'][3]['id'] != 'deirdre'
            or any(not button['subtree_visible'] or button['viewport_bounds'] != paint['buttons'][name]
                   for name, button in native['buttons'].items())):
        raise ProtocolError('Original human Governor policy ballot seats or controls differ')
    votes = point['election']['faction_votes']
    if paint['tally']['yea']['text'] != f'YEA: {votes.count(-1)}' or paint['tally']['nay']['text'] != f'NAY: {votes.count(-2)}':
        raise ProtocolError('Original human Governor displayed faction tally differs')


def validate_output(output, prior, fixture):
    if ((output['size'], output['space']) != (prior['size'], prior['space']) or fixture != FIXTURE
            or [point['id'] for point in output['trace']] != list(TRACE_IDS)):
        raise ProtocolError('Original human Governor fixture or trace differs')
    check_opening(output['pre_editor'], prior)
    check_electorate(output['setup'], output['population_increments'])
    trace = output['trace']
    check_election(trace[:len(ELECTION_STEPS)])
    check_calendar(output['calendar'])
    points = {point['id']: point for point in trace}
    for year, topic, steps in POLICY_GROUPS:
        prefix = f'{year}-{topic}'
        for stage in steps:
            point = points[f'{prefix}-{stage}']
            validate_state(point['world'], point['id'])
            if (point['world']['turn'] != year - 2100 or point['election']['governor'] != 1
                    or point['world']['players'] != trace[0]['world']['players']
                    or point['council_window']['subtree_visible'] is not (stage in ('ballot', 'veto'))
                    or point['world']['diplomacy']['modal'] != int(stage not in ('commlink', 'return'))):
                raise ProtocolError('Original human Governor policy changed office, turn or expected board')
            if stage in ('agenda', 'selected'):
                check_policy_agenda(point, (1 if topic == 'trade' else 2) if stage == 'selected' else 0)
            if stage in ('ballot', 'veto'):
                check_policy_ballot(point, stage == 'veto')
    for name, result in (('2101-trade-ballot', False), ('2101-trade-veto', True), ('2101-trade-return', True)):
        if points[name]['election'] != expected_trade(result):
            raise ProtocolError('Original first human Governor Trade vote differs')
    veto = points['2101-trade-veto']['paint']
    if (veto['outcome']['text'] != 'MEASURE FAILS' or veto['seats'][3]['choice']['text'] != 'NAY'
            or veto['tally']['nay']['text'] != 'NAY: 6'):
        raise ProtocolError('Original failed Trade result did not retain the human Nay')
    for prefix in ('2110-charter', '2111-trade'):
        for step in POLICY_STEPS[int(prefix[:4])]:
            if points[f'{prefix}-{step}']['election'] != expected_trade(True):
                raise ProtocolError('Original human Governor refusal prematurely replaced the failed Trade tally')
    recall.check_notice(points['2110-charter-notice'])
    old = points['2111-trade-proposal-notice']
    if ([line['text'] for line in old['paint']['message']] != list(REPEAT_NOTICE)
            or old['paint']['buttons']['ok'] != old['native']['popup_widgets'][1]['viewport_bounds']):
        raise ProtocolError('Original separate proposal cooldown notice differs')
    for prefix in ('2110-charter', '2111-trade'):
        if points[f'{prefix}-return']['world'] != points[f'{prefix}-commlink']['world']:
            raise ProtocolError('Original human Governor refusal did not restore the same-year world')
    fresh = points['2111-charter-ballot']
    final_election = dict(expected_trade(False), proposal_code=8, faction_votes=[0, -1, -3, -2, -1, -1, -2],
                          vote_weights=[1, 1, 1, 1, 1, 1, 2])
    if (fresh['election'] != final_election or fresh['paint']['motion']['text'] != MOTIONS[2][0]
            or fresh['paint']['tally']['yea']['text'] != 'YEA: 3' or fresh['paint']['tally']['nay']['text'] != 'NAY: 2'):
        raise ProtocolError('Original uncalled Charter ballot did not open at the ten-year boundary')
