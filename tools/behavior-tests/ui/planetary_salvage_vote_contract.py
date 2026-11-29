"""Guard the original Salvage Unity Fusion Core passage and credit award."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_locations_contract as council
from ui import planetary_global_trade_vote_contract as trade


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-salvage-vote.json'
DOCUMENT = SOURCE.parent / 'planetary-salvage-vote.md'
PRIOR = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-global-trade-vote.json'
PRIOR_CASE = 'original-council-global-trade-pact-yea-fails'
ALGORITHM = 'ui.planetary_salvage_vote.v1'
SIZE = trade.SIZE
STEPS = trade.STEPS[:3] + ('highlight-salvage',) + trade.STEPS[4:]
MODALS = trade.MODALS
FIXTURE = dict(trade.FIXTURE, gaian_added_technology='Orbital')
MOTIONS = (trade.MOTIONS[0], 'SALVAGE UNITY FUSION CORE')
AGENDA_EFFECTS = (trade.AGENDA_EFFECTS[0], '+500 ENERGY CREDITS')
EFFECT = '+500 ENERGY CREDITS EVERY FACTION'
RIVAL_CHOICES = ('YEA', 'YEA', 'ABSTAIN', 'YEA', 'YEA', 'YEA')
TITLES = trade.TITLES
AWARD = 500


def election_state(result):
    state = trade.election_state(result)
    state.update(proposal_code=2, outcome_code=int(result), faction_votes=[-1 if result else 0, -1, -1, -3, -1, -1, -1])
    return state


def check_agenda(point, previous, selected):
    native, paint = point['native'], point['paint']
    if native != previous['native']:
        raise ProtocolError('Original salvage agenda native controls differ from prior Council')
    nodes = dip.registry(native['popup_widgets'], 'protocol-director')
    earlier = previous['paint']
    if (paint['caption'] != earlier['caption'] or paint['frames'] != earlier['frames']
            or paint['buttons'] != earlier['buttons'] or paint['choices'][0] != earlier['choices'][0]):
        raise ProtocolError('Original salvage agenda frames or Governor row differ')
    row = paint['choices'][1]
    if (row['label'] != MOTIONS[1] or row['effect_fragment'] != AGENDA_EFFECTS[1]
            or row['index'] != 1 or row['highlighted'] != selected
            or row['bounds'] != earlier['choices'][1]['bounds']
            or not council.inside(row['bounds'], nodes['agenda-list']['viewport_bounds'])
            or any(not council.inside(rect, row['bounds']) for rect in (row['glyph_bounds'], row['effect_glyph_bounds']))):
        raise ProtocolError('Original salvage motion row or effect differs')


def check_board(point, previous, result):
    native, paint = point['native'], point['paint']
    expected = dict(previous['native'], election=election_state(result))
    if native != expected:
        raise ProtocolError('Original salvage tally or its native controls differ')
    old_paint = previous['paint']
    if (paint['proposal'] != old_paint['proposal'] or paint['motion']['text'] != MOTIONS[1]
            or paint['description']['text'] != EFFECT or paint['buttons'] != old_paint['buttons']
            or paint['tally']['yea']['text'] != f'YEA: {5 + int(result)}' or paint['tally']['nay']['text'] != 'NAY: 0'):
        raise ProtocolError('Original salvage painted agenda, tally or controls differ')
    for seat, old, choice in zip(paint['seats'], old_paint['seats'], ('YEA' if result else None, *RIVAL_CHOICES), strict=True):
        if ({key: value for key, value in seat.items() if key != 'choice'}
                != {key: value for key, value in old.items() if key != 'choice'}):
            raise ProtocolError('Original salvage seat painting differs')
        marker = seat['choice']
        if choice is None:
            if marker is not None:
                raise ProtocolError('Original salvage shows a vote before the human casts')
        elif (marker is None or marker['label'] != choice or not council.inside(marker['bounds'], seat['bounds'])
              or not council.inside(marker['glyph_bounds'], marker['bounds'])):
            raise ProtocolError('Original salvage seat vote or its bounds differ')
    notice = paint['outcome']
    if result:
        if (notice is None or notice['text'] != 'MEASURE PASSES' or notice['frame'] != old_paint['outcome']['frame']
                or not council.inside(notice['glyph_bounds'], notice['frame'])):
            raise ProtocolError('Original salvage passage notice differs')
    elif notice is not None:
        raise ProtocolError('Original salvage notice appears before a vote')


def validate_output(output, prior, fixture):
    trace = output['trace']
    if (fixture != FIXTURE or (output['space'], output['size']) != (prior['space'], prior['size'])
            or [point['id'] for point in trace] != list(STEPS)):
        raise ProtocolError('Original salvage fixture or checkpoints differ')
    for index, (point, previous) in enumerate(zip(trace, prior['trace'], strict=True)):
        expected = deepcopy(previous['world'])
        expected['research']['player:1']['owned_tech_ids'] = [6, 77]
        if index == 6:
            for row in expected['diplomacy']['relationships'].values():
                row['energy'] += AWARD
        validate_state(point['world'], point['id'])
        if point['world'] != expected:
            raise ProtocolError(f"Original salvage award or all-player state differs at {point['id']}")
        if point['map_census'] != previous['map_census']:
            raise ProtocolError(f"Original salvage map or visibility differs at {point['id']}")
        if index in (0, 1, 6):
            painted = point['paint']
            energy = painted['energy']
            target = 511 if index == 6 else 11
            if (energy['text'] != f'ENERGY: {target}'
                    or not council.inside(energy['glyph_bounds'], [785, 740, 885, 756])
                    or {key: value for key, value in painted.items() if key != 'energy'} != previous['paint']):
                raise ProtocolError(f"Original salvage displayed Gaian treasury or map controls differ at {point['id']}")
    for index in (2, 3):
        check_agenda(trace[index], prior['trace'][index], index == 3)
    check_board(trace[4], prior['trace'][4], False)
    check_board(trace[5], prior['trace'][5], True)
    returned = trace[-1]['native']
    reference_return = dict(prior['trace'][-1]['native'], election=election_state(True))
    if any(trace[index]['native'] != prior['trace'][index]['native'] for index in (0, 1)) or returned != reference_return:
        raise ProtocolError('Original salvage map closure did not retain the tally and expected native Commlink')
