from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest

from original_locations import CAMERA_PIXEL, HUD_LOCAL, LOCAL, MAP_TILE, NATIVE, ROOT, UNSPECIFIED, VIEWPORT_SPACE
from original_locations import actor_details, element_metadata, json_pointer, locations, main, walk_geometry, walk_rectangles


class OriginalLocationsTests(unittest.TestCase):
    def test_named_geometry_keeps_local_and_native_spaces_and_excludes_world_arrays(self):
        data = {'space': VIEWPORT_SPACE, 'action': {'id': 'open'}, 'locations': {
            'panel/part~ink': {'label': 'OK', 'bounds': [1, 2, 4, 6], 'glyph_bounds': [2, 3, 4, 5],
                               'local_bounds': [0, 0, 3, 4], 'native_bounds': [1, 0, 4, 4]},
            'battle_rectangles': {'attacker-panel': [0, 0, 100, 100]},
            'panes': {'year': [5, 6, 37, 36]},
            'detail_bounds': [[7, 8, 10, 12], [7, 20, 10, 24]],
            'world': {'owned_tech_ids': [1, 2, 4, 5], 'camera': [2, 3, 4, 5]},
            'context': {'coordinate_space': 'context-menu-origin-top-left',
                        'rows': [{'viewport_bounds': [7, 8, 9, 10], 'bounds': [1, 1, 3, 3]}]},
        }}
        found = {json_pointer(path): (label, point, space, bounds)
                 for path, label, point, space, bounds in walk_rectangles(data)}
        start = '/locations/panel~1part~0ink/'
        self.assertEqual(found[start + 'bounds'], ('OK', 'open', VIEWPORT_SPACE, [1, 2, 4, 6]))
        self.assertEqual(found[start + 'local_bounds'][2], LOCAL)
        self.assertEqual(found[start + 'native_bounds'][2], NATIVE)
        self.assertEqual(found['/locations/battle_rectangles/attacker-panel'][2], HUD_LOCAL)
        self.assertEqual(found['/locations/context/rows/0/bounds'][2], 'context-menu-origin-top-left')
        self.assertEqual(found['/locations/context/rows/0/viewport_bounds'][2], VIEWPORT_SPACE)
        self.assertEqual(found['/locations/panes/year'][2], VIEWPORT_SPACE)
        self.assertEqual(found['/locations/detail_bounds/1'][3], [7, 20, 10, 24])
        self.assertEqual(len(found), 10)
        self.assertEqual(list(walk_rectangles({'bounds': [0, 0, 10, 10]}))[0][3], UNSPECIFIED)
        self.assertEqual(list(walk_rectangles({'bounds': [0, 0, True, 10]})), [])

    def test_original_case_includes_source_pointer_back_to_measured_rectangle(self):
        entry = next(row for row in locations(ROOT) if row['edition'] == 'classic'
                     and row['checkpoint'] == 'enable' and row['label'] == 'SCENARIO EDITOR ACTIVATED.')
        self.assertEqual(entry['case'], 'classic-scenario-editor-brush-and-map-topology')
        self.assertEqual(entry['space'], VIEWPORT_SPACE)
        self.assertEqual(entry['repeat'], 2)
        with (ROOT / Path(entry['source'])).open() as source:
            data = json.load(source)
        for part in entry['pointer'].split('/')[1:]:
            data = data[int(part)] if isinstance(data, list) else data[part.replace('~1', '/').replace('~0', '~')]
        self.assertEqual(data, entry['bounds'])

    def test_cli_filters_case_space_and_original_edition(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(['--edition', 'classic', '--space', 'context-menu-origin-top-left',
                                   '--match', 'Zoom to Base', '--summary']), 0)
        result = json.loads(output.getvalue())
        self.assertGreater(result['rectangles'], 0)
        self.assertEqual(result['spaces'], {'context-menu-origin-top-left': result['rectangles']})

    def test_viewport_size_uses_explicit_ancestor_frame_dimensions(self):
        output = {
            'space': VIEWPORT_SPACE, 'size': [1024, 768],
            'trace': [{'locations': {
                'viewport_size': [800, 600],
                'controls': [{'size': [20, 15], 'selected': True,
                              'bounds': [1, 2, 21, 17], 'local_bounds': [0, 0, 20, 15]}],
            }}],
        }
        path = ('trace', 0, 'locations', 'controls', 0)
        state = {'element_state': {'selected': True}}
        self.assertEqual(element_metadata(output, (*path, 'bounds'), VIEWPORT_SPACE),
                         dict(state, viewport_size=[800, 600]))
        self.assertEqual(element_metadata(output, (*path, 'local_bounds'), LOCAL), state)
        self.assertEqual(element_metadata({'size': [20, 15], 'bounds': [1, 2, 21, 17]},
                                          ('bounds',), VIEWPORT_SPACE), {})

    def test_hunter_seeker_editor_picklist_uses_captured_viewport_size(self):
        case = 'original-hunter-seeker-capital-rival-probe-route'
        rows = [row for row in locations(ROOT, ('rectangle', 'point')) if row['case'] == case]
        picker = next(row for row in rows if row['pointer'].endswith('/6/state/presentation/rows/0/bounds'))
        self.assertEqual(picker['bounds'], [201, 270, 801, 286])
        self.assertEqual(picker['space'], VIEWPORT_SPACE)
        self.assertEqual(picker['viewport_size'], [1024, 768])
        self.assertFalse(any(row['space'] == UNSPECIFIED for row in rows if row['kind'] == 'rectangle'))
        native_tile = next(row for row in rows if row['space'] == MAP_TILE)
        self.assertNotIn('viewport_size', native_tile)

    def test_original_fixed_display_menu_and_projection_retain_viewport_dimensions(self):
        expected = {
            ('smacx-gog-2.0-design-workshop-fungicide-tanks.json', '/trace/4/menu/headers/0/bounds'),
            ('smacx-gog-2.0-design-workshop-super-former.json', '/trace/4/menu/headers/0/bounds'),
            ('smacx-gog-2.0-design-workshop-deep-radar.json', '/newly_visible/0/projected_center'),
            ('smac-gog-classic-dogpile-home-slots.json', '/painted_home_match/painted_home/bounds'),
            ('smac-gog-classic-hq-reports.json', '/map_reserves_before/bounds'),
            ('smac-gog-classic-workshop-laser-obsolete.json', '/obsolete_banner/visible_bounds'),
            ('smac-gog-classic-workshop-laser-production.json', '/initial_mineral_income/bounds'),
        }
        found = set()
        for row in locations(ROOT, ('rectangle', 'point')):
            _, _, pointer = row['pointer'].partition('/output')
            key = Path(row['source']).name, pointer
            if key in expected:
                self.assertEqual((row['space'], row['viewport_size']), (VIEWPORT_SPACE, [1024, 768]))
                found.add(key)
        self.assertEqual(found, expected)

    def test_lookup_preserves_original_lock_availability_and_clipping(self):
        output = {
            'space': VIEWPORT_SPACE, 'size': [800, 600],
            'control': {'bounds': [4, 5, 10, 20], 'locked': True, 'enabled': False, 'clipped': True,
                        'opacity': 0, 'disabled': 'automatic'},
        }
        state = element_metadata(output, ('control', 'bounds'), VIEWPORT_SPACE)
        self.assertEqual(state['element_state'], {'locked': True, 'enabled': False, 'clipped': True})
        self.assertEqual(state['viewport_size'], [800, 600])

    def test_paint_and_state_checkpoints_keep_their_own_coordinate_spaces(self):
        data = {'trace': [{'id': 'original-frame', 'paint': {
            'pixel_space': VIEWPORT_SPACE,
            'panel': [12, 24, 48, 52],
            'resource_panel': [10, 20, 50, 55],
            'garrison_sprite': [23, 30, 43, 50],
            'checkbox': [15, 28, 25, 38],
            'painted_button_bounds': {'confirm': [15, 40, 45, 50]},
            'button_local_bounds': {'confirm': [3, 16, 33, 26]},
            'asset_origin': [12, 24],
            'samples': [{'xy': [35, 42], 'gray': 128}],
            'camera': {'target_tile_xy': [19, 67], 'pixel_origin_xy': [-48, 0]},
            'input': {'tile_xy': [20, 68]},
            'native_encounter_xy': [-1, -1],
            'pairs': [19, 67],
        }}]}
        found = {path[-2:]: (kind, phase, space, value)
                 for kind, path, _, phase, space, value in walk_geometry(data, ('rectangle', 'point'))}
        self.assertEqual(found[('paint', 'checkbox')], ('rectangle', 'original-frame', VIEWPORT_SPACE, [15, 28, 25, 38]))
        self.assertEqual(found[('paint', 'resource_panel')][2], VIEWPORT_SPACE)
        self.assertEqual(found[('paint', 'garrison_sprite')][2], VIEWPORT_SPACE)
        self.assertEqual(found[('painted_button_bounds', 'confirm')][2], VIEWPORT_SPACE)
        self.assertEqual(found[('button_local_bounds', 'confirm')][2], LOCAL)
        self.assertEqual(found[('paint', 'asset_origin')][2], VIEWPORT_SPACE)
        self.assertEqual(found[(0, 'xy')][2], VIEWPORT_SPACE)
        self.assertEqual(found[('camera', 'target_tile_xy')][2], MAP_TILE)
        self.assertEqual(found[('camera', 'pixel_origin_xy')][2], CAMERA_PIXEL)
        self.assertEqual(len(found), 10)

    def test_cli_points_report_original_coordinates_and_source_pointer(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(['--kind', 'point', '--space', MAP_TILE, '--match', 'bloom_tile']), 0)
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([row['point'] for row in rows], [[20, 62]])
        self.assertEqual(rows[0]['kind'], 'point')
        self.assertTrue(rows[0]['pointer'].endswith('/ecology_trace/bloom_tile'))

    def test_index_includes_measured_groups_and_direct_native_tile_pairs(self):
        expected = {
            ('smac-gog-classic-social-locations.json', '/trace/1/locations/lower_panel/effect_lines/0'):
                ('rectangle', VIEWPORT_SPACE, [795, 605, 915, 615]),
            ('smac-gog-classic-home-transfer.json', '/trace/27/paint/stock_grid/cells/0'):
                ('rectangle', VIEWPORT_SPACE, [18, 659, 27, 689]),
            ('smac-gog-classic-coastal-elevation.json', '/trace/1/locations/tile/coordinates'):
                ('point', MAP_TILE, [24, 14]),
            ('smacx-gog-2.0-cargo-post-sea-fall.json', '/checkpoints/0/state/cargo_sea_fall_trace/events/0/tiles/0'):
                ('point', MAP_TILE, [72, 50]),
            ('smacx-gog-2.0-first-contact.json', '/checkpoints/5/state/contact_ui/council'):
                ('rectangle', VIEWPORT_SPACE, [896, 474, 1017, 492]),
            ('smacx-gog-2.0-planetary-incoming-governor.json', '/trace/3/paint/vote'):
                ('rectangle', VIEWPORT_SPACE, [269, 656, 756, 676]),
            ('smacx-gog-2.0-planetary-council-elapsed.json', '/calendar/16/prompts/1/paint/second_row'):
                ('rectangle', VIEWPORT_SPACE, [182, 362, 839, 382]),
            ('smacx-gog-2.0-ai-city-growth.json', '/checkpoints/0/state/initial_tile_census/mineral_sites_xy/0'):
                ('point', MAP_TILE, [1, 3]),
            ('smacx-gog-2.0-cargo-post-sea-fall.json', '/checkpoints/1/state/cargo_post_sea_fall_trace/scout_start'):
                ('point', MAP_TILE, [21, 67]),
            ('smac-gog-classic-dogpile-home-slots.json', '/painted_home_match/painted_home/bounds'):
                ('rectangle', VIEWPORT_SPACE, [14, 698, 125, 707]),
            ('smac-gog-classic-dogpile-home-slots.json', '/painted_home_match/world_tile'):
                ('point', MAP_TILE, [8, 48]),
        }
        for entry in locations(ROOT, ('rectangle', 'point')):
            _, _, suffix = entry['pointer'].partition('/output')
            key = (Path(entry['source']).name, suffix)
            if key in expected:
                kind, space, coordinates = expected.pop(key)
                self.assertEqual((entry['kind'], entry['space']), (kind, space))
                self.assertEqual(entry['bounds' if kind == 'rectangle' else 'point'], coordinates)
        self.assertEqual(expected, {})

    def test_original_palette_and_native_window_use_verified_older_spaces(self):
        sources = {
            'map_reserves_before': ('bounds', VIEWPORT_SPACE),
            'initial_mineral_income': ('bounds', VIEWPORT_SPACE),
            'obsolete_banner': ('visible_bounds', VIEWPORT_SPACE),
            'commlink_window': ('bounds', NATIVE),
        }
        rows = [row for row in locations(ROOT)
                if any(row['pointer'].endswith(f'/{key}/{field}') for key, (field, _) in sources.items())]
        self.assertEqual({row['pointer'].split('/')[-2] for row in rows}, set(sources))
        for row in rows:
            self.assertEqual(row['space'], sources[row['pointer'].split('/')[-2]][1])

    def test_painted_label_applies_to_control_plate_and_checkpoint_filter(self):
        observed = {'controls': {'turn': {'bounds': [1, 3, 20, 30],
                                            'label': {'label': 'TURN COMPLETE', 'bounds': [3, 5, 15, 22]}}}}
        self.assertEqual([label for _, label, _, _, _ in walk_rectangles(observed)],
                         ['TURN COMPLETE', 'TURN COMPLETE'])
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(['--case', 'classic-hotseat-dogpile-scenario-hive-start',
                                   '--checkpoint', 'custom-name-draft', '--match', 'name insertion caret']), 0)
        entry, = map(json.loads, output.getvalue().splitlines())
        self.assertEqual(entry['bounds'], [481, 552, 482, 570])
        self.assertEqual(entry['space'], VIEWPORT_SPACE)

    def test_original_tile_table_point_has_the_recorded_column_indices(self):
        entry = next(row for row in locations(ROOT, ('point',))
                     if row['label'] == 'Tile (1,3)' and row['source'].endswith('world-locations.json'))
        self.assertEqual(entry['space'], MAP_TILE)
        self.assertEqual(entry['point'], [1, 3])
        self.assertEqual(entry['fields'], [1, 2])
        table_row = json.loads((ROOT / entry['source']).read_text())
        for part in entry['pointer'].split('/')[1:]:
            table_row = table_row[int(part)] if isinstance(table_row, list) else table_row[part]
        self.assertEqual([table_row[index] for index in entry['fields']], [1, 3])

    def test_original_actor_points_follow_slotted_coordinates_for_every_owner(self):
        rows = [row for row in locations(ROOT, ('point',))
                if row['case'] == 'gaian-citizen-two-opponent-rounds' and row['checkpoint'] == 'first-city'
                and row['source'].endswith('ai-opening-turns.json') and row.get('fields') == ['x', 'y']]
        self.assertEqual(len(rows), 14)
        self.assertEqual(len({row['pointer'] for row in rows}), 14)
        self.assertTrue(all(row['space'] == MAP_TILE for row in rows))
        self.assertEqual({row['label'].split(':')[2] for row in rows if '/bases/' in row['pointer']},
                         {str(player) for player in range(1, 8)})
        self.assertEqual({(row['actor']['kind'], row['actor']['owner_slot']) for row in rows},
                         {(kind, owner) for kind in ('base', 'unit') for owner in range(1, 8)})
        self.assertTrue(all(row['actor']['id'] == row['label'] for row in rows if '/units/' in row['pointer']))

    def test_index_contains_native_withdrawal_slots_and_viewport_projection(self):
        rows = list(locations(ROOT, ('point',)))
        scout = next(row for row in rows if row['source'].endswith('ai-hive-pact-withdrawal.json')
                     and row['checkpoint'] == 'operations-notice' and row['pointer'].endswith('/units/1/position'))
        self.assertEqual((scout['point'], scout['space']), ([1, 3], MAP_TILE))
        self.assertEqual(scout['actor']['kind'], 'unit')
        self.assertEqual(scout['actor']['native_slot'], 1)
        exposed = next(row for row in rows if row['source'] == scout['source']
                       and row['checkpoint'] == 'operations-notice' and row['pointer'].endswith('/tiles/exposed'))
        self.assertEqual((exposed['point'], exposed['space'], exposed['fields']), ([18, 66], MAP_TILE, ['x', 'y']))
        radar = [row for row in rows if row['source'].endswith('design-workshop-deep-radar.json')
                 and row['pointer'].endswith('/projected_center')]
        self.assertEqual([row['space'] for row in radar], [VIEWPORT_SPACE] * 7)

    def test_original_named_paint_and_grouped_borders_are_indexed(self):
        observed = {'space': VIEWPORT_SPACE, 'trace': [{'id': 'notice', 'paint': {
            'ok': [120, 54, 155, 63],
            'frames': {'caption': [112, 17, 191, 42], 'top-frame-stroke': [112, 17, 191, 18]},
            'rows': [{'separator': [116, 44, 164, 45]}],
            'world': {'costs': [112, 17, 191, 18]},
        }}]}
        found = {path[-1]: bounds for path, _, _, _, bounds in walk_rectangles(observed)}
        self.assertEqual(found, {'ok': [120, 54, 155, 63], 'caption': [112, 17, 191, 42],
                                 'top-frame-stroke': [112, 17, 191, 18], 'separator': [116, 44, 164, 45]})

    def test_original_terraform_menu_subtree_uses_the_observed_viewport(self):
        entries = [row for row in locations(ROOT) if row['source'].endswith('design-workshop-fungicide-tanks.json')]
        rows = [row for row in entries if '/menu/child/rows/' in row['pointer']]
        target = [row for row in entries if '/remove_fungus/' in row['pointer']]
        self.assertEqual((len(rows), len(target)), (108, 6))
        self.assertTrue(all(row['space'] == VIEWPORT_SPACE and row['checkpoint'] == 'terraform-menu'
                            for row in rows + target))
        self.assertTrue(all(row['label'].startswith('REMOVE FUNGUS') for row in target))

    def test_location_cli_filters_original_actor_kind_and_owner(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(['--case', 'original-energy-market-approve', '--checkpoint', 'opening',
                                   '--actor-kind', 'unit', '--owner-slot', '1']), 0)
        entry, = map(json.loads, output.getvalue().splitlines())
        self.assertEqual(entry['actor'], {'kind': 'unit', 'native_slot': 0, 'owner_slot': 1,
                                          'prototype_name': 'Scout Patrol'})
        self.assertEqual((entry['point'], entry['fields']), ([19, 67], ['x', 'y']))
        self.assertTrue(entry['pointer'].endswith('/units/0'))

    def test_original_actor_details_follow_native_xy_arrays(self):
        observed = {'bases': [{'owner': 5, 'slot': 2, 'xy': [28, 12]}]}
        (kind, path, _, _, space, point), = walk_geometry(observed, ('point',))
        self.assertEqual((kind, space, point), ('point', MAP_TILE, [28, 12]))
        self.assertEqual(path, ('bases', 0, 'xy'))
        self.assertEqual(actor_details(observed, path), {'kind': 'base', 'native_slot': 2, 'owner_slot': 5})

    def test_original_location_includes_visibility_and_selection_of_its_widget(self):
        source = 'original-datalinks-content-and-hud-registry'
        rows = [row for row in locations(ROOT) if row['case'] == source
                and '/lower_hud_widgets/' in row['pointer'] and row['pointer'].endswith('/viewport_bounds')]
        hidden = next(row for row in rows if row['checkpoint'] == 'first-city-map' and row['label'] == 'category-0-2')
        selected = next(row for row in rows if row['checkpoint'] == 'datalinks-open' and row['label'] == 'ALL CATEGORIES')
        self.assertFalse(hidden['element_state']['subtree_visible'])
        self.assertEqual(selected['element_state'], {'local_visible': True, 'subtree_visible': True, 'selected': True})
        self.assertEqual(hidden['bounds'], selected['bounds'])


    def test_locations_have_council_boundary_and_calendar_checkpoints(self):
        case = 'original-council-trade-retry-nineteen-versus-twenty-years'
        checks = (
            ('2121-ballot', '/boundary/8/council_window/viewport_bounds'),
            ('MY2120', '/calendar/17/turn_button'),
        )
        for checkpoint, suffix in checks:
            with self.subTest(checkpoint=checkpoint):
                output = StringIO()
                with redirect_stdout(output):
                    self.assertEqual(main(['--case', case, '--checkpoint', checkpoint]), 0)
                entries = [json.loads(row) for row in output.getvalue().splitlines()]
                self.assertTrue(all(row['checkpoint'] == checkpoint for row in entries))
                self.assertTrue(any(row['space'] == VIEWPORT_SPACE and row['pointer'].endswith(suffix)
                                    for row in entries))


if __name__ == '__main__':
    unittest.main()
