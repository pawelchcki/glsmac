"""Guard the original same-year Council recall and notice acknowledgment."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from state_trace.schema import validate_state
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_locations_contract as council
from ui import planetary_global_trade_vote_contract as trade


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-council-cooldown.json'
DOCUMENT = SOURCE.parent / 'planetary-council-cooldown.md'
PRIOR = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-global-trade-vote.json'
PRIOR_CASE = 'original-council-global-trade-pact-yea-fails'
ALGORITHM = 'ui.planetary_council_cooldown.v1'
ADDITIONAL_STEPS = ('reopen-agenda', 'highlight-repeated-trade-pact', 'select-blocked-trade-pact', 'close-cooldown-notice')
STEPS = trade.STEPS + ADDITIONAL_STEPS
NOTICE = (
    'EXCEPT FOR ELECTIONS, YOU CANNOT CALL A COUNCIL MORE THAN ONCE IN',
    '20 YEARS (10 IF YOU ARE PLANETARY GOVERNOR). YOU LAST CALLED A',
    'COUNCIL IN M.Y. 2101.',
)


def check_notice(point):
    native, paint = point['native'], point['paint']
    widgets = dip.registry(native['popup_widgets'], 'protocol-director')
    if (set(widgets) != {'protocol-director', 'ok'} or native['native_list'] is not None
            or not all(row['subtree_visible'] for row in widgets.values())
            or widgets['ok']['parent'] != 'protocol-director' or widgets['ok']['registry_index'] != 0
            or paint['caption']['text'] != 'PROTOCOL DIRECTOR' or paint['choices'] != []
            or set(paint['frames']) != {'caption', 'emblem', 'message'}
            or set(paint['buttons']) != {'ok'} or paint['buttons']['ok'] != widgets['ok']['viewport_bounds']):
        raise ProtocolError('Original Council notice native or painted controls differ')
    bounds = widgets['protocol-director']['viewport_bounds']
    if (any(not council.inside(rect, bounds) for rect in (*paint['frames'].values(), paint['buttons']['ok']))
            or not council.inside(paint['caption']['glyph_bounds'], paint['frames']['caption'])
            or [line['text'] for line in paint['message']] != list(NOTICE)
            or any(not council.inside(line['glyph_bounds'], paint['frames']['message']) for line in paint['message'])
            or any(first['glyph_bounds'][3] > second['glyph_bounds'][1]
                   for first, second in zip(paint['message'], paint['message'][1:]))):
        raise ProtocolError('Original Council cooldown notice wording or geometry differs')


def validate_output(output, prior, fixture):
    trace = output['trace']
    if (fixture != trade.FIXTURE or (output['space'], output['size']) != (prior['space'], prior['size'])
            or [point['id'] for point in trace] != list(STEPS)):
        raise ProtocolError('Original Council cooldown fixture or checkpoints differ')
    prefix = len(trade.STEPS)
    if trace[:prefix] != prior['trace']:
        raise ProtocolError('Original Council cooldown does not reproduce the frozen failed Trade Pact')
    returned = prior['trace'][-1]
    reopen, selected, notice, closed = trace[prefix:]
    for point in (reopen, selected, notice, closed):
        expected = deepcopy(returned['world'])
        expected['diplomacy']['modal'] = int(point is not closed)
        validate_state(point['world'], point['id'])
        if point['world'] != expected or point['map_census'] != returned['map_census']:
            raise ProtocolError(f"Original Council cooldown changed an all-player field or map at {point['id']}")
        if any(point['native'][key] != returned['native'][key] for key in ('election', 'council_window')):
            raise ProtocolError(f"Original Council cooldown changed the failed tally or board at {point['id']}")
    for point, index in ((reopen, 0), (selected, 1)):
        earlier = prior['trace'][2 + index]
        trade.check_agenda(point, index)
        if (point['paint'] != earlier['paint'] or any(point['native'][field] != earlier['native'][field]
                                                     for field in ('native_list', 'popup_widgets'))):
            raise ProtocolError('Original Council reopened agenda differs from its first motion selection')
    check_notice(notice)
    if closed['paint'] != returned['paint'] or closed['native'] != returned['native']:
        raise ProtocolError('Original Council cooldown OK did not restore the Commlink and native focus')
