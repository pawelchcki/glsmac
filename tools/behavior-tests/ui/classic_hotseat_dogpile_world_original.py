#!/usr/bin/env python3
"""Read original Classic world locations during the verified Dogpile round."""

import argparse
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import struct
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hotseat_dogpile_round_original as round_probe


HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases/classic-hotseat-dogpile-world.json'
PRIOR = HERE / 'observations/smac-gog-classic-hotseat-dogpile-round.json'
ORIGINAL_IMAGE_BASE = 0x00400000
BASE_TABLE, BASE_STRIDE, BASE_COUNT = 0x0096F1B0, 304, 0x00959FD4
UNIT_TABLE, UNIT_STRIDE, UNIT_COUNT = 0x009951B0, 52, 0x00959FD0
PROTOTYPE_TABLE, PROTOTYPE_STRIDE = 0x009B01E8, 52
MAP_WIDTH, MAP_HEIGHT, MAP_POINTER = 0x009B8AF8, 0x009B8AFC, 0x009B9594
TILE_BYTES = 44
TILE_COLUMNS = ['x', 'y', 'items', 'landmarks']
POINT_NAMES = ('hive-map-ready', 'spartan-objectives-closed')
LATER_POINT = 'second-hive-incoming-call'
BASE_PRESENT = 1
UNIT_PRESENT = 2


def owned_process(driver):
    prefix = ('WINEPREFIX=' + driver.env['WINEPREFIX']).encode()
    candidates = []
    for entry in Path('/proc').iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            if (entry.stat().st_uid == os.getuid()
                    and (entry / 'comm').read_text().strip().casefold() == driver.executable.name.casefold()
                    and prefix in (entry / 'environ').read_bytes().split(b'\0')):
                candidates.append(entry)
        except (OSError, UnicodeError):
            continue
    if len(candidates) != 1:
        raise ProtocolError('expected one original Classic process in the private Wine prefix')
    return candidates[0]


class ClassicMemory:
    def __init__(self, driver):
        process = owned_process(driver)
        mappings = [line.split(maxsplit=5) for line in (process / 'maps').read_text().splitlines()]
        headers = [row for row in mappings
                   if len(row) == 6 and row[2] == '00000000' and row[5] == str(driver.executable)]
        if len(headers) != 1:
            raise ProtocolError('original Classic image mapping is absent or ambiguous')
        self.image_base = int(headers[0][0].split('-')[0], 16)
        self.data = [tuple(int(value, 16) for value in row[0].split('-'))
                     for row in mappings if 'r' in row[1] and 'w' in row[1]]
        self.stream = (process / 'mem').open('rb', buffering=0)
        if os.pread(self.stream.fileno(), 2, self.image_base) != b'MZ':
            self.close()
            raise ProtocolError('original Classic image header differs')

    def close(self):
        self.stream.close()

    def read(self, address, size):
        if not 0 < size <= 512 or not any(start <= address and address + size <= end for start, end in self.data):
            raise ProtocolError('original Classic read is outside its owned mapped data')
        result = os.pread(self.stream.fileno(), size, address)
        if len(result) != size:
            raise ProtocolError('original Classic data read was incomplete')
        return result

    def image(self, address, size):
        return self.read(self.image_base + address - ORIGINAL_IMAGE_BASE, size)

    def word(self, address):
        return struct.unpack('<I', self.image(address, 4))[0]


def name(raw):
    text, marker, _ = raw.partition(b'\0')
    if not marker or not text or any(value < 32 or value == 127 for value in text):
        raise ProtocolError('original Classic actor name is malformed')
    return text.decode('cp1252')


