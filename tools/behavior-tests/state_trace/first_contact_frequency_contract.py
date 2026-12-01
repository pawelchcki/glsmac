"""Guard the original Hive's paid University frequency against the refusal route."""

from copy import deepcopy
from pathlib import Path

from protocol import ProtocolError
from ui import hive_diplomacy_locations_contract as hive, spatial


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/first-contact-frequency.json'
DOCUMENT = SOURCE.parent / 'first-contact-frequency-contract.md'
PROFILE = 'first-contact-hive-frequency-v1'
SIZE = hive.SIZE
ENCOUNTER = ('natural-start', 'hidden-hive-scout', 'introducer-contacts', 'incoming-contact')
COMMON = (*ENCOUNTER, 'hive-greeting', 'ai-frequency-offer')
DIRECTIONS = [(2, 3), (3, 2)]
PAYMENT = 10
CHOICES = (
    ('decline-frequency', 'NO NEED TO SPEAK WITH ZAKHAROV'),
    ('buy-frequency', '10 CREDITS IT IS'),
)
OFFER_TOPICS = (
    ('FORMER COLLEAGUE ZAKHAROV', (158,)),
    ('PROVOST OF THE UNIVERSITY', (178,)),
    ('HIS COMMLINK FREQUENCY', (238,)),
)
TECH_CHOICES = (
    ('decline-technology', 'OUT OF THE QUESTION'),
    ('accept-technology', 'THAT IS SATISFACTORY'),
    ('consult-datalinks', 'CONSULT THE DATALINKS'),
)
TECH_TOPICS = (
    ('CENTAURI ECOLOGY', (158, 218)),
    ('DOCTRINE: LOYALTY', (178, 198)),
)
APPEAL_CHOICES = (
    ('decline-appeal', 'INVOKE SANCTIONS'),
    ('give-technology', 'SHALL TRANSMIT'),
    ('request-expenses', 'REQUIRE 25 CREDITS'),
    ('request-reciprocity', 'RECIPROCATE WITH YOUR OWN DATA'),
    ('consult-datalinks', 'CONSULT DATALINKS'),
)
TREATY_CHOICES = (
    ('accept-treaty', 'VALUABLE FRIEND'),
    ('decline-treaty', 'SOCIAL EXPERIMENTS'),
)
TREATY_TOPICS = (('SHALL WE SIGN A TREATY', (158,)),)
FURTHER_CHOICES = (
    ('end-call', 'FINISHED HERE'),
    ('make-proposal', 'PROPOSAL TO MAKE'),
    ('protest-territory', 'VIOLATED MY TERRITORY'),
)
CLOSURE = ('tech-appeal', 'treaty-offer', 'treaty-refusal-highlighted', 'further-business',
           'returned-to-map', 'commlink-open')
PRESENTATION = {
    'hive-greeting': ((), None, (('CHAIRMAN YANG OF THE HIVE', (138,)),)),
    'ai-frequency-offer': (CHOICES, 0, OFFER_TOPICS),
    'acceptance-highlighted': (CHOICES, 1, OFFER_TOPICS),
    'accepted-frequency': (TECH_CHOICES, 0, TECH_TOPICS),
    'declined-frequency': (TECH_CHOICES, 0, TECH_TOPICS),
    'tech-appeal': (APPEAL_CHOICES, 0, (('IN VIOLATION OF THE UN CHARTER', (158,)),)),
    'treaty-offer': (TREATY_CHOICES, 0, TREATY_TOPICS),
    'treaty-refusal-highlighted': (TREATY_CHOICES, 1, TREATY_TOPICS),
    'further-business': (FURTHER_CHOICES, 0, (('FURTHER BUSINESS', (138,)),)),

}
STATIC_WORLD = ('turn', 'map', 'players', 'bases', 'units', 'research', 'map_census', 'contact_locations')


def diplomacy_at(state):
    return state['diplomacy']['relationships']


