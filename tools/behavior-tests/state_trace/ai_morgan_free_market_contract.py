"""Validate original Morgan Free Market selection, payment, and activation."""

from pathlib import Path

from protocol import ProtocolError


SOURCE = Path(__file__).resolve()
CASES = SOURCE.parent / 'cases/ai-morgan-free-market.json'
MORGAN = 'player:4'
CAPITAL = (37, 53)
ROSTER = {f'player:{slot}' for slot in range(1, 8)}
DEFINITION = {'category': 'Economics', 'initial_name': 'Simple', 'selected_name': 'Free Market',
              'model': 1, 'prerequisite_id': 45, 'prerequisite_name': 'Industrial Economics'}
SIMPLE = [0, 0, 0, 0]
MARKET = [0, 1, 0, 0]
INITIAL_RATINGS = [1, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0]
MARKET_RATINGS = [3, 0, -1, 0, 0, -5, 0, -3, 0, 0, 0]
POLICY_FIELDS = {'energy', 'models', 'pending_models', 'upheaval_cost_paid', 'ratings', 'pending_ratings'}
EXPENSE = ('expense-before', 'expense-debit', 'expense-ledger')
UPKEEP = ('policy-upkeep-entry', 'policy-upkeep-return')
TIMELINE = (
    (7, (*UPKEEP, 'policy-selection-entry', 'policy-ratings-entry', 'policy-ratings-return', *EXPENSE, 'policy-selection-return')),
    (8, (*UPKEEP, 'policy-selection-entry', 'policy-selection-return')),
)


def settled(points):
    states = {point['state']['turn']: point['state'] for point in points}
    if list(states) != [1, 7, 8, 9]:
        raise ProtocolError('Original Morgan policy trace missed its declared checkpoint order')
    for state in states.values():
        if ({p['id'] for p in state['players']} != ROSTER or set(state['social_engineering']) != ROSTER
                or set(state['research']) != ROSTER):
            raise ProtocolError('Original policy checkpoint lost its complete seven-player state')
        morgan = [base for base in state['bases'] if base['owner'] == MORGAN]
        tile = state['morgan_capital_tile']
        if (len(morgan) != 1 or (morgan[0]['native_slot'], morgan[0]['x'], morgan[0]['y']) != (3, *CAPITAL)
                or (tile['xy'], tile['territory_owner_slot'], tile['base_present']) != (list(CAPITAL), 4, True)):
            raise ProtocolError('Original Morgan policy lost its independently verified capital tile')
    if [45 in state['research'][MORGAN]['owned_tech_ids'] for state in states.values()] != [False, False, True, True]:
        raise ProtocolError('Original Morgan policy had an unexpected naturally acquired prerequisite')
    return states


def projection(row):
    return {field: row[field] for field in POLICY_FIELDS}


def check_rows(rows):
    if (any(type(row) is not dict for row in rows) or [(row.get('turn'), row.get('kind')) for row in rows]
            != [(turn, kind) for turn, kinds in TIMELINE for kind in kinds]):
        raise ProtocolError('Original Morgan policy call or expense chronology changed')
    fields = POLICY_FIELDS | {'kind', 'turn', 'owner', 'prerequisite_owned'}
    for row in rows:
        expected = fields | ({'cost'} if row['kind'] in EXPENSE else set())
        if (set(row) != expected or row['owner'] != 4
                or any(type(row[key]) is not int for key in ('turn', 'owner', 'energy', 'upheaval_cost_paid'))
                or type(row['prerequisite_owned']) is not bool
                or ('cost' in row and (type(row['cost']) is not int or row['cost'] != 24))
                or any(len(row[key]) != size or any(type(x) is not int for x in row[key]) for key, size in
                       (('models', 4), ('pending_models', 4), ('ratings', 11), ('pending_ratings', 11)))):
            raise ProtocolError('Original Morgan policy event escaped its verified owner, fields, or native quote')


def normalize(rows, points, definition):
    states = settled(points)
    if definition != DEFINITION:
        raise ProtocolError('Original Morgan policy did not bind to the loaded Economics model and technology')
    check_rows(rows)
    if [row['prerequisite_owned'] for row in rows] != [False, False] + [True] * 11:
        raise ProtocolError('Original Morgan policy selection did not follow the verified ownership transition')
    before, selected, activated = (states[turn]['social_engineering'][MORGAN] for turn in (7, 8, 9))
    if (projection(rows[0]) != before or projection(rows[1]) != before or projection(rows[8]) != selected
            or projection(rows[9]) != selected or projection(rows[-1]) != activated):
        raise ProtocolError('Original Morgan policy events disagreed with the independent checkpoints')
    if ([row['energy'] for row in rows] != [94, 94, 95, 95, 95, 95, 71, 71, 71, 71, 71, 74, 74]
            or [row['upheaval_cost_paid'] for row in rows] != [0] * 7 + [24] * 3 + [0] * 3):
        raise ProtocolError('Original Morgan expense did not debit and reconcile exactly 24 credits')
    if ([row['models'] for row in rows] != [SIMPLE] * 10 + [MARKET] * 3
            or [row['pending_models'] for row in rows] != [SIMPLE] * 3 + [MARKET] * 10
            or [row['ratings'] for row in rows] != [INITIAL_RATINGS] * 10 + [MARKET_RATINGS] * 3
            or [row['pending_ratings'] for row in rows] != [INITIAL_RATINGS] * 4 + [MARKET_RATINGS] * 9):
        raise ProtocolError('Original Morgan Free Market pending ratings or next-upkeep activation changed')
    city = next(base for base in states[9]['bases'] if base['owner'] == MORGAN)
    return {'owner': MORGAN, 'capital': city['id'], 'model': definition, 'events': rows}
