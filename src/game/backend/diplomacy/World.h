#pragma once

#include "State.h"
#include "gse/Value.h"
#include <map>
#include <optional>
#include <set>

namespace game::backend {
class Game;
namespace map::tile {
class Tile;
}
namespace unit {
class Unit;
}
namespace diplomacy {

class Knowledge {
public:
	bool operator==( const Knowledge& ) const = default;
	void SeeTile( int owner, int x, int y, int width, int height );
	void Reveal( int owner, int x, int y, int width, int height, bool city, bool radar = false );
	void Exchange( int a, int b );
	void CollectKnownTiles( int owner, std::set< int64_t >& tiles ) const;
	unsigned Mask( int x, int y, int width, int height ) const;
	types::Buffer Serialize() const;
	void Deserialize( types::Buffer buffer, int width, int height );
	std::array< unsigned, 7 > traded = {};

private:
	std::string masks;
};

// Only the currently applying event can produce a receipt. It is discarded at
// acceptance and never forms part of a save or a joining player's snapshot.
using EditorOptions = std::array< std::array< uint16_t, 7 >, 7 >;
struct Change {
	State previous;
	EditorOptions options = {};
	std::optional< Knowledge > knowledge, expected_knowledge;
	struct Actor {
		bool base;
		size_t id, owner;
		map::tile::Tile* tile;
		std::string expected;
		int64_t home = 0;
	};
	std::vector< Actor > actors;
	std::map< int, std::pair< uint8_t, uint8_t > > technologies;
	std::vector< std::pair< int, int64_t > > energy;
	int64_t revision;
	std::string event;
};
class World {
public:
	static constexpr uint16_t BETRAYAL_INTENT = 1u << 9, ATROCITY_VICTIM = 1u << 10;
	bool HasGrievance( int victim, int offender ) const { return options[ victim ][ offender ] & ATROCITY_VICTIM; }
	State state;
	Knowledge knowledge;
	EditorOptions options = {};
	int64_t revision = 0;
	gse::Value* Wrap( GSE_CALLABLE, Game& game );
	void Discover( GSE_CALLABLE, Game& game, unit::Unit& unit );
	void Advance( GSE_CALLABLE, Game& game );
	void ActAtCapital( GSE_CALLABLE, Game& game, unit::Unit& unit );
	void Accept( const std::string& event );
	void Clear();
	types::Buffer Serialize() const;
	void Deserialize( types::Buffer buffer, int width, int height );

private:
	std::map< int64_t, Change > changes;
	int64_t next_token = 0;
	int64_t Apply( GSE_CALLABLE, Game& game, State next, const EditorOptions& next_options, const std::vector< Effect >& effects );
	void Edit( GSE_CALLABLE, Game& game, State& next, EditorOptions& next_options, int64_t caller, const gse::value::object_properties_t& edit );
	int EditorStatus( int actor, int peer ) const;
	Context Observe( Game& game ) const;
	std::vector< Effect > Plan( Game& game, State& next, int64_t actor, int64_t peer, const std::string& action, int64_t expected, bool goodwill ) const;
	void ApplyEffects( GSE_CALLABLE, Game& game, Change& undo, const std::vector< Effect >& effects );
	void CheckRestore( GSE_CALLABLE, Game& game, const Change& undo ) const;
	void Restore( GSE_CALLABLE, Game& game, const Change& undo );
};
}// namespace diplomacy
}// namespace game::backend
