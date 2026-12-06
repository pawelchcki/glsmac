"""Classic map fixtures for the shared bounded instruction runner."""
from classic_smac import combat as layout
from combat_tactical.checkpoints import Checkpoints, FRAME, SENTINEL, SP, TILES, table, word
from original import ProbeError

VEHICLES = layout.VEHICLES
DESIGNS = layout.PROTOTYPES
CHASSIS = layout.CHASSIS_TRIAD
STRIDE = layout.RECORD_SIZE


def map_data(width, height, tiles, wrap=False):
    if len(tiles) != width // 2 * height * 44:
        raise ProbeError("tile fixture size disagrees with dimensions")
    return [(layout.MAP_DIMENSIONS, word(width)), (layout.MAP_DIMENSIONS + 4, word(height)),
            (layout.MAP_HALF_WIDTH, word(width // 2)), (0x9B8B14, word(int(not wrap))),
            (layout.MAP_POINTER, word(TILES)), (TILES, tiles)]
