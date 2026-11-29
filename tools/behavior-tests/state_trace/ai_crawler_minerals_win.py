"""Observe the original Crawler resource selector along its native route."""

import argparse
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_supply_crawler_win as prior


CONVOY_SELECTOR_OFFSET = 38


class MineralObserver(prior.CrawlerObserver):
    def actor(self):
        state = super().actor()
        state['convoy_selector'] = self.read(self.unit_position + CONVOY_SELECTOR_OFFSET, 1)[0]
        return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    binary = args.executable
    if (binary.stat().st_size != prior.turn.EXECUTABLE_SIZE
            or hashlib.sha256(binary.read_bytes()).hexdigest() != prior.turn.EXECUTABLE_SHA256):
        raise RuntimeError('Unsupported original Crawler mineral executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        MineralObserver(output).run(binary, args.arm, args.stop)


if __name__ == '__main__':
    main()
