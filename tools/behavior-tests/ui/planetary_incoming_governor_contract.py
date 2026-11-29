"""Guard the original AI Governor call and continuation of the interrupted turn."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_locations_contract as council
from ui import planetary_global_trade_vote_contract as trade
from ui import planetary_governor_vote_contract as governor


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-incoming-governor.json'
DOCUMENT = SOURCE.parent / 'planetary-incoming-governor.md'
ALGORITHM = 'ui.planetary_incoming_governor.v1'
SIZE = trade.SIZE
STEPS = ('close-commlink', 'hold-scout', 'turn-complete-yang-call', 'acknowledge-call',
         'open-candidate-picker', 'select-deirdre', 'cast-deirdre-vote', 'acknowledge-election')
TURNS = (1, 1, 1, 1, 1, 1, 1, 2)
MODALS = (0, 0, 1, 1, 2, 2, 1, 0)
NOTICE = ('CHAIRMAN YANG CONVENES THE PLANETARY COUNCIL!', 'AGENDA:', 'ELECT PLANETARY GOVERNOR')


def check_notice(point):
    paint, native = point['paint'], point['native']
    widgets = dip.registry(native['popup_widgets'], 'protocol-director')
    if (set(widgets) != {'protocol-director', 'ok'} or native['native_list'] is not None
            or not all(row['subtree_visible'] for row in widgets.values())
            or paint['caption']['text'] != 'PROTOCOL DIRECTOR'
            or [line['text'] for line in paint['message']] != list(NOTICE)
            or paint['mission_year']['label'] != 'MISSION YEAR 2101'
            or widgets['ok']['viewport_bounds'] != paint['ok']):
        raise ProtocolError('Original Yang Governor notice or acknowledgment differs')
    root = widgets['protocol-director']['viewport_bounds']
    if (any(not council.inside(area, root) for area in (*paint['frames'].values(), paint['ok']))
            or any(not council.inside(line['glyph_bounds'], paint['frames']['message']) for line in paint['message'])):
        raise ProtocolError('Original Yang Governor notice locations differ')


def check_turns(trace):
    opening, held, call = trace[:3]
    expected = deepcopy(opening['world'])
    scout, = (unit for unit in expected['units'] if unit['owner'] == 'player:1')
    if scout['order_code'] != 0:
        raise ProtocolError('Original incoming Governor route lacks the ready Scout')
    scout['order_code'] = 2
    if held['world'] != expected:
        raise ProtocolError('Original incoming Governor Hold changed additional world fields')
    hive, = (city for city in expected['bases'] if city['owner'] == 'player:2')
    if (hive['project'], hive['resources']['minerals']) != ({'id': 2, 'name': 'scout-patrol'}, 5):
        raise ProtocolError('Original Hive pre-election production differs')
    hive['project'] = {'id': 0, 'name': 'colony-pod'}
    hive['resources']['minerals'] = 6
    expected['diplomacy'].update(modal=1, peer_slot=2)
    expected['diplomacy']['relationships']['player:2']['friction'][1] = 6
    if call['world'] != expected:
        raise ProtocolError('Original Hive world at the mid-turn election differs')
    for point, modal in zip(trace[3:7], MODALS[3:7], strict=True):
        expected['diplomacy']['modal'] = modal
        if point['world'] != expected:
            raise ProtocolError('Original world changed during the open election')
    end = trace[-1]
    if (end['paint']['mission_year']['label'] != 'MISSION YEAR 2102'
            or end['paint']['displayed_energy']['value'] != 12
            or end['world']['diplomacy']['relationships']['player:1']['energy'] != 12):
        raise ProtocolError('Original Governor result OK did not resume the ordinary turn')


def validate_output(output, prior, fixture):
    trace = output['trace']
    if (fixture != trade.FIXTURE or (output['space'], output['size']) != (prior['space'], prior['size'])
            or [point['id'] for point in trace] != list(STEPS)
            or output['shared_prefix'] != [{'id': point['id'], 'sha256': council.stamp(point)} for point in prior['trace']]):
        raise ProtocolError('Original incoming Governor fixture, checkpoints or frozen prefix differ')
    majority = governor.election_state(True)
    uncast = dict(governor.election_state(False), candidate_slot=2)
    old = prior['trace'][-1]['native']['election']
    expected_votes = (old, old, old, uncast, uncast, uncast, majority, majority)
    for index, (point, turn, modal, election) in enumerate(zip(trace, TURNS, MODALS, expected_votes, strict=True)):
        world = point['world']
        validate_state(world, point['id'])
        if (world['turn'] != turn or world['diplomacy']['modal'] != modal
                or world['diplomacy']['commlink'] or world['diplomacy']['session']
                or world['players'] != trace[0]['world']['players']
                or list(world['diplomacy']['relationships']) != [f'player:{i}' for i in range(1, 8)]
                or point['map_census']['tile_count'] != 1600
                or len(point['map_census']['visible_tile_count_by_player']) != 7):
            raise ProtocolError(f"Original incoming Governor world or turn checkpoint differs at {point['id']}")
        native = point['native']
        if native['election'] != election or native['council_window']['subtree_visible'] is not (3 <= index <= 6):
            raise ProtocolError(f"Original incoming Governor native tally or board differs at {point['id']}")
    check_notice(trace[2])
    board = trace[3]['paint']
    if ([row['id'] for row in board['seats']] != list(council.LEADERS)
            or [row['votes'] for row in board['seats']] != governor.WEIGHTS
            or board['proposal'] != NOTICE[-1]):
        raise ProtocolError('Original incoming Governor painted seats, weights or proposal differ')
    governor.check_picker(trace[4]['paint'], 0)
    governor.check_picker(trace[5]['paint'], 1)
    if trace[6]['paint']['outcome']['text'] != 'LAL ELECTED':
        raise ProtocolError('Original incoming Governor painted outcome differs')
    for point, key in ((trace[3], 'vote'), (trace[6], 'ok')):
        node = point['native']['buttons'][key]
        if (node['parent'] != 'lower-hud' or not node['subtree_visible'] or node['viewport_bounds'] != point['paint'][key]):
            raise ProtocolError('Original incoming Governor paint and native action differ')
    check_turns(trace)
