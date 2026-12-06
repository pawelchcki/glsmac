#pragma once

#include "types/Buffer.h"
#include <array>
#include <cstdint>
#include <set>

namespace game::backend {
class Game;
namespace diplomacy {
class State;
}
}// namespace game::backend

namespace game::backend::social {

class Relationships {
public:
	static constexpr size_t PLAYERS = 7;
	void Write( types::Buffer& buffer ) const;
	using TileSet = std::set< int64_t >;
	TileSet KnownTiles( const Game& game, int64_t player ) const;
	const TileSet& SharedTiles( int64_t player ) const;
	void ReplaceSharedTiles( int64_t player, const TileSet& expected, TileSet replacement );
	static Relationships Read( types::Buffer& buffer, const std::string& version, size_t tile_count, diplomacy::State& diplomacy );

private:
	std::array< TileSet, PLAYERS > m_shared = {};
};

}// namespace game::backend::social
