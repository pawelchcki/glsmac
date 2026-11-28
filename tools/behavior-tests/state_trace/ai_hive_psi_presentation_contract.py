"""Validate original psi HUD location evidence against the prior combat lane."""

from pathlib import Path

from protocol import ProtocolError
from state_trace import ai_hive_psi_attack_contract as psi
from ui.spatial import VIEWPORT_SPACE


SOURCE = Path(__file__).resolve()
CASES = SOURCE.with_name('cases') / 'ai-hive-psi-presentation.json'
PREVIOUS = SOURCE.with_name('observations') / 'smacx-gog-2.0-ai-hive-psi-attack.json'
LABELS = ['held', 'prepared', 'commit-entry', 'remove-entry', 'next-rival-entry', 'resolved']
MARKERS = {'commit-entry': 6, 'remove-entry': 11, 'next-rival-entry': 12}
BATTLE_HUD = {'remove-entry', 'next-rival-entry'}
NATIVE_RECTS = ('attacker-panel', 'defender-panel', 'hive-faction-panel', 'gaian-faction-panel',
                'faction-panel-group', None, 'combat-panel-group')
CAMERAS = {
    'home': [0, 19, 67, 8, 54, 0, 0, 96, 48, 48, 24],
    'target': [0, 2, 6, 30, -2, 0, 0, 96, 48, 48, 24],
}


def without_presentation(point):
    state = {key: value for key, value in point['state'].items() if key != 'presentation'}
    return {**point, 'state': state}


def original_battle(points, fixture, definitions, events):
    previous_points = [without_presentation(point) for point in (points[0], points[1], points[-1])]
    return psi.normalize(previous_points, fixture, definitions, events)


def validate(points, established):
    if [row['id'] for row in points] != LABELS:
        raise ProtocolError('Original psi HUD lost its six declared world and paint checkpoints')
    combat = next(row['output']['checkpoints'] for row in established['observations'] if row['id'].endswith('damage-9'))
    if [without_presentation(point) for point in (points[0], points[1], points[-1])] != combat:
        raise ProtocolError('Original psi HUD run differs from the independently recorded combat world or events')
    for point in points:
        phase, state = point['id'], point['state']
        present = state['presentation']
        events = combat[-1]['state']['ai_psi_attack']['events']
        camera = CAMERAS['home' if phase in LABELS[:3] else 'target']
        if (present.get('event_index') != MARKERS.get(phase) or present['native']['camera'] != camera
                or present['native']['modal_state'] != 0 or present['native']['hud_mode'] != (10 if phase in BATTLE_HUD else 0)):
            raise ProtocolError('Original psi HUD camera, native mode or battle event binding changed')
        if ({player['id'] for player in state['players']} != psi.PLAYERS or set(state['research']) != psi.PLAYERS
                or {base['owner'] for base in state['bases']} != psi.PLAYERS
                or len(state['encounter']['relations']) != 56):
            raise ProtocolError('Original psi frame lost full all-player world observation')
        if phase in MARKERS:
            event = events[MARKERS[phase]]
            if (state['turn'], len(state['units']), len(state['bases'])) != (event['turn'], event['unit_count'], event['base_count']):
                raise ProtocolError('Original psi paint frame lost the native turn, unit or base census')
        if phase == 'remove-entry':
            scout = psi.actor(state, psi.DEFENDER)
            if (psi.xy(scout), scout['damage']) != (psi.TILE_D, 13):
                raise ProtocolError('Original destroyed Scout frame lost its last native unit record')
        check_elements(present, phase)
    removing, next_rival = [point['state']['presentation']['painted']['elements'] for point in points[3:5]]
    if {key: value for key, value in removing.items() if key != 'map-attacker-illustration'} != next_rival:
        raise ProtocolError('Original battle HUD did not retain the same outcome paint into the next rival turn')


COMMON = {'turn-complete', 'mission-year'}
BATTLE_ELEMENTS = {
    'attacker-panel', 'defender-panel', 'hive-portrait', 'gaian-portrait', 'hive-faction', 'gaian-faction-line-1',
    'gaian-faction-line-2', 'attacker-name', 'defender-name', 'defender-destroyed', 'attacker-illustration',
    'defender-illustration', 'attacker-stats-glyphs', 'attacker-psi', 'attacker-morale', 'attacker-strength',
    'attacker-power', 'defender-stats', 'defender-psi', 'defender-morale', 'defender-strength', 'defender-power',
}


def check_elements(present, phase):
    native, painted = present['native'], present['painted']
    if (painted['space'], painted['size']) != (VIEWPORT_SPACE, [1024, 768]):
        raise ProtocolError('Original psi HUD requires the measured unscaled viewport space')
    elements = painted['elements']
    if phase in BATTLE_HUD:
        expected = BATTLE_ELEMENTS | ({'map-attacker-illustration'} if phase == 'remove-entry' else set())
    elif phase == 'resolved':
        expected = {'unexplored-label', 'tile-coordinates'}
    else:
        expected = {'gaian-base-label'}
    if set(elements) != COMMON | expected:
        raise ProtocolError('Original psi combat frame is missing a bounded painted element')
    for entry in elements.values():
        x1, y1, x2, y2 = entry['bounds']
        if (not 0 <= x1 < x2 <= 1024 or not 0 <= y1 < y2 <= 768
                or entry['measurement'] not in ('painted-frame', 'painted-outline', 'painted-pixels', 'glyph-pixels')):
            raise ProtocolError('Original psi HUD painted rectangle falls outside the viewport')
    rectangles = native['battle_rectangles']
    if set(rectangles) != (set(NATIVE_RECTS) - {None} if phase in BATTLE_HUD else set()):
        raise ProtocolError('Original psi HUD native panel geometry differs from its active interface')
    if phase in BATTLE_HUD:
        for panel in ('attacker-panel', 'defender-panel'):
            left, top, right, bottom = rectangles[panel]
            if elements[panel]['bounds'] != [left, top + 511, right, bottom + 511]:
                raise ProtocolError('Original combat panel paint disagrees with native HUD-relative placement')
