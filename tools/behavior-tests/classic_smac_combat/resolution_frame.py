"""Synthetic stack frames for the Classic combat and order checkpoints."""
from classic_smac_combat.checkpoints import Checkpoints, SP, FRAME


class BattleFrame(Checkpoints):
    """Place locals relative to the restored caller SP in the Classic executable."""
    def __init__(self, oracle, functions, data, mutable, locals_=()):
        super().__init__(oracle, functions, data, mutable,
                         [(SP - FRAME + offset, value) for offset, value in locals_])

    def slot(self, offset):
        return self.i32(SP + offset)
