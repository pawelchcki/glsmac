#!/usr/bin/env python3
"""List recorded element locations from the pinned original-game probes."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

from compare import read_json
from ui.spatial import VIEWPORT_SPACE


ROOT = Path(__file__).resolve().parent
ORIGINALS = {
    '0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01': 'classic',
    '01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf': 'alien-crossfire',
}
UNSPECIFIED = 'unspecified-recorded-space'
LOCAL = 'original-element-local'
NATIVE = 'original-native-unqualified'
HUD_LOCAL = 'original-hud-local'
MAP_TILE = 'original-map-tile'
CAMERA_PIXEL = 'original-map-camera-pixel-origin'
GEOMETRY_FIELDS = {
    'frame', 'paint', 'plate', 'icon', 'glyph_span', 'bar_track', 'bar_fill',
    'field_outline', 'focus_outline', 'track', 'thumb', 'selection',
    'card', 'checkbox', 'decrease', 'down', 'faction_emblem', 'field', 'fill',
    'flag', 'glyph', 'highlight', 'left_connector', 'local_surface', 'lock',
    'increase', 'pane', 'panel', 'portrait', 'right_connector', 'sprite', 'up',
    'scroll_up', 'scroll_down', 'scroll_thumb', 'left_controls', 'right_controls',
    'unselected_glyph_lines', 'selected_rows', 'card_paint_lines', 'text_lines', 'quote_lines', 'glyph_lines',
    'effect_lines', 'detail_lines', 'message_lines', 'reason_lines', 'content_bands', 'covered_regions',
    'supported_icons', 'thumbnail', 'minus_glyph',
}
GEOMETRY_GROUPS = {
    'panes', 'pane_bounds', 'controls', 'side_buttons', 'buttons', 'rectangles',
    'battle_rectangles', 'queue_rows', 'painted_button_bounds', 'painted_controls',
    'hud_controls', 'render_checks', 'local_bounds', 'button_local_bounds', 'icons',
    'arrows', 'campaign_footer', 'city_arrows', 'frames', 'quote_controls',
}
MEASURED_FIELDS = {
    'art': {'book', 'divider'},
    'breakthrough': {'illustration'},
    'commlink': {'council'},
    'commlink_paint': {'council'},
    'contact_ui': {'council'},
    'content': {'green_marker'},
    'defense_pods': {'lines'},
    'description': {'lines'},
    'dialog': {'filename_field', 'filename_selection', 'illustration'},
    'locations': {'description', 'illustration', 'pointer', 'turn_complete'},
    'main_paint': {'vote'},
    'orbital_view': {'globe'},
    'paint': {
        'base_flag', 'cancel', 'category_separator', 'change-production', 'city-name', 'council',
        'edit_base', 'emblem', 'forecast_track', 'governor', 'governor-build', 'governor-conquer',
        'governor-discover', 'governor-explore', 'governor-next', 'governor-previous', 'icon_delta',
        'menu_control', 'ok', 'picker/cancel', 'picker/help', 'picker/ok', 'picker/workshop',
        'production-pane', 'production_grid', 'psych-tab', 'rename', 'resource-tab', 'support-tab',
        'second_row', 'title_bar', 'vote',
    },
    'production': {'grid', 'illustration'},
    'rover': {'turn_complete'},
    'row': {'citizen_portrait'},
    'rows': {'selection_edge', 'separator'},
    'satellite_summary': {'lines'},
    'scout': {'faction_flag'},
    'seats': {'emblem'},
    'stock_grid': {'cells'},
    'world_map': {'green_marker'},
}
SPACE_FIELDS = ('coordinate_space', 'bounds_space', 'pixel_space', 'space')
TILE_FIELDS = {
    'base_tile', 'bloom_tile', 'facility_location', 'hive_scout_tile', 'native_encounter_xy', 'native_tile',
    'scout_tile', 'shore_tile', 'target_tile', 'target_tile_xy', 'tile', 'tile_xy', 'top_left_tile_xy', 'xy',
}
ACTOR_GROUPS = {'bases': 'base', 'units': 'unit'}
TILE_TABLES = {'tiles', 'changed_tiles_before', 'changed_tiles_after'}
TILE_POINT_LISTS = {('events', 'tiles'), ('initial_tile_census', 'mineral_sites_xy'), ('terrain', 'fungus_tiles'),
                   ('terrain', 'land_to_water'), ('terrain', 'water_to_land')}
ELEMENT_FLAGS = (
    'local_visible', 'subtree_visible', 'visible', 'selected', 'highlighted', 'checked',
    'focused', 'locked', 'enabled', 'disabled', 'clipped',
)
# The record adapters establish these spaces outside the geometry node.
RECTANGLE_SOURCE_SPACES = {
    ('map_reserves_before', 'bounds'): VIEWPORT_SPACE,
    ('obsolete_banner', 'visible_bounds'): VIEWPORT_SPACE,
    ('initial_mineral_income', 'bounds'): VIEWPORT_SPACE,
    ('remove_fungus', 'bounds'): VIEWPORT_SPACE,
    ('remove_fungus', 'glyph_bounds'): VIEWPORT_SPACE,
    ('remove_fungus', 'right_glyph_bounds'): VIEWPORT_SPACE,
    ('commlink_window', 'bounds'): NATIVE,
    ('painted_home', 'bounds'): VIEWPORT_SPACE,
}


# These original capture adapters use a fixed 1024×768 display.
FIXED_VIEWPORT_CONTRACTS = {
    'reference.workshop_deep_radar.v1',
    'reference.workshop_fungicide_tanks.v1',
    'reference.workshop_super_former.v1',
    'ui.classic_dogpile_home_slots.v1',
    'ui.classic_hq_reports.v1',
    'ui.classic_workshop_laser_obsolete.v1',
    'ui.classic_workshop_laser_production.v1',
}


# This adapter checks every captured presentation frame before measuring it.
RECORDED_PRESENTATION_VIEWPORTS = {
    ('ai-hive-probe-hunter-seeker-v1', 'original-hunter-seeker-capital-rival-probe-route'): (1024, 768),
}


def is_rectangle(value):
    return (isinstance(value, list) and len(value) == 4 and all(type(n) is int for n in value)
            and value[0] < value[2] and value[1] < value[3])


def json_pointer(parts):
    return '/' + '/'.join(str(part).replace('~', '~0').replace('/', '~1') for part in parts)


def rectangle_field(key):
    return (isinstance(key, str) and
            (key in GEOMETRY_FIELDS or key == 'bounds' or key.endswith((
                '_bounds', '_frame', '-frame', '_rect', '_rectangle', '_outline',
                '_paint', '_arrow', '-arrow', '_glyphs', '-glyphs', '_button', '-control', '_pane',
                '_panel', '_sprite', '_icon', '_plate',
            ))))


def known_space(key, parent_key, inherited):
    if key in ('viewport_bounds', 'native_commlink_button'):
        return VIEWPORT_SPACE
    if key in ('local_bounds', 'button_local_bounds', 'local_surface'):
        return LOCAL
    if key == 'native_bounds' or key.startswith('native_'):
        return NATIVE
    if parent_key == 'battle_rectangles':
        return HUD_LOCAL
    if inherited == UNSPECIFIED:
        return RECTANGLE_SOURCE_SPACES.get((parent_key, key), inherited)
    return inherited


def point_space(key, parent_key, node, value):
    if not isinstance(value, list) or len(value) != 2 or any(type(n) is not int for n in value):
        return None
    if (key in ('asset_origin', 'forecast_marker_start') or key.endswith('_viewport_point')
            or (key == 'xy' and 'gray' in node)):
        return VIEWPORT_SPACE
    if ((key == 'projected_center' and 'tile_xy' in node and 'after_terrain_pixels' in node)
            or (key == 'selection_origin' and parent_key == 'initial_name')):
        return VIEWPORT_SPACE
    if key in TILE_FIELDS or (key == 'cursor' and parent_key == 'native'):
        return None if key == 'native_encounter_xy' and value == [-1, -1] else MAP_TILE
    if ((parent_key, key) in (('tile', 'coordinates'), ('painted_home_match', 'world_tile'))
            or (parent_key == 'battle_plans' and key in ('hive_scout_position', 'university_scout_position'))
            or (parent_key == 'pact_withdrawal' and key in ('position_before', 'position_after'))
            or (parent_key == 'cargo_post_sea_fall_trace' and key in ('scout_start', 'scout_end'))):
        return MAP_TILE
    if key == 'position' and type(node.get('owner_slot')) is int and type(node.get('slot')) is int:
        return MAP_TILE
    if key == 'pixel_origin_xy' or (key == 'pixel_origin' and parent_key == 'camera' and 'target_tile' in node):
        return CAMERA_PIXEL
    return None


def tile_coordinate_columns(table):
    columns = table.get('tile_columns')
    if isinstance(columns, list) and columns.count('x') == columns.count('y') == 1:
        return [columns.index('x'), columns.index('y')]
    return None


def walk_geometry(node, kinds, path=(), space=UNSPECIFIED, label=None, checkpoint=None):
    parent_key = path[-1] if path else ''
    if isinstance(node, dict):
        space = next((node[key] for key in SPACE_FIELDS if isinstance(node.get(key), str)), space)
        # The shared in-game menu reader measures these directly in the screenshot.
        if (space == UNSPECIFIED and parent_key == 'menu' and isinstance(node.get('headers'), list)
                and is_rectangle(node.get('menu_bounds')) and 'child' in node):
            space = VIEWPORT_SPACE
        painted_label = node.get('label')
        if isinstance(painted_label, dict):
            painted_label = painted_label.get('label')
        if isinstance(painted_label, str):
            label = painted_label
        else:
            label = next((node[key] for key in ('element', 'name', 'text', 'entity_id', 'id', 'prototype_name')
                          if isinstance(node.get(key), str)), label)
        action = node.get('action')
        phase = action.get('id', node.get('id')) if isinstance(action, dict) else node.get('id')
        series = path[-2] if len(path) >= 2 and type(parent_key) is int else None
        is_checkpoint = series in ('trace', 'checkpoints', 'setup', 'boundary', 'calendar')
        if is_checkpoint and phase is None:
            phase = node.get('phase', node.get('after_action'))
            if series == 'calendar' and type(node.get('year')) is int:
                phase = f"MY{node['year']}"
        if isinstance(phase, str) and (is_checkpoint or 'locations' in node or 'state' in node):
            checkpoint = phase
        if parent_key == 'painted_home_match' and isinstance(node.get('checkpoint'), str):
            checkpoint = node['checkpoint']
        recorded_points = 'point' in kinds and not any(part in ('action', 'input', 'fixture') for part in path)
        slotted_actor = len(path) >= 2 and path[-2] in ACTOR_GROUPS and 'owner' in node
        native_tile = len(path) >= 2 and path[-2] == 'tiles' and type(node.get('address_offset_bytes')) is int
        if recorded_points and (slotted_actor or native_tile):
            point = [node.get('x'), node.get('y')]
            if all(type(coordinate) is int and coordinate >= 0 for coordinate in point):
                point_label = f'Tile ({point[0]},{point[1]})' if native_tile else label
                yield 'point', path, point_label, checkpoint, MAP_TILE, point
        section = path[-2] if len(path) >= 2 and type(parent_key) is int else parent_key
        measured = MEASURED_FIELDS.get(section, ())
        for key, value in node.items():
            child_path = (*path, key)
            entry_space = known_space(key, parent_key, space)
            if ('rectangle' in kinds and (rectangle_field(key) or parent_key in GEOMETRY_GROUPS or key in measured)
                    and is_rectangle(value)):
                yield 'rectangle', child_path, label, checkpoint, entry_space, value
            elif recorded_points and (position := point_space(key, parent_key, node, value)):
                yield 'point', child_path, label, checkpoint, position, value
            elif (recorded_points and key in TILE_TABLES and isinstance(value, list)
                  and (columns := tile_coordinate_columns(node))):
                for index, row in enumerate(value):
                    if not isinstance(row, list) or len(row) <= max(columns):
                        continue
                    coordinates = [row[column] for column in columns]
                    if all(type(n) is int and n >= 0 for n in coordinates):
                        x, y = coordinates
                        yield 'point', (*child_path, index), f'Tile ({x},{y})', checkpoint, MAP_TILE, coordinates
            else:
                yield from walk_geometry(value, kinds, child_path, entry_space, label, checkpoint)
    elif isinstance(node, list):
        names = (part for part in reversed(path) if isinstance(part, str))
        container_key, parent_key = next(names, ''), next(names, '')
        measured = MEASURED_FIELDS.get(parent_key, ())
        tile_points = ('point' in kinds and (parent_key, container_key) in TILE_POINT_LISTS
                       and not any(part in ('action', 'input', 'fixture') for part in path))
        for index, item in enumerate(node):
            child_path = (*path, index)
            if ('rectangle' in kinds and (container_key in GEOMETRY_GROUPS or rectangle_field(container_key)
                                          or container_key in measured)
                    and is_rectangle(item)):
                yield 'rectangle', child_path, label, checkpoint, space, item
            elif (tile_points and isinstance(item, list) and len(item) == 2
                  and all(type(n) is int and n >= 0 for n in item)):
                yield 'point', child_path, f'Tile ({item[0]},{item[1]})', checkpoint, MAP_TILE, item
            else:
                yield from walk_geometry(item, kinds, child_path, space, label, checkpoint)


def walk_rectangles(node):
    for _, *rectangle in walk_geometry(node, ('rectangle',)):
        yield tuple(rectangle)


def recorded_viewport_size(node):
    keys = ('viewport_size', 'viewport')
    if 'size' in node and any(node.get(field) == VIEWPORT_SPACE for field in SPACE_FIELDS):
        keys = (*keys, 'size')
    for key in keys:
        size = node.get(key)
        if isinstance(size, list) and len(size) == 2 and all(type(value) is int and value > 0 for value in size):
            return size
    return None


def element_metadata(output, path, space):
    owner = output
    node = output
    viewport_size = None
    for part in path:
        if isinstance(node, dict):
            owner = node
            if space == VIEWPORT_SPACE:
                viewport_size = recorded_viewport_size(node) or viewport_size
        node = node[part]
    if isinstance(node, dict):
        owner = node
        if space == VIEWPORT_SPACE:
            viewport_size = recorded_viewport_size(node) or viewport_size
    metadata = {}
    if flags := {key: owner[key] for key in ELEMENT_FLAGS if type(owner.get(key)) is bool}:
        metadata['element_state'] = flags
    if viewport_size:
        metadata['viewport_size'] = viewport_size
    return metadata


def at_path(output, path):
    for part in path:
        output = output[part]
    return output


def actor_details(output, path):
    actor_path = path[:-1] if path and path[-1] in ('position', 'xy') else path
    if len(actor_path) < 2 or actor_path[-2] not in ACTOR_GROUPS:
        return None
    row = at_path(output, actor_path)
    if not isinstance(row, dict):
        return None
    owner = row.get('owner_slot', row.get('owner'))
    if isinstance(owner, str) and owner.startswith('player:') and owner[7:].isdigit():
        owner = int(owner[7:])
    if type(owner) is not int:
        return None
    actor = {'kind': ACTOR_GROUPS[actor_path[-2]], 'owner_slot': owner}
    slot = row.get('runtime_id', row.get('slot'))
    if type(slot) is int:
        actor['native_slot'] = slot
    if isinstance(row.get('id'), str):
        actor['id'] = row['id']
    if isinstance(row.get('prototype_name'), str):
        actor['prototype_name'] = row['prototype_name']
    return actor


def locations(directory, kinds=('rectangle',)):
    for domain in ('ui', 'state_trace'):
        for source in sorted((directory / domain / 'observations').glob('smac*.json')):
            data = read_json(source)
            reference = data.get('reference', {})
            executable = reference.get('executable_sha256')
            if (executable not in ORIGINALS or reference.get('kind') != 'original-executable'
                    or data.get('version') != 1 or not 2 <= data.get('repeat', 0) <= 10):
                continue
            source_name = source.relative_to(directory).as_posix()
            fixed_viewport = reference.get('contract') in FIXED_VIEWPORT_CONTRACTS
            for index, observation in enumerate(data['observations']):
                output = observation.get('output')
                presentation_viewport = RECORDED_PRESENTATION_VIEWPORTS.get((reference.get('profile'), observation['id']))
                for kind, path, label, checkpoint, space, value in walk_geometry(output, kinds):
                    presentation_frame = (presentation_viewport and len(path) >= 5 and path[0] == 'checkpoints'
                                          and type(path[1]) is int and path[2:4] == ('state', 'presentation'))
                    if presentation_frame and kind == 'rectangle' and space == UNSPECIFIED:
                        space = VIEWPORT_SPACE
                    entry = {'source': source_name, 'pointer': json_pointer(('observations', index, 'output', *path)),
                             'edition': ORIGINALS[executable], 'executable_sha256': executable,
                             'repeat': data['repeat'], 'case': observation['id'], 'checkpoint': checkpoint,
                             'label': label, 'space': space, 'kind': kind,
                             ('bounds' if kind == 'rectangle' else 'point'): value}
                    entry.update(element_metadata(output, path, space))
                    if space == VIEWPORT_SPACE:
                        if presentation_frame:
                            entry.setdefault('viewport_size', list(presentation_viewport))
                        elif fixed_viewport:
                            entry.setdefault('viewport_size', [1024, 768])
                    if kind == 'point' and space == MAP_TILE and len(path) >= 2:
                        if actor := actor_details(output, path):
                            entry['actor'] = actor
                        if type(path[-1]) is int and path[-2] in TILE_TABLES:
                            columns = tile_coordinate_columns(at_path(output, path[:-2]))
                            if columns is not None:
                                entry['fields'] = columns
                        elif path[-2] in ACTOR_GROUPS or path[-2] == 'tiles':
                            entry['fields'] = ['x', 'y']
                    yield entry


def parse_viewport_size(value):
    match = re.fullmatch(r'([1-9][0-9]*)[x×]([1-9][0-9]*)', value)
    if not match:
        raise argparse.ArgumentTypeError('expected WIDTHxHEIGHT in pixels')
    return [int(dimension) for dimension in match.groups()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--edition', choices=tuple(ORIGINALS.values()))
    parser.add_argument('--case', help='exact recorded case ID')
    parser.add_argument('--checkpoint', help='exact checkpoint ID or calendar year such as MY2120')
    parser.add_argument('--space', help='exact recorded coordinate-space name')
    parser.add_argument('--viewport', type=parse_viewport_size, metavar='WIDTHxHEIGHT',
                        help='filter viewport pixels by recorded frame dimensions')
    parser.add_argument('--match', help='case-insensitive search across labels and source paths')
    parser.add_argument('--actor-kind', choices=tuple(ACTOR_GROUPS.values()), help='filter recorded base or unit points')
    parser.add_argument('--owner-slot', type=int, choices=range(8), help='filter original actor points by owner')
    parser.add_argument('--kind', choices=('rectangle', 'point', 'all'))
    parser.add_argument('--summary', action='store_true', help='count records by coordinate space')
    args = parser.parse_args(argv)
    search = args.match.casefold() if args.match else None
    counts = Counter()
    totals = Counter()
    kind = args.kind or ('point' if args.actor_kind or args.owner_slot is not None else 'rectangle')
    kinds = ('rectangle', 'point') if kind == 'all' else (kind,)
    for entry in locations(ROOT, kinds):
        actor = entry.get('actor', {})
        if ((args.actor_kind and actor.get('kind') != args.actor_kind)
                or (args.owner_slot is not None and actor.get('owner_slot') != args.owner_slot)):
            continue
        if ((args.edition and entry['edition'] != args.edition) or (args.case and entry['case'] != args.case)
                or (args.checkpoint and entry['checkpoint'] != args.checkpoint)
                or (args.space and entry['space'] != args.space)
                or (args.viewport and entry.get('viewport_size') != args.viewport)):
            continue
        if search and search not in ' '.join(entry[key] or '' for key in ('label', 'case', 'checkpoint', 'pointer', 'source')).casefold():
            continue
        if args.summary:
            counts[entry['space']] += 1
            totals[entry['kind']] += 1
        else:
            print(json.dumps(entry, sort_keys=True))
    if args.summary:
        summary = {f'{kind}s': totals[kind] for kind in kinds}
        summary['spaces'] = dict(sorted(counts.items()))
        print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
