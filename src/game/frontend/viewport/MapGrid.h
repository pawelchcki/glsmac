#pragma once

#include <cstddef>
#include <vector>

namespace game::frontend {
namespace actor {
class Actor;
}
namespace tile {
class TileManager;
}
namespace viewport {
actor::Actor* CreateMapGrid( tile::TileManager& tiles, std::size_t width, std::size_t height,
							 const std::vector< std::size_t >& known, bool regular, bool ocean, bool bases, int pitch );
}
}// namespace game::frontend
