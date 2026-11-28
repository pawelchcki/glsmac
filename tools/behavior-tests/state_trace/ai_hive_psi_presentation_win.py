"""Synchronize original Hive psi combat frames with verified native events."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_hive_psi_attack_win as psi
import ai_turn_order_win as turn


CAMERA = 0x009156B0 + 0x1DD98


class PresentationObserver(psi.PsiObserver):
    def __init__(self, output, frames):
        super().__init__(output)
        self.frames = frames
        self.markers = set()

    def emit(self, kind, **fields):
        super().emit(kind, **fields)
        if kind == 'battle-fight' and fields['option'] == 1:
            marker = 'commit-entry'
        elif kind == 'vehicle-remove':
            marker = 'remove-entry'
        elif kind == 'enemy-turn' and fields['faction'] == 3:
            marker = 'next-rival-entry'
        else:
            return
        if marker in self.markers:
            raise RuntimeError('Original psi frame marker occurred more than once')
        self.markers.add(marker)
        pending = self.frames / f'{marker}.tmp'
        pending.write_text(json.dumps({'event_index': self.event_count - 3,
                                       'camera': struct.unpack('<11i', self.read(CAMERA, 44))}))
        pending.replace(self.frames / f'{marker}.json')
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if (self.frames / f'{marker}.ack').is_file():
                return
            time.sleep(.02)
        raise RuntimeError('Original event frame was not captured before the deadline')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if (exe.stat().st_size != turn.EXECUTABLE_SIZE
            or hashlib.sha256(exe.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256):
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        PresentationObserver(output, args.events.parent).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
