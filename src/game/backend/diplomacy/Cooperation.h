#pragma once

#include "gse/Value.h"

namespace game::backend {
class Game;
}
namespace game::backend::diplomacy {
gse::Value* AlliedReport( GSE_CALLABLE, Game& game, int actor, int peer );
class World;
int64_t Commerce( const World& world, Game& game, int64_t base_id );
}// namespace game::backend::diplomacy
