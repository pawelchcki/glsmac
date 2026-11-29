"""Guard adjacent original Supreme Leader failure and passage at 17 and 18 votes."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from ui import planetary_council_locations_contract as council
from ui import planetary_supreme_leader_success_contract as success
from ui import planetary_supreme_leader_vote_contract as vote


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-supreme-leader-boundary.json'
DOCUMENT = SOURCE.parent / 'planetary-supreme-leader-boundary.md'
PRIOR = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-supreme-leader-below-threshold.json'
PRIOR_CASE = 'original-council-supreme-leader-20-to-7-victory'
ALGORITHM = 'ui.planetary_supreme_leader_boundary.v1'
SIZE = success.SIZE
FAILURE = vote.FAILURE
TALLY_PHASES = {'open-ballot', 'cast-yea', 'victory-notice', 'victory-chronicle', 'memorial'}


def check_paint(point, old, population):
    phase = point['id']
    paint = deepcopy(point['paint'])
    expected = deepcopy(old['paint'])
    if phase == 'cast-yea' and population == 17:
        refusal = paint.pop('outcome')
        if (refusal['text'] != FAILURE or refusal['frame'] != expected.pop('outcome')['frame']
                or not council.inside(refusal['glyph_bounds'], refusal['frame'])):
            raise ProtocolError('Original 17-vote failure notice differs')
    if 'population' in paint:
        value = population if phase in ('grown-base', 'editor-off', 'open-commlink') else 1
        success.check_populations(point, value)
        if value == population:
            expected['population']['population'] = population
            expected['population']['digit']['label'] = str(population)
            paint['population']['digit'].pop('bounds')
            expected['population']['digit'].pop('bounds')
    if 'commlink' in paint:
        if not council.inside(paint['commlink']['votes_glyphs'], [886, 357, 1024, 513]):
            raise ProtocolError('Original boundary vote glyphs fall outside the Commlink')
        expected['commlink']['votes_text'] = f'VOTES: {population}'
        paint['commlink'].pop('votes_glyphs')
        expected['commlink'].pop('votes_glyphs')
    if phase in ('open-ballot', 'cast-yea'):
        gaian, old_gaian = paint['seats'][0], expected['seats'][0]
        if not council.inside(gaian['weight_glyphs'], gaian['bounds']):
            raise ProtocolError('Original boundary vote weight falls outside the Gaian seat')
        old_gaian['weight'] = population
        gaian.pop('weight_glyphs')
        old_gaian.pop('weight_glyphs')
        if phase == 'cast-yea':
            yea, old_yea = paint['tally']['yea'], expected['tally']['yea']
            if not council.inside(yea['glyph_bounds'], [265, 636, 325, 653]):
                raise ProtocolError('Original boundary Yea count falls outside its panel')
            old_yea['text'] = f'YEA: {population}'
            yea.pop('glyph_bounds')
            old_yea.pop('glyph_bounds')
    if paint != expected:
        raise ProtocolError(f'Original measured boundary paint differs at {phase}')


def check_failure_return(trace, failure_reference):
    cast, close = trace[-2:]
    old = deepcopy(failure_reference['trace'][-1]['native'])
    old['election']['vote_weights'][0] = 17
    if (close['native'] != old or close['native']['election'] != cast['native']['election']
            or close['world'] != cast['world'] or close['editor'] != cast['editor']
            or close['diplomacy'] != dict(cast['diplomacy'], modal=0)):
        raise ProtocolError('Original boundary refusal did not retain the world and return to the map')
    if close['paint'] != trace[9]['paint']:
        raise ProtocolError('Original refusal did not restore the measured Commlink')
    council.check_contact_paint({'commlink_widgets': close['native']['commlink_widgets'],
                                 'commlink_paint': close['paint']['commlink']}, council.CONTACTS)


def validate_output(output, prior, failure_reference, fixture):
    trace = output['trace']
    population = fixture['capital_population']
    fails = population == 17
    steps = success.STEPS[:14] + ('close-failed-result',) if fails else success.STEPS
    if (population not in (17, 18) or fixture != dict(success.FIXTURE, capital_population=population)
            or (output['space'], output['size']) != (prior['space'], prior['size'])
            or [row['id'] for row in trace] != list(steps)
            or output['shared_initial'] != prior['shared_initial']
            or output['population_increments'] != list(range(1, population + 1))):
        raise ProtocolError('Original Supreme Leader boundary fixture or checkpoints differ')

    shared_length = 14 if fails else len(steps)
    for index, (point, baseline) in enumerate(zip(trace[:shared_length], prior['trace'][:shared_length], strict=True)):
        phase = point['id']
        expected_world = deepcopy(baseline['world'])
        if index >= 6:
            expected_world['bases'][0].update(population=population, specialists=population)
        if (point['world'] != expected_world or point['diplomacy'] != baseline['diplomacy']
                or point['editor'] != baseline['editor']):
            raise ProtocolError(f'Original Supreme Leader boundary all-player state differs at {phase}')
        expected_native = deepcopy(baseline['native'])
        if phase in TALLY_PHASES:
            expected_native['election']['vote_weights'][0] = population
        if phase == 'cast-yea' and fails:
            expected_native['election']['outcome_code'] = -1
        if point['native'] != expected_native:
            raise ProtocolError(f'Original Supreme Leader boundary tally or native controls differ at {phase}')
        check_paint(point, baseline, population)
    if fails:
        check_failure_return(trace, failure_reference)
    else:
        success.check_victory({point['id']: point for point in trace})


def compare_cases(rows):
    rejected, passed = [row['output']['trace'] for row in rows]
    if rejected[:6] != passed[:6]:
        raise ProtocolError('Original Supreme Leader boundary differs before its population fixture')
    left, right = (points[13]['native']['election'] for points in (rejected, passed))
    a, b = left['vote_weights'], right['vote_weights']
    if (a != [17, 1, 1, 1, 1, 1, 2] or b != [18, 1, 1, 1, 1, 1, 2]
            or left['faction_votes'] != right['faction_votes']
            or (left['outcome_code'], right['outcome_code']) != (-1, 1)):
        raise ProtocolError('Original Supreme Leader adjacent cases changed their electorate or outcome')
