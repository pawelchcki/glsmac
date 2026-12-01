#!/usr/bin/env python3
"""Measure the original compact Workshop intrinsic design Apply warning."""

import argparse
from hashlib import sha256
from pathlib import Path
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_workshop_rename_original as rename


CASES = Path(__file__).with_name('cases') / 'crossfire-workshop-duplicate-apply.json'
PAINT = rename.PAINT
COMPACT = rename.COMPACT
BASE = rename.base
DIALOG = rename.dialog


def warning_paint(reader):
    image, vision = reader.image, reader.ocr
    frame = DIALOG.dialog_outline(image, (139, 201, 661, 401))
    reader.elements.append(PAINT.paint.element('alert', 'dialog', 'Intrinsic design', frame, 'painted-outline'))
    reader.add('title-panel', 'panel', 'Heading', (147, 207, 653, 232),
               {DIALOG.OUTLINE}, 'painted-frame', 'alert')
    reader.glyph('title', 'OPERATIONS DIRECTOR', (305, 211, 490, 229), DIALOG.BLUE, 'title-panel', verify=True)
    reader.add('portrait', 'image', 'Operations Director illustration', (149, 234, 354, 363),
               {(30, 53, 30)}, 'painted-frame', 'alert')
    reader.add('message', 'panel', 'Intrinsic unit message', (351, 235, 653, 280),
               {DIALOG.OUTLINE}, 'painted-frame', 'alert')
    prefix = COMPACT.text(image, vision, (354, 240, 474, 257), {DIALOG.BLUE})
    if not prefix['label'].startswith('INTRINSIC UNIT TYPES'):
        raise COMPACT.VisionError('Original intrinsic-design warning text is absent')
    reader.glyph('message-line-1', 'INTRINSIC UNIT TYPES (E.G. "SCOUT PATROL") CANNOT',
                 (354, 239, 646, 257), DIALOG.BLUE, 'message')
    reader.glyph('message-line-2', 'BE RENAMED.', (354, 257, 642, 275),
                 DIALOG.BLUE, 'message', verify=True)
    reader.button('alert-ok', 'OK', (152, 369, 647, 389), 'alert', verify=True)


def observe(driver, vision, image, step, baseline, name, original_draft):
    view = step['view']
    if view not in ('duplicate', 'intrinsic'):
        return rename.observe(driver, vision, image, step, baseline, name, original_draft)
    state = BASE.STOCK.live_state(driver)
    if state['world'] != baseline['world'] or state['prototypes'] != baseline['prototypes']:
        raise ProtocolError('Original intrinsic design action changed world or installed prototype state')
    warning = view == 'duplicate'
    draft = dict(original_draft, custom_name=name) if warning else dict(original_draft, slot=2)
    if (state['workshop_open'], state['modal_state'], state['draft']) != (True, 2 if warning else 1, draft):
        raise COMPACT.VisionError('Waiting for the original Apply warning or intrinsic slot')
    reader = PAINT.Painter(image, vision)
    if warning:
        warning_paint(reader)
    else:
        reader.glyph('intrinsic-name', 'SCOUT PATROL', (304, 27, 503, 57), PAINT.TEXT, None, verify=True)
        cost = BASE.STOCK.read_quote(BASE.layout.BodyFrame(image), vision)
        if cost != 8:
            raise COMPACT.VisionError('The original intrinsic Scout Patrol quote differs')
        reader.glyph('intrinsic-quote', 'COST: 8', (345, 54, 468, 76), PAINT.TEXT, None)
    return {'modal_state': state['modal_state'], 'draft': state['draft'], 'paint': {'elements': reader.elements}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True, type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('Expected the original compact Workshop duplicate Apply route')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='compact-workshop-duplicate-apply-', dir=args.artifacts))
    metadata, output = rename.capture(args, case, folder, observe)
    digest = sha256(Path(__file__).read_bytes() + CASES.read_bytes() + Path(rename.__file__).read_bytes()
                    + Path(BASE.__file__).read_bytes() + COMPACT.fingerprint().encode()
                    + DIALOG.fingerprint().encode()).hexdigest()
    write_response(dict(metadata, adapter_sha256=digest),
                   [{'id': case['id'], 'status': 'ok', 'output': output}])


if __name__ == '__main__':
    main()