def tile_offset(x, y, width, height):
    if not (0 <= x < width and 0 <= y < height and (x + y) % 2 == 0):
        raise ProtocolError('original Classic actor lies outside the staggered map')
    return ((width // 2) * y + x // 2) * TILE_BYTES


def read_locations(memory):
    width, height = memory.word(MAP_WIDTH), memory.word(MAP_HEIGHT)
    base_count, unit_count = memory.word(BASE_COUNT), memory.word(UNIT_COUNT)
    pointer = memory.word(MAP_POINTER)
    if (width, height) != (64, 64) or not (1 <= base_count <= 512 and 1 <= unit_count <= 2048 and pointer):
        raise ProtocolError('original Dogpile native map dimensions or actor counts differ')
    half_width = width // 2
    tile_count = half_width * height
    tiles = []
    for start in range(0, tile_count, 11):
        count = min(11, tile_count - start)
        block = memory.read(pointer + start * TILE_BYTES, count * TILE_BYTES)
        for index in range(count):
            y, column = divmod(start + index, half_width)
            items, landmarks = struct.unpack_from('<II', block, index * TILE_BYTES + 8)
            tiles.append([column * 2 + y % 2, y, items, landmarks])

    bases = []
    for slot in range(base_count):
        raw = memory.image(BASE_TABLE + BASE_STRIDE * slot, BASE_STRIDE)
        x, y, owner, population = struct.unpack_from('<hhBxB', raw)
        if not 1 <= owner <= 7 or not 1 <= population <= 127:
            raise ProtocolError('original Classic base owner or population differs')
        bases.append({'id': f'classic-base:{slot}', 'native_slot': slot, 'owner': owner,
                      'x': x, 'y': y, 'name': name(raw[19:43]), 'population': population,
                      'tile_offset_bytes': tile_offset(x, y, width, height)})

    units = []
    designs = {}
    for slot in range(unit_count):
        raw = memory.image(UNIT_TABLE + UNIT_STRIDE * slot, UNIT_STRIDE)
        x, y = struct.unpack_from('<hh', raw)
        prototype, home = struct.unpack_from('<hh', raw, 10)
        owner = raw[14]
        if not (0 <= owner <= 7 and 0 <= prototype < 512 and -1 <= home < 512):
            raise ProtocolError('original Classic actor owner, prototype or home slot differs')
        if prototype not in designs:
            designs[prototype] = name(memory.image(PROTOTYPE_TABLE + PROTOTYPE_STRIDE * prototype, 32))
        units.append({'id': f'classic-unit:{slot}', 'native_slot': slot, 'owner': owner,
                      'x': x, 'y': y, 'name': designs[prototype], 'prototype_id': prototype, 'home_slot': home,
                      'raw_damage': raw[16], 'raw_order': raw[17], 'raw_moves_spent': raw[40],
                      'tile_offset_bytes': tile_offset(x, y, width, height)})

    checks = {}
    for kind, actors, flag in (('bases', bases, BASE_PRESENT), ('units', units, UNIT_PRESENT)):
        roster = {actor['tile_offset_bytes'] for actor in actors}
        flagged = {index * TILE_BYTES for index, tile in enumerate(tiles) if tile[2] & flag}
        checks[kind] = {'actors': len(actors), 'matched_tiles': len(roster & flagged),
                        'actor_tiles_without_flag': sorted(roster - flagged),
                        'flagged_tiles_without_actor': sorted(flagged - roster)}

    if (base_count, unit_count, pointer) != (memory.word(BASE_COUNT), memory.word(UNIT_COUNT), memory.word(MAP_POINTER)):
        raise ProtocolError('original Classic roster or map moved during location capture')
    players = [{'id': slot, 'base_ids': [entry['id'] for entry in bases if entry['owner'] == slot],
                'unit_ids': [entry['id'] for entry in units if entry['owner'] == slot]} for slot in range(1, 8)]
    return {'map': {'width': width, 'height': height, 'tile_record_bytes': TILE_BYTES,
                    'tile_columns': TILE_COLUMNS, 'tiles': tiles},
            'players': players, 'bases': bases, 'units': units,
            'neutral_unit_ids': [entry['id'] for entry in units if entry['owner'] == 0], 'checks': checks}


class DogpileWorldDriver(round_probe.classic.ClassicDriver):
    def __init__(self, assets, wine, directory):
        super().__init__(assets, wine, directory)
        self.worlds = {}
        self.matches = {}

    def snapshot(self, path):
        super().snapshot(path)
        stage = path.stem
        if stage in (*POINT_NAMES, LATER_POINT):
            memory = ClassicMemory(self)
            try:
                observed = read_locations(memory)
            finally:
                memory.close()
            self.matches[stage] = observed == self.worlds.get(stage)
            self.worlds[stage] = observed


def capture(driver, ocr, directory, config):
    previous = read_json(round_probe.CASES)
    initial, = previous['cases']
    expected = validate_observations(read_json(PRIOR), previous)[config['prefix']]
    round_readback = round_probe.capture(driver, ocr, directory, initial['input'])
    if canonical(round_readback) != canonical(expected):
        raise ProtocolError('world capture differs from the verified original Dogpile round')
    if set(driver.matches) != {*POINT_NAMES, LATER_POINT} or not all(driver.matches.values()):
        raise ProtocolError('original Classic native locations did not settle during matching viewport observations')
    later = driver.worlds[LATER_POINT]
    (directory / 'private-next-hive-world.json').write_text(canonical(later) + '\n')
    prior = driver.worlds[POINT_NAMES[-1]]

    def positions(state, owner):
        return sorted((actor['prototype_id'], actor['x'], actor['y'])
                      for actor in state['units'] if actor['owner'] == owner)

    return {'prefix': config['prefix'], 'prefix_checkpoints': len(round_readback['trace']),
            'scenario_sha256': expected['scenario_sha256'],
            'checkpoints': [{'id': stage, 'state': driver.worlds[stage]} for stage in POINT_NAMES],
            'next_hive_comparison': {'id': LATER_POINT, 'bases_unchanged': later['bases'] == prior['bases'],
                                     'unit_positions_unchanged': {str(owner): positions(prior, owner) == positions(later, owner)
                                                                  for owner in (2, 5, 6)}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError('expected the declared original Classic world case')
    case, = request['cases']
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='classic-dogpile-world-', dir=args.artifacts))
    source_paths = (Path(__file__), CASES, PRIOR, Path(round_probe.__file__))
    fingerprint = hashlib.sha256(b''.join(path.read_bytes() for path in source_paths)).hexdigest()
    with ExitStack() as close:
        ocr = round_probe.MenuVision()
        close.callback(ocr.close)
        driver = DogpileWorldDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        observed = capture(driver, ocr, directory, case['input'])
        (directory / 'world-observations.json').write_text(canonical(observed) + '\n')
        metadata = dict(driver.metadata, contract=case['algorithm'], adapter_sha256=fingerprint,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{'id': case['id'], 'status': 'ok', 'output': observed}])


if __name__ == '__main__':
    main()
