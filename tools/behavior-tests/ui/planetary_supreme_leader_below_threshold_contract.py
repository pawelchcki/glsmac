"""Guard the original 20-to-7 Supreme Leader result against the 21-to-7 observation."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from ui import planetary_council_locations_contract as council
from ui import planetary_supreme_leader_success_contract as success


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/planetary-supreme-leader-below-threshold.json'
DOCUMENT = SOURCE.parent / 'planetary-supreme-leader-below-threshold.md'
PRIOR = SOURCE.parent / 'observations/smacx-gog-2.0-planetary-supreme-leader-threshold.json'
PRIOR_CASE = 'original-council-supreme-leader-21-to-7-victory'
ALGORITHM = 'ui.planetary_supreme_leader_below_threshold.v1'
POPULATION = 20
FIXTURE = dict(success.FIXTURE, capital_population=POPULATION)
PHASES_WITH_TALLY = ('open-ballot', 'cast-yea', 'victory-notice', 'victory-chronicle', 'memorial')


def check_paint(point, previous):
    phase = point['id']
    paint = deepcopy(point['paint'])
    expected = deepcopy(previous['paint'])
    if 'population' in paint:
        population = POPULATION if phase in ('grown-base', 'editor-off', 'open-commlink') else 1
        success.check_populations(point, population)
        if population == POPULATION:
            expected['population']['population'] = POPULATION
            expected['population']['digit']['label'] = str(POPULATION)
            # Text and numeric values change while the badge itself stays in place.
            paint['population']['digit'].pop('bounds')
            expected['population']['digit'].pop('bounds')
    if 'commlink' in paint:
        panel = [886, 357, 1024, 513]
        if not council.inside(paint['commlink']['votes_glyphs'], panel):
            raise ProtocolError('Original 20-vote vote label is outside the Commlink')
        expected['commlink']['votes_text'] = f'VOTES: {POPULATION}'
        paint['commlink'].pop('votes_glyphs')
        expected['commlink'].pop('votes_glyphs')
    if phase in ('open-ballot', 'cast-yea'):
        gaian = paint['seats'][0]
        expected_gaian = expected['seats'][0]
        if not council.inside(gaian['weight_glyphs'], gaian['bounds']):
            raise ProtocolError('Original 20-vote weight paint is outside the Gaian seat')
        expected_gaian['weight'] = POPULATION
        gaian.pop('weight_glyphs')
        expected_gaian.pop('weight_glyphs')
        if phase == 'cast-yea':
            yea = paint['tally']['yea']
            if not council.inside(yea['glyph_bounds'], [265, 636, 325, 653]):
                raise ProtocolError('Original 20-vote Yea paint is outside its panel')
            expected['tally']['yea']['text'] = f'YEA: {POPULATION}'
            yea.pop('glyph_bounds')
            expected['tally']['yea'].pop('glyph_bounds')
    if paint != expected:
        raise ProtocolError(f'Original 20-vote paint differs from the controlled case at {phase}')


def validate_output(output, previous, fixture):
    trace = output['trace']
    if (fixture != FIXTURE or (output['space'], output['size']) != (previous['space'], previous['size'])
            or [row['id'] for row in trace] != list(success.STEPS)
            or output['population_increments'] != list(range(1, POPULATION + 1))
            or output['shared_initial'] != previous['shared_initial']):
        raise ProtocolError('Original 20-vote fixture or checkpoint chronology differs')

    for index, (point, baseline) in enumerate(zip(trace, previous['trace'], strict=True)):
        phase = point['id']
        expected_world = deepcopy(baseline['world'])
        if index >= 6:
            expected_world['bases'][0].update(population=POPULATION, specialists=POPULATION)
        if (point['world'] != expected_world or point['diplomacy'] != baseline['diplomacy']
                or point['editor'] != baseline['editor']):
            raise ProtocolError(f'Original 20-vote all-player world or editor state differs at {phase}')
        expected_native = deepcopy(baseline['native'])
        if phase in PHASES_WITH_TALLY:
            expected_native['election']['vote_weights'][0] = POPULATION
        if point['native'] != expected_native:
            raise ProtocolError(f'Original 20-vote native tally or control registration differs at {phase}')
        check_paint(point, baseline)

    points = {row['id']: row for row in trace}
    tally = points['cast-yea']['native']['election']
    weights = tally['vote_weights']
    equality = previous['trace'][13]['native']['election']['vote_weights']
    if (4 * weights[0] != 3 * sum(weights) - 1 or weights[1:] != equality[1:]
            or 4 * equality[0] != 3 * sum(equality) or equality[0] != weights[0] + 1
            or tally['outcome_code'] != 1):
        raise ProtocolError('Original 20-vote passage or its comparison with equality differs')
    success.check_victory(points)
