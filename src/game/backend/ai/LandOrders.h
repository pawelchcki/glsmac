#pragma once

#include "gse/Value.h"

namespace game::backend {
class Game;
namespace unit {
class Unit;
}
namespace diplomacy {
class Knowledge;
}
namespace ai {
void AdvanceLandOrder( GSE_CALLABLE, Game& game, unit::Unit& actor, diplomacy::Knowledge& knowledge );
}
}// namespace game::backend
