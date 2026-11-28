#!/usr/bin/env python3
"""Record painted classic city Tour, management and production controls."""

import argparse
from collections import Counter
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import first_city_locations_original as city
from ui import map_hud_locations_original as hud
from ui import production_picker_locations_original as picker
from ui import save_load_locations_original as paint, spatial
from ui.vision import MenuVision, VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-city-production-locations.json'
LANDING_RECORD = HERE / 'observations/smac-gog-classic-landing-locations.json'
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
BASE_NAME = "GAIA'S LANDING"
OPTIONS = ('SCOUT PATROL', 'COLONY POD', 'FORMERS', 'STOCKPILE ENERGY', 'THE WEATHER PARADIGM')
UPPER_CONTROLS = (
    ('governor-explore', (177, 70, 293, 94), city.ORANGE_FACE),
    ('governor-discover', (292, 70, 407, 94), city.ORANGE_FACE),
    ('governor-previous', (406, 70, 429, 94), city.GOVERNOR_ARROW),
    ('governor', (428, 70, 596, 94), city.GOVERNOR_FACE),
    ('governor-next', (595, 70, 619, 94), city.GOVERNOR_ARROW),
    ('governor-build', (618, 70, 734, 94), city.ORANGE_FACE),
    ('governor-conquer', (733, 70, 849, 94), city.ORANGE_FACE),
    ('resource-tab', (316, 296, 447, 322), city.BUTTON),
    ('support-tab', (446, 296, 577, 322), city.BUTTON),
    ('psych-tab', (577, 296, 708, 322), city.BUTTON),
    ('rename', (277, 511, 519, 537), city.BUTTON),
    ('ok', (528, 511, 772, 537), city.BUTTON),
)
LOWER_CONTROLS = (
    ('previous-base', (266, 582, 293, 621), city.BUTTON),
    ('next-base', (733, 582, 759, 621), city.BUTTON),
    ('queue', (140, 571, 240, 599), city.BUTTON),
    ('change-production', (138, 712, 239, 735), city.BUTTON),
    ('hurry-production', (138, 734, 239, 760), city.BUTTON),
)
PANES = (
    ('nutrients-pane', (175, 96, 314, 254), {city.OUTLINE}),
    ('commerce-pane', (175, 253, 314, 451), {city.OUTLINE}),
    ('mission-pane', (175, 450, 314, 509), {city.OUTLINE}),
    ('facilities-pane', (709, 96, 850, 324), {city.OUTLINE}),
    ('resource-pane', (315, 323, 849, 414), {city.OUTLINE}),
    ('allocation-pane', (315, 416, 849, 509), {city.OUTLINE}),
    ('city-title-frame', (265, 581, 760, 622), {city.OUTLINE}),
)


def glyph(image, ocr, box, color, expected):
    label = paint.text(image, box, color, ocr).replace('’', "'")
    if label != expected:
        raise VisionError(f'classic original read {label!r}, expected {expected!r}')
    return {'label': label, 'bounds': paint.bounds(image, box, {color})}


def city_view(image, ocr, tour=False):
    title = glyph(image, ocr, (396, 585, 633, 618), city.TITLE, BASE_NAME)
    controls = {name: paint.bounds(image, box, colors)
                for name, box, colors in (*UPPER_CONTROLS, *(LOWER_CONTROLS[:3] if tour else LOWER_CONTROLS))}
    pane_bounds = {name: paint.bounds(image, box, colors) for name, box, colors in PANES}
    selected = [label for label, x in (('resource-tab', 321), ('support-tab', 453), ('psych-tab', 584))
                if image.getpixel((x, 306)) in city.SELECTED_TAB]
    if selected != ['resource-tab']:
        raise VisionError('classic city resource tab is not highlighted')
    if tour:
        guide = {
            'message_bounds': paint.bounds(image, (15, 664, 627, 717), {BLUE, (132, 192, 200)}),
            'connector_bounds': paint.bounds(image, (275, 75, 558, 654), {(116, 192, 160)}),
            'buttons': {
                'tour': landing.button(image, ocr, paint, (18, 721, 324, 747), (130, 727, 225, 745), 'TOUR'),
                'tour-close': landing.button(image, ocr, paint, (326, 721, 627, 747), (427, 727, 517, 745), 'CLOSE'),
            },
        }
        return {'view': 'city-tour', 'title': title, 'controls': controls, 'panes': pane_bounds,
                'selected_tab': selected[0], 'guide': guide}
    if sum(pixel == (116, 192, 160) for pixel in image.crop((275, 75, 558, 540)).getdata()) > 600:
        raise VisionError('classic city still displays the Tour connector')
    project = glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), 'FORMERS')
    for name, area, palette in (
        ('production-pane', (4, 567, 136, 762), {city.OUTLINE}),
        ('queue-pane', (139, 570, 242, 713), {city.OUTLINE, city.INSET}),
        ('inhabitants-frame', (265, 623, 759, 680), {city.OUTLINE}),
        ('unit-stack-frame', (242, 698, 766, 764), {city.OUTLINE}),
        ('forces-supported-pane', (782, 569, 1018, 764), {city.OUTLINE}),
    ):
        pane_bounds[name] = paint.bounds(image, area, palette)
    queue_rows = [paint.bounds(image, (147, top, 234, top + 14), {(36, 91, 110)})
                  for top in range(600, 699, 14)]
    return {'view': 'city', 'title': title, 'controls': controls, 'panes': pane_bounds,
            'selected_tab': selected[0], 'project': project, 'queue_rows': queue_rows}


