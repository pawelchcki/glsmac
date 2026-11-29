"""Guard original U.N. Charter repeal and the subsequent council agenda."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_locations_contract as council
from ui import planetary_global_trade_vote_contract as trade


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-charter-vote.json'
DOCUMENT = SOURCE.parent / 'planetary-charter-vote.md'
PRIOR = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-global-trade-vote.json'
ALGORITHM = 'ui.planetary_charter_vote.v1'
SIZE = trade.SIZE
STEPS = trade.STEPS[:3] + ('highlight-repeal-charter',) + trade.STEPS[4:] + ('reopen-reinstatement-agenda',)
MODALS = trade.MODALS + (1,)
FIXTURE = dict(trade.FIXTURE, gaian_added_technology='MilAlg')
GOVERNOR = (trade.MOTIONS[0], trade.AGENDA_EFFECTS[0])
REPEAL = ('REPEAL U.N. CHARTER', 'ATROCITY PROHIBITIONS LIFTED')
REINSTATE = ('REINSTATE U.N. CHARTER', 'ATROCITY PROHIBITIONS RETURN')
TITLES = trade.TITLES
RIVAL_CHOICES = ('YEA', 'NAY', 'NAY', 'YEA', 'YEA', 'NAY')
PAINTED_OUTCOME = 'MEASURE PASSES'
OUTCOME_INK = (0, 255, 0)


def election_state(result):
    state = trade.election_state(result)
    state.update(proposal_code=8, outcome_code=int(result), faction_votes=[-1 if result else 0, -1, -2, -2, -1, -1, -2])
    return state


def check_agenda(point, earlier, selected, expected):
    native, paint = point['native'], point['paint']
    if any(native[key] != earlier['native'][key] for key in ('popup_widgets', 'native_list')):
        raise ProtocolError('Original Charter agenda native controls differ')
    widgets = dip.registry(native['popup_widgets'], 'protocol-director')
    if any(paint[key] != earlier['paint'][key] for key in ('caption', 'frames', 'buttons')):
        raise ProtocolError('Original Charter agenda panels or controls differ')
    first, motion = paint['choices']
    if (first != earlier['paint']['choices'][0] or motion['index'] != 1 or motion['highlighted'] != selected
            or (motion['label'], motion['effect_fragment']) != expected
            or motion['bounds'] != earlier['paint']['choices'][1]['bounds']
            or not council.inside(motion['bounds'], widgets['agenda-list']['viewport_bounds'])
            or any(not council.inside(motion[key], motion['bounds']) for key in ('glyph_bounds', 'effect_glyph_bounds'))):
        raise ProtocolError('Original Charter motion, effect or highlighted row differs')


def check_ballot(point, earlier, result):
    native, paint = point['native'], point['paint']
    if native != dict(earlier['native'], election=election_state(result)):
        raise ProtocolError('Original Charter native tally, outcome or ballot controls differ')
    if (any(paint[key] != earlier['paint'][key] for key in ('proposal', 'buttons'))
            or (paint['motion']['text'], paint['description']['text']) != REPEAL
            or paint['tally']['yea']['text'] != f'YEA: {3 + int(result)}' or paint['tally']['nay']['text'] != 'NAY: 3'):
        raise ProtocolError('Original Charter painted motion or tally differs')
    votes = native['election']['faction_votes']
    choices = ('YEA' if result else None, *RIVAL_CHOICES)
    weights = native['election']['vote_weights']
    if ((votes.count(-1), votes.count(-2)) != (3 + int(result), 3)
            or sum(weight for weight, choice in zip(weights, votes, strict=True) if choice == -2) != 4):
        raise ProtocolError('Original Charter expected faction counts or native weights differ')
    for seat, prior_seat, choice in zip(paint['seats'], earlier['paint']['seats'], choices, strict=True):
        if {key: value for key, value in seat.items() if key != 'choice'} != {
            key: value for key, value in prior_seat.items() if key != 'choice'
        }:
            raise ProtocolError('Original Charter seat painting differs')
        mark = seat['choice']
        if ((mark['label'] if mark else None) != choice
                or mark and (not council.inside(mark['bounds'], seat['bounds'])
                             or not council.inside(mark['glyph_bounds'], mark['bounds']))):
            raise ProtocolError('Original Charter faction vote mark differs')
    notice = paint['outcome']
    if result:
        if (notice is None or notice['text'] != PAINTED_OUTCOME or notice['frame'] != earlier['paint']['outcome']['frame']
                or not council.inside(notice['glyph_bounds'], notice['frame'])):
            raise ProtocolError('Original Charter passage notice differs')
    elif notice is not None:
        raise ProtocolError('Original Charter passage appeared before the human vote')


def validate_output(output, prior, fixture):
    trace = output['trace']
    if (fixture != FIXTURE or (output['space'], output['size']) != (prior['space'], prior['size'])
            or [point['id'] for point in trace] != list(STEPS)):
        raise ProtocolError('Original Charter fixture or checkpoints differ')
    earlier = prior['trace']
    for index, (point, modal) in enumerate(zip(trace, MODALS, strict=True)):
        reference = earlier[min(index, 6)]
        expected = deepcopy(reference['world'])
        expected['research']['player:1']['owned_tech_ids'] = [6, 17]
        expected['diplomacy']['modal'] = modal
        validate_state(point['world'], point['id'])
        if point['world'] != expected or point['map_census'] != reference['map_census']:
            raise ProtocolError(f"Original Charter changed an all-player field or the map at {point['id']}")
        if point['setup_rules_word'] != 6670:
            raise ProtocolError(f"Original Charter changed the observed setup rules word at {point['id']}")
    for index in (0, 1, 6):
        reference = earlier[index]
        native = reference['native'] if index < 6 else dict(reference['native'], election=election_state(True))
        if trace[index]['native'] != native or trace[index]['paint'] != reference['paint']:
            raise ProtocolError('Original Charter changed the expected native map or Commlink return')
    for index in (2, 3):
        check_agenda(trace[index], earlier[index], index == 3, REPEAL)
        if trace[index]['native'] != earlier[index]['native']:
            raise ProtocolError('Original Charter initial agenda differs from the frozen native Council')
    check_ballot(trace[4], earlier[4], False)
    check_ballot(trace[5], earlier[5], True)
    follow = trace[7]
    check_agenda(follow, earlier[2], False, REINSTATE)
    if any(follow['native'][key] != trace[6]['native'][key] for key in ('election', 'council_window')):
        raise ProtocolError('Original Charter follow-up agenda changed the passed tally or board visibility')
