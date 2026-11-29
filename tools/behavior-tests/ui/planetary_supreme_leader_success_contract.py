"""Guard the original Council pass and diplomatic victory after Scenario Editor growth."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from ui import hive_diplomacy_locations_contract as dip
from ui import planetary_council_locations_contract as council
from ui import planetary_supreme_leader_vote_contract as vote, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-supreme-leader-success.json'
DOCUMENT = SOURCE.parent / 'planetary-supreme-leader-success.md'
PRIOR = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-supreme-leader-vote.json'
PRIOR_CASE = 'original-council-supreme-leader-yea-fails'
ALGORITHM = 'ui.planetary_supreme_leader_success.v1'
SIZE = vote.SIZE
POPULATION = 22
FIXTURE = dict(vote.FIXTURE, capital_population=POPULATION)
STEPS = ('initial', 'editor-warning', 'editor-consent', 'editor-enabled', 'base-before-growth',
         'population-menu', 'grown-base', 'map-before-editor-off', 'editor-off', 'open-commlink', 'open-agenda',
         'highlight-supreme-leader', 'open-ballot', 'cast-yea', 'victory-notice', 'victory-chronicle', 'memorial')
MODALS = dict(zip(STEPS, (0, 1, 1, 0, 0, 1, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1), strict=True))
SUCCESS = 'VICTORY: DEIRDRE!!!'
VICTORY_LINE = 'ALL FACTIONS UNITE BEHIND YOU AS SUPREME LEADER! PLANET IS YOURS!'
CHRONICLE_TOPICS = ('2101', 'DEIRDRE UNIFIES ALL OF PLANET', 'GAIAN BANNER')
WEIGHTS = [POPULATION, *vote.WEIGHTS[1:]]


def check_populations(point, expected):
    badge = point['paint']['population']
    if (badge['population'] != expected or badge['digit']['label'] != str(expected)
            or not council.inside(badge['digit']['bounds'], badge['bounds'])):
        raise ProtocolError('Original edited capital population paint differs')


def check_council(points, prior):
    for index, phase in enumerate(('open-agenda', 'highlight-supreme-leader')):
        vote.check_motion(points[phase], index)
        if points[phase]['paint'] != prior['trace'][index + 2]['paint']:
            raise ProtocolError('Original winning case changed the independently measured agenda')
    for result, phase in enumerate(('open-ballot', 'cast-yea')):
        point = points[phase]
        paint, native = point['paint'], point['native']
        expected = vote.expected_election(bool(result))
        expected['vote_weights'] = WEIGHTS
        if result:
            expected['outcome_code'] = 1
        if native['election'] != expected or not native['council_window']['subtree_visible']:
            raise ProtocolError('Original winning native votes, weights or outcome differ')
        previous = prior['trace'][4 + result]
        if (native['buttons'] != previous['native']['buttons'] or native['focused_button'] is not None
                or paint['buttons'] != previous['paint']['buttons']
                or native['council_window'] != previous['native']['council_window']
                or paint['seats'][1:] != previous['paint']['seats'][1:]):
            raise ProtocolError('Original winning native control or rival-seat geometry differs')
        if (paint['tally']['yea']['text'] != f'YEA: {POPULATION if result else 0}'
                or paint['tally']['nay']['text'] != 'NAY: 7'
                or paint['seats'][0]['weight'] != POPULATION or paint['seats'][0]['id'] != 'deirdre'
                or paint['motion']['text'] != vote.MOTIONS[1] or paint['candidate']['text'] != 'VICTORY: DEIRDRE'
                or any(not council.inside(bounds, paint['seats'][0]['bounds'])
                       for bounds in (paint['seats'][0]['portrait'], paint['seats'][0]['emblem'],
                                      paint['seats'][0]['weight_glyphs']))):
            raise ProtocolError('Original winning painted tally or candidate differs')
        outcome = paint['outcome']
        if result:
            if (outcome['text'] != SUCCESS or not council.inside(outcome['glyph_bounds'], outcome['frame'])
                    or paint['seats'][0]['choice']['label'] != 'YEA'):
                raise ProtocolError('Original winning acknowledgement or painted Yea differs')
        elif outcome is not None or paint['seats'][0]['choice'] is not None:
            raise ProtocolError('Original Supreme Leader result appeared before the vote')


def check_victory(points):
    notice = points['victory-notice']
    paint = notice['paint']
    if (paint['caption']['text'] != 'DIPLOMATIC VICTORY!' or paint['message']['text'] != VICTORY_LINE
            or paint['congratulations']['text'] != 'CONGRATULATIONS!'):
        raise ProtocolError('Original Diplomatic Victory notice text differs')
    windows = dip.registry(notice['native']['popup_widgets'], 'victory-dialog')
    if (not windows['victory-dialog']['subtree_visible'] or paint['ok'] != windows['ok']['viewport_bounds']
            or any(not council.inside(frame, windows['victory-dialog']['viewport_bounds'])
                   for frame in paint['frames'].values())):
        raise ProtocolError('Original Diplomatic Victory native and painted bounds differ')
    council.check_contact_paint({'commlink_widgets': notice['native']['commlink_widgets'],
                                 'commlink_paint': paint['commlink']}, council.CONTACTS)
    cast = points['cast-yea']['native']
    for phase in ('victory-notice', 'victory-chronicle', 'memorial'):
        native = points[phase]['native']
        if (native['election'] != cast['election'] or native['council_window']['subtree_visible']
                or native['council_window']['viewport_bounds'] != cast['council_window']['viewport_bounds']):
            raise ProtocolError('Original successful tally changed during victory continuation')
    for phase, kind, label in (('victory-chronicle', 'victory-chronicle', 'BACK'), ('memorial', 'memorial', 'CLOSE')):
        paint = points[phase]['paint']
        if (paint['screen'] != kind or paint['button']['text'] != label
                or not council.inside(paint['emblem']) or not council.inside(paint['button']['bounds'])):
            raise ProtocolError('Original Gaian memorial or navigation geometry differs')
    chronicle = points['victory-chronicle']['paint']['chronicle']
    if chronicle['topics'] != list(CHRONICLE_TOPICS) or not council.inside(chronicle['glyph_bounds']):
        raise ProtocolError('Original Gaian victory chronology differs')


def validate_output(output, prior, fixture):
    trace = output['trace']
    if ((output['space'], output['size']) != (spatial.VIEWPORT_SPACE, SIZE) or fixture != FIXTURE
            or [row['id'] for row in trace] != list(STEPS)
            or output['population_increments'] != list(range(1, POPULATION + 1))
            or output['shared_initial'] != prior['trace'][0]['world']):
        raise ProtocolError('Original winning Council fixture or checkpoint chronology differs')
    points = {row['id']: row for row in trace}
    initial = points['initial']
    if ([row['id'] for row in initial['world']['players']] != list(range(1, 8))
            or initial['world']['bases'][0]['population'] != 1 or initial['world']['turn'] != 1
            or (initial['world']['bases'][0]['x'], initial['world']['bases'][0]['y']) != (19, 67)):
        raise ProtocolError('Original winning fixture changed its starting actors or capital')

    for index, point in enumerate(trace):
        phase = point['id']
        expected_editor = {'active': 3 <= index <= 7, 'used': index >= 3}
        expected_world = deepcopy(initial['world'])
        if index >= 6:
            expected_world['bases'][0].update(population=POPULATION, specialists=POPULATION,
                                             raw_nutrients=-1, doctor_codes=None)
        expected_diplomacy = deepcopy(initial['diplomacy'])
        if index >= 12:
            for source in range(2, 8):
                for peer in range(2, 8):
                    if source != peer:
                        expected_diplomacy['relationships'][f'player:{source}']['status'][peer] = 8
        expected_diplomacy['modal'] = MODALS[phase]
        if point['world'] != expected_world or point['diplomacy'] != expected_diplomacy:
            raise ProtocolError(f'Original winning all-player world or relationship changed at {phase}')
        if point['editor'] != expected_editor:
            raise ProtocolError(f'Original Scenario Editor state differs at {phase}')

    for index, phase in enumerate(('editor-warning', 'editor-consent')):
        warning = points[phase]['paint']
        if (warning['caption']['text'] != 'SCENARIO EDITOR'
                or [row['text'] for row in warning['choices']] != ['NO', 'YES']
                or [row['highlighted'] for row in warning['choices']] != [index == 0, index == 1]):
            raise ProtocolError('Original Scenario Editor consent presentation differs')
    check_populations(points['base-before-growth'], 1)
    check_populations(points['grown-base'], POPULATION)
    check_populations(points['editor-off'], POPULATION)
    increase = points['population-menu']['paint']['menu']
    if (increase['increase']['text'] != 'INCREASE BASE POPULATION'
            or not council.inside(increase['increase']['bounds'], increase['bounds'])):
        raise ProtocolError('Original Increase Base Population control differs')
    opened = points['open-commlink']
    council.check_contact_paint({'commlink_widgets': opened['native']['commlink_widgets'],
                                 'commlink_paint': opened['paint']['commlink']}, council.CONTACTS)
    for phase in ('open-commlink', 'victory-notice'):
        if points[phase]['paint']['commlink']['votes_text'] != f'VOTES: {POPULATION}':
            raise ProtocolError('Original Commlink displayed a different vote weight')
    check_council(points, prior)
    check_victory(points)