def option_labels(image, ocr):
    cards = []
    for index, expected in enumerate(OPTIONS):
        left = 175 + index * 135
        region = (left + 2, 73, left + 133, 91)
        colors = Counter(pixel for pixel in image.crop(region).getdata() if pixel in picker.TITLE_COLORS)
        if len(colors) != 1:
            raise VisionError('classic production card has ambiguous title paint')
        color = next(iter(colors))
        crop = image.crop(region)
        mask = ocr.Image.new('L', crop.size, 255)
        mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
        mask = ocr.ImageOps.expand(mask.crop(mask.point(lambda value: 255 - value).getbbox()), 7, 255)
        labels = [ocr.text(mask.resize((mask.width * 2, mask.height * 2), method))
                  for method in (ocr.Image.Resampling.NEAREST, ocr.Image.Resampling.LANCZOS)]
        if labels != [expected, expected]:
            raise VisionError(f'classic original card label reads {labels!r}')
        cards.append({'id': labels[0].lower().removeprefix('the ').replace(' ', '-'), 'label': labels[0]})
    return cards


def production_view(image, ocr, focus):
    cards, focused = picker.painted_cards(image, option_labels(image, ocr))
    if focused != [focus]:
        raise VisionError('classic production focus has not settled')
    buttons = {}
    for identity, box in picker.FOOTER:
        measure = paint.bounds(image, box, spatial.CONTROL_FILL)
        left, top, right, bottom = measure
        ink = glyph(image, ocr, (left + 4, top + 3, right - 4, bottom - 3), BLACK, identity.upper())
        buttons[identity] = {'bounds': measure, 'label': ink}
    return {'view': 'production-picker', 'selected_index': focused[0], 'cards': cards, 'buttons': buttons,
            'frame_bounds': paint.bounds(image, (175, 68, 850, 500), picker.CARD_EDGE)}


def allowed_click(previous, name):
    if previous['view'] == 'city-tour':
        return previous['guide']['buttons'][name]['plate_bounds']
    if previous['view'] == 'city':
        return previous['controls'][name]
    if name in previous['buttons']:
        return previous['buttons'][name]['bounds']
    card, = [item for item in previous['cards'] if item['option'] and item['option']['id'] == name]
    return card['bounds']


def capture(driver, ocr, directory, config):
    prefix = landing.capture(driver, ocr, directory, paint, hud)
    older, = read_json(LANDING_RECORD)['observations']
    if older['id'] != config['landing_prefix'] or canonical(prefix) != canonical(older['output']):
        raise ProtocolError('fresh classic first-city landing prefix differs from its independent evidence')
    trace = []
    for action in config['actions']:
        identity = action['id']
        if 'key' in action:
            driver.key(action['key'])
        else:
            x, y = action['click']
            left, top, right, bottom = allowed_click(trace[-1]['locations'], action['control'])
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError('original classic city click is outside the independently measured target')
            driver.click(x, y)
        if identity.startswith('production-') and identity != 'production-cancel':
            index = 3 if identity == 'production-focus-energy' else 2
            read = lambda image: production_view(image, ocr, index)
        elif identity == 'city-close':
            read = lambda image: {'view': 'map', **landing.read_map(image, ocr, paint, hud)}
        else:
            read = lambda image: city_view(image, ocr, tour=identity == 'city-tour')
        result = landing.settled(driver, ocr, directory / f'{identity}.png', read)
        trace.append({'action': action, 'locations': result})
    return {'prefix': prefix, 'trace': trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared classic city production case')
    case, = request['cases']
    paths = (Path(__file__), CASES, LANDING_RECORD, *(Path(dependency.__file__) for dependency in
                                                     (landing, classic, city, hud, picker, paint, spatial)))
    digest = hashlib.sha256(b''.join(path.read_bytes() for path in paths)).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-city-', dir=args.artifacts))
    print(f'Private original classic city captures: {directory}', file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = MenuVision()
        close.callback(ocr.close)
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        result = capture(driver, ocr, directory, case['input'])
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=digest, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    main()