def check_geometry(phase, state):
    dialog = state['contact_ui']
    geo, rendered = dialog['geometry'], dialog['paint']
    choices, selected, topics = PRESENTATION[phase]
    nodes = hive.registry(geo['popup_widgets'], hive.ROOT)
    active_nodes = {hive.ROOT, 'dialog-0', 'dialog-0/ok'}
    if choices:
        active_nodes.add('dialog-0/choice-list')
    portrait = nodes[hive.ROOT]['viewport_bounds']
    if ((dialog['space'], dialog['size']) != (spatial.VIEWPORT_SPACE, SIZE)
            or {name for name, node in nodes.items() if node['subtree_visible']} != active_nodes
            or portrait != [178, 105, 878, 555] or nodes['dialog-0']['viewport_bounds'] != portrait
            or geo['focused_widget']['id'] != 'profile' or geo['commlink_widgets']
            or geo['hud_controls'] != rendered['hud_controls']
            or rendered['ok'] != nodes['dialog-0/ok']['viewport_bounds']
            or rendered['heading']['label'] != 'HIVE - NONCOMMITTAL'
            or [row['label'] for row in rendered['topics']] != [label for label, _ in topics]
            or set(rendered['frames']) != set(hive.PANELS)
            or any(not hive.inside(box, portrait) for box in rendered['frames'].values())
            or any(not hive.inside(row['bounds'], portrait) for row in [rendered['heading'], *rendered['topics']])):
        raise ProtocolError('Original frequency route dialog, focus, native or painted geometry differs')
    observed = rendered['choices']
    if (geo['native_list'] != ({'count': len(choices), 'selected': selected} if choices else None)
            or [(row['id'], row['label']) for row in observed] != list(choices)):
        raise ProtocolError('Original frequency choice list or focus differs')
    for index, row in enumerate(observed):
        expected = [211, 305 + 22 * index, 808, 325 + 22 * index]
        if (row['index'] != index or row['bounds'] != expected or row['highlighted'] is not (index == selected)
                or not hive.inside(row['glyph_bounds'], expected)
                or not hive.inside(expected, nodes['dialog-0/choice-list']['viewport_bounds'])):
            raise ProtocolError('Original frequency choice position or painted highlight differs')


def check_encounter(seen, fixture):
    rows = fixture['hive_university_contact']
    if ([(row['from'], row['to']) for row in rows] != DIRECTIONS
            or any((row['prior_status'], row['initial_status']) != (0, 8) for row in rows)):
        raise ProtocolError('Original frequency requires the declared Hive-only University contact')
    prior, staged, incoming = (seen[phase] for phase in ENCOUNTER[1:])
    expected = deepcopy(diplomacy_at(prior))
    for owner, peer in DIRECTIONS:
        if expected[f'player:{owner}']['status'][peer] != 0:
            raise ProtocolError('Original third-faction contacts existed before the fixture')
        expected[f'player:{owner}']['status'][peer] = 8
    if any(prior[field] != staged[field] for field in STATIC_WORLD) or diplomacy_at(staged) != expected:
        raise ProtocolError('Original frequency fixture changed more than its declared directed contacts')
    expected['player:1']['last_spoke'][2] = 1
    if (diplomacy_at(incoming) != expected or incoming['contact_ui']['channel'] != 10
            or incoming['contact_locations']['native_encounter_xy'] != fixture['human_step']):
        raise ProtocolError('Original frequency route changed the incoming call before the AI offer')


def check_closure(seen, relations, accepted):
    for phase in CLOSURE:
        state = seen[phase]
        if phase in ('treaty-offer', 'returned-to-map'):
            word = 0x10004 if phase == 'treaty-offer' else 0xC801000C
            relations['player:1']['status'][2] = word
            relations['player:2']['status'][1] = word
        if diplomacy_at(state) != relations:
            raise ProtocolError('Original call closure changed an unrelated directed contact or treasury')
        if phase in PRESENTATION:
            continue
        native, dialog = state['diplomacy'], state['contact_ui']
        geo, paint = dialog['geometry'], dialog['paint']
        opened = phase == 'commlink-open'
        rows = hive.registry(geo['popup_widgets'], hive.ROOT)
        if ((native['session'], native['modal'], native['peer_slot']) != (0, 0, 2)
                or set(rows) != {hive.ROOT} or rows[hive.ROOT]['subtree_visible'] or geo['native_list'] is not None
                or state['contact_locations']['commlink_window']['visible'] is not opened
                or geo['focused_widget']['id'] != ('world-map' if opened else 'commlink')
                or paint['commlink_button'] != geo['native_commlink_button']):
            raise ProtocolError('Original frequency route did not return to map and reopen Commlink')
        if opened:
            nodes = hive.registry(geo['commlink_widgets'], 'commlink-list')
            expected = [{'label': '1. YANG', 'bounds': [897, 369, 932, 378]}]
            if accepted:
                expected.append({'label': '2. ZAKHAROV', 'bounds': [897, 387, 950, 394]})
            if (paint['contacts'] != expected or paint['council'] != nodes['council']['viewport_bounds']
                    or any(not hive.inside(row['bounds'], nodes['commlink-list']['viewport_bounds']) for row in expected)
                    or paint['hive_status'] != {'label': 'TRUCE', 'bounds': [980, 369, 1015, 376]}):
                raise ProtocolError('Original Commlink painted contact rows differ after the frequency reply')
        elif geo['commlink_widgets']:
            raise ProtocolError('Original map return retained visible Commlink nodes')


