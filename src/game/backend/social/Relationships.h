#pragma once

#include <array>
#include <set>
#include <cstdint>
#include "types/Buffer.h"

namespace game::backend { class Game; }

namespace game::backend::social {

// Relationship terms are directed. A Commlink becomes available when the
// channel closes, independently of technology transfers during negotiations.
class Relationships {
public:
	static constexpr size_t PLAYERS = 7;
	static constexpr uint32_t COMMLINK = 8;
	using Words = std::array<std::array<uint32_t, PLAYERS>, PLAYERS>;
	uint32_t Get( int64_t from, int64_t to ) const;
	void Replace( int64_t from, int64_t to, int64_t expected, int64_t value );
	void Write( types::Buffer& buffer ) const;
	using TileSet = std::set<int64_t>;
	TileSet KnownTiles( const Game& game, int64_t player ) const;
	const TileSet& SharedTiles( int64_t player ) const;
	void ReplaceSharedTiles( int64_t player, const TileSet& expected, TileSet replacement );
	static Relationships Read( types::Buffer& buffer, size_t tile_count );
private:
	Words m_words = {};
	std::array<TileSet, PLAYERS> m_shared = {};
};

}
