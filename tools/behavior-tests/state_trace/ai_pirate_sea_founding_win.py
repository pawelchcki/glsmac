"""Observe the original Pirate escape pod's route, founding, and slot compaction."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_base_decisions_win as production
import ai_rival_founding_win as founding
import ai_rival_movement_win as movement


debug = founding.turn
OWNER = 7
POD = 21
GUNSHIP = 22
SLOT = 6
PORT = (2, 76)
SITE = (37, 75)
BUILD_RETURN = 0x0056FE72
BASE_RETURN = 0x004C9875
REMOVE_RETURN = 0x004C993B


class SeaFoundingObserver(founding.FoundingObserver):
    def counts(self):
        return dict(turn=self.word(debug.CURRENT_TURN), active=self.word(debug.ACTIVE_FACTION),
                    base_count=self.word(founding.BASE_COUNT), unit_count=self.word(founding.UNIT_COUNT))

    def sample(self, *, removed=False):
        state = self.unit(SLOT)
        prototype = GUNSHIP if removed else POD
        if (state['owner'], state['prototype_id'], state['home_native_slot']) != (OWNER, prototype, -1):
            raise RuntimeError('Original sea founding lost its owned Pod or verified post-removal Gunship slot')
        raw = self.read(debug.UNIT_TABLE + debug.UNIT_STRIDE * SLOT, debug.UNIT_STRIDE)
        return dict(state, spent=raw[40], order=raw[17])

    def arm(self, slot):
        initial = self.sample()
        if (slot != SLOT or (initial['x'], initial['y']) != PORT or self.word(debug.CURRENT_TURN) != 1
                or self.read(0x00400000, 2) != b'MZ' or self.read(production.HUMAN_MASK, 1) != b'\x02'
                or self.word(founding.BASE_COUNT) != 7 or self.word(founding.UNIT_COUNT) != 8):
            raise RuntimeError('Original sea founding observer armed outside the declared opening')
        edges = ((movement.ENEMY_VEHICLE_RETURN, movement.ENEMY_VEHICLE), (BUILD_RETURN, founding.ACTION_BUILD),
                 (BASE_RETURN, founding.BASE_INIT), (REMOVE_RETURN, founding.VEH_KILL))
        for returned, target in edges:
            instruction = self.read(returned - 5, 5)
            if instruction[0] != 0xE8 or returned + struct.unpack_from('<i', instruction, 1)[0] != target:
                raise RuntimeError('Original sea founding call edge did not match the pinned call site')
        for returned, (_, opcode, offset) in movement.WRITES.items():
            instruction = opcode + struct.pack('<I', debug.UNIT_TABLE + offset)
            if self.read(returned - len(instruction), len(instruction)) != instruction:
                raise RuntimeError('Original sea founding coordinate stores changed')
        self.vehicle_stack = None
        self.build_stack = None
        self.base_stack = None
        self.remove_stack = None
        self.base_created = False
        self.removed = False
        hooks = (movement.ENEMY_VEHICLE, founding.ACTION_BUILD, founding.BASE_INIT, 0, 0, movement.EXECUTION_WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original sea founding watches failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def vehicle(self, ctx, scope):
        if ctx.Eip == movement.ENEMY_VEHICLE:
            if self.removed or self.word(ctx.Esp + 4) != SLOT:
                return
            if self.vehicle_stack is not None or self.word(ctx.Esp) != movement.ENEMY_VEHICLE_RETURN:
                raise RuntimeError('Original Sea Escape Pod action escaped its verified enemy turn caller')
            self.vehicle_stack = ctx.Esp + 4
            ctx.Dr0 = movement.ENEMY_VEHICLE_RETURN
            ctx.Dr3 = debug.UNIT_TABLE + SLOT * debug.UNIT_STRIDE
            ctx.Dr7 = debug.EXEC_AND_WRITE_WATCHES
            self.emit('unit-action-entry', **scope, **self.sample())
        elif ctx.Eip == movement.ENEMY_VEHICLE_RETURN and self.vehicle_stack == ctx.Esp and self.build_stack is None:
            self.emit('unit-action-return', **scope, **self.sample(removed=self.removed), result=c.c_int32(ctx.Eax).value)
            self.vehicle_stack = None
            ctx.Dr0, ctx.Dr3, ctx.Dr7 = movement.ENEMY_VEHICLE, 0, movement.EXECUTION_WATCHES
        else:
            raise RuntimeError('Original Sea Escape Pod action missed its paired return edge')

    def build(self, ctx, scope):
        if ctx.Eip == founding.ACTION_BUILD:
            if self.word(ctx.Esp + 4) != SLOT:
                return
            pod = self.sample()
            if (self.vehicle_stack is None or self.build_stack is not None or self.removed
                    or self.word(ctx.Esp) != BUILD_RETURN or (pod['x'], pod['y']) != SITE):
                raise RuntimeError('Original sea founding entered outside its scoped Sea Escape Pod action')
            self.build_stack = ctx.Esp + 4
            self.emit('colony-build-entry', **scope, **pod)
            ctx.Dr1, ctx.Dr3, ctx.Dr7 = BUILD_RETURN, founding.VEH_KILL, founding.EXECUTE_WATCHES
        elif ctx.Eip == BUILD_RETURN and self.build_stack == ctx.Esp and self.removed:
            self.emit('colony-build-return', **scope, result=c.c_int32(ctx.Eax).value)
            self.build_stack = None
            ctx.Dr1 = founding.ACTION_BUILD
        else:
            raise RuntimeError('Original sea founding missed its verified action return')

    def base(self, ctx, scope):
        if ctx.Eip == founding.BASE_INIT:
            if self.build_stack is None:
                return
            caller, owner, x, y = struct.unpack('<Iiii', self.read(ctx.Esp, 16))
            if (caller, owner, x, y) != (BASE_RETURN, OWNER, *SITE) or self.base_stack is not None or self.base_created:
                raise RuntimeError('Original sea base creation escaped its observed Pirate owner or site')
            self.base_stack = (ctx.Esp + 4, scope['base_count'])
            self.emit('base-create-entry', **scope, owner=owner, x=x, y=y)
            ctx.Dr2 = BASE_RETURN
        elif ctx.Eip == BASE_RETURN and self.base_stack is not None:
            created = c.c_int32(ctx.Eax).value
            if (ctx.Esp, created) != self.base_stack or scope['base_count'] != created + 1:
                raise RuntimeError('Original sea base creation missed its appended native slot')
            address = production.BASE_TABLE + production.BASE_STRIDE * created
            x, y, owner = struct.unpack('<hhB', self.read(address, 5))
            if (owner, x, y) != (OWNER, *SITE):
                raise RuntimeError('Original sea base record did not match the passed coastal coordinates')
            self.emit('base-create-return', **scope, base_slot=created, owner=owner, x=x, y=y)
            self.base_created = True
            self.base_stack = None
            ctx.Dr2 = founding.BASE_INIT
        else:
            raise RuntimeError('Original sea base creation missed its paired return')

    def remove(self, ctx, scope):
        if ctx.Eip == founding.VEH_KILL:
            if (self.build_stack is None or not self.base_created or self.removed or self.remove_stack is not None
                    or (self.word(ctx.Esp), self.word(ctx.Esp + 4)) != (REMOVE_RETURN, SLOT)):
                raise RuntimeError('Original sea founding did not pass its owned Sea Escape Pod to removal')
            self.emit('vehicle-remove-entry', **scope, **self.sample())
            self.remove_stack = (ctx.Esp + 4, scope['unit_count'])
            ctx.Dr3 = REMOVE_RETURN
        elif ctx.Eip == REMOVE_RETURN and self.remove_stack == (ctx.Esp, scope['unit_count'] + 1):
            self.removed = True
            self.emit('vehicle-remove-return', **scope, **self.sample(removed=True))
            self.remove_stack = None
            ctx.Dr3, ctx.Dr7 = 0, movement.EXECUTION_WATCHES
        else:
            raise RuntimeError('Original sea founding did not remove and compact the verified Pod slot')

    def position(self, ctx, scope):
        writer = movement.WRITES.get(ctx.Eip)
        if writer is None or self.vehicle_stack is None or ctx.Esi != SLOT * debug.UNIT_STRIDE:
            raise RuntimeError('Original sea founding coordinate write escaped the owned Pod or bound writer')
        self.emit('position-write', **scope, **self.sample(), write=writer[0])

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        scope = self.counts()
        if (scope['turn'], scope['active']) == (1, OWNER):
            if hit == 1:
                self.vehicle(ctx, scope)
            elif hit == 2:
                self.build(ctx, scope)
            elif hit == 4:
                self.base(ctx, scope)
            elif hit == 8 and ctx.Dr7 == debug.EXEC_AND_WRITE_WATCHES:
                self.position(ctx, scope)
            elif hit == 8:
                self.remove(ctx, scope)
            else:
                raise RuntimeError('Unexpected original sea founding watch event')
        elif any(stack is not None for stack in (self.vehicle_stack, self.build_stack, self.base_stack, self.remove_stack)):
            raise RuntimeError('The watched original sea founding escaped the active Pirate turn')
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if not self.removed or any(stack is not None for stack in (self.vehicle_stack, self.build_stack, self.base_stack, self.remove_stack)):
            raise RuntimeError('Original sea founding observation stopped before closing the native lifecycle')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        SeaFoundingObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