def normalize(points, fixture, events):
    reply = fixture['reply']
    if reply not in ('accept', 'decline'):
        raise ProtocolError('Unknown original frequency reply')
    accepted = reply == 'accept'
    terminal = f'{"accepted" if accepted else "declined"}-frequency'
    expected_phases = [*COMMON, *(['acceptance-highlighted'] if accepted else []), terminal, *CLOSURE]
    if [point['id'] for point in points] != expected_phases:
        raise ProtocolError('Original frequency route is missing ordered checkpoints')
    seen = {point['id']: point['state'] for point in points}
    check_encounter(seen, fixture)
    offer, final = (seen[phase] for phase in ('ai-frequency-offer', terminal))
    if (len(offer['bases']) != 7 or len(offer['units']) != 7 or len(offer['players']) != 7
            or len(diplomacy_at(offer)) != 7 or len(offer['research']) != 7
            or offer['turn'] != 1 or offer['map_census']['tile_count'] != 1600):
        raise ProtocolError('Original frequency route lacks seven-player or terrain coverage')
    for phase in expected_phases[len(ENCOUNTER):]:
        state = seen[phase]
        dialog = phase in PRESENTATION
        if dialog:
            check_geometry(phase, state)
        if any(state[field] != offer[field] for field in STATIC_WORLD if field != 'contact_locations'):
            raise ProtocolError('Original frequency reply changed unrelated world, research or visibility')
        expected_location = deepcopy(offer['contact_locations'])
        if not dialog:
            expected_location['native_encounter_xy'] = [-1, -1]
        expected_location['commlink_window']['visible'] = phase == 'commlink-open'
        if state['contact_locations'] != expected_location:
            raise ProtocolError('Original frequency route changed encounter positions')
        if dialog and (state['diplomacy']['modal'], state['diplomacy']['session'], state['diplomacy']['peer_slot']) != (1, 1, 2):
            raise ProtocolError('Original frequency sequence left the incoming Hive session')
    if any(diplomacy_at(seen[phase]) != diplomacy_at(offer)
           for phase in expected_phases[len(ENCOUNTER) - 1:expected_phases.index(terminal)]):
        raise ProtocolError('Original frequency choice focus changed economy or relationships before acknowledgment')

    relations = deepcopy(diplomacy_at(offer))
    gaian, hive_faction, university = (relations[f'player:{owner}'] for owner in (1, 2, 3))
    if (gaian['status'][3], university['status'][1], gaian['energy'], hive_faction['energy']) != (0, 0, 11, 10):
        raise ProtocolError('Original frequency pre-reply contact or treasuries differ')
    if accepted:
        gaian['energy'] -= PAYMENT
        hive_faction['energy'] += PAYMENT
        gaian['status'][3] = university['status'][1] = 8
        gaian['status'][2] = hive_faction['status'][1] = 1 << 24
        hive_faction['friction'][1] -= 1
    if diplomacy_at(final) != relations:
        raise ProtocolError('Original frequency reply differs in directed contact, treasury or other native diplomacy')
    check_closure(seen, deepcopy(relations), accepted)
    if ([row['kind'] for row in events[:2]] != ['encounter', 'communicate']
            or [events[0]['observer'], events[0]['peer'], events[0]['x'], events[0]['y']] != [1, 2, *fixture['human_step']]
            or [events[1]['speaker'], events[1]['peer'], events[1]['option']] != [1, 2, 0]
            or any(row['kind'] != 'contact-status-write' for row in events[2:])
            or any((row['turn'], row['active']) != (1, 1) for row in events)
            or events[-1]['pair_status'] != [0xC801000C, 0xC801000C]):
        raise ProtocolError('Original frequency trace differs at the witnessed encounter or Hive status boundary')
    return {
        'reply': reply,
        'offering_faction': 'player:2',
        'receiving_faction': 'player:1',
        'introduced_faction': 'player:3',
        'quoted_energy': PAYMENT,
        'paid_energy': PAYMENT if accepted else 0,
        'treasuries_before': [11, 10],
        'treasuries_after': [gaian['energy'], hive_faction['energy']],
        'gaian_university_status_before': [0, 0],
        'gaian_university_status_after': [gaian['status'][3], university['status'][1]],
        'commlink_contacts': [row['label'] for row in seen['commlink-open']['contact_ui']['paint']['contacts']],
        'next_dialog': 'technology-exchange-offer',
        'encounter_events': events,
    }
