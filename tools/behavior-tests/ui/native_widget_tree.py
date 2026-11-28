"""Read the registered Win child tree in the pinned original SMACX executable."""

import struct

from protocol import ProtocolError


WIN_VISIBLE = 0x9C
WIN_PARENT = 0xC4
WIN_RECT = 0x13C
WIN_CHILDREN = 0x1A4
WIN_CHILD_COUNT = 0x3FC
WIN_CHILD_CAPACITY = (WIN_CHILD_COUNT - WIN_CHILDREN) // 4


def viewport_bounds(bounds, parent_origin):
    x, y = parent_origin
    left, top, right, bottom = bounds
    return [left + x, top + y, right + x, bottom + y]


def collect(memory, root, identify):
    """Read the array in native index order and normalize a rooted subtree."""
    entries = []
    addresses = set()
    identities = set()

    def visit(address, parent_address, parent, index, depth):
        if not address or address in addresses or len(addresses) >= 1024 or depth > 64:
            raise ProtocolError('Invalid or repeated original Win child registration')
        if parent is not None and memory.word(address + WIN_PARENT) != parent_address:
            raise ProtocolError('Original Win child disagrees with its registered parent')
        addresses.add(address)
        parent_id = parent['id'] if parent is not None else None
        role = identify(address, parent_id, index)
        if role is None:
            role = (f'{parent_id}/child-{index}', 'native-win')
        identity, kind = role
        if identity in identities:
            raise ProtocolError('Duplicate normalized original Win identity')
        identities.add(identity)

        child_count = memory.word(address + WIN_CHILD_COUNT)
        if not 0 <= child_count <= WIN_CHILD_CAPACITY:
            raise ProtocolError('Original Win child count exceeds its registry capacity')
        local_visible = bool(memory.word(address + WIN_VISIBLE) & 1)
        local = list(struct.unpack('<iiii', memory.read(address + WIN_RECT, 16)))
        origin = parent['viewport_bounds'][:2] if parent is not None else (0, 0)
        entry = {
            'id': identity, 'kind': kind, 'parent': parent_id,
            'registry_index': index, 'child_count': child_count,
            'local_visible': local_visible,
            'subtree_visible': local_visible and (parent is None or parent['subtree_visible']),
            'local_bounds': local, 'viewport_bounds': viewport_bounds(local, origin),
        }
        entries.append(entry)
        for child_index in range(child_count):
            child = memory.word(address + WIN_CHILDREN + child_index * 4)
            visit(child, address, entry, child_index, depth + 1)

    visit(root, None, None, None, 0)
    return entries
