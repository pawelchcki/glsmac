#include "Relationships.h"

#include "game/backend/Game.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"

#include <algorithm>
#include <limits>
#include <stdexcept>

namespace game::backend::social {

const Relationships::TileSet& Relationships::SharedTiles( int64_t player ) const {
	if ( player < 0 || player >= PLAYERS ) { throw std::invalid_argument( "Invalid map owner" ); }
	return m_shared[ player ];
}

void Relationships::ReplaceSharedTiles( int64_t player, const TileSet& expected, TileSet replacement ) {
	if ( SharedTiles( player ) != expected ) { throw std::invalid_argument( "Stale map upload" ); }
	m_shared[ player ] = std::move( replacement );
}

Relationships::TileSet Relationships::KnownTiles( const Game& game, int64_t player ) const {
	auto result = SharedTiles( player );
	const auto width = static_cast< int64_t >( game.GetMap()->GetWidth() );
	const auto height = static_cast< int64_t >( game.GetMap()->GetHeight() );
	const auto add_sight = [ & ]( const map::tile::Tile* tile, bool base ) {
		const int range = base ? 3 : 2;
		for ( int dy = -range; dy <= range; ++dy ) {
			const auto y = static_cast< int64_t >( tile->coord.y ) + dy;
			if ( y < 0 || y >= height ) { continue; }
			for ( int dx = -range; dx <= range; ++dx ) {
				if ( ( dx + dy ) % 2 || std::abs( dx ) + std::abs( dy ) > ( base ? 4 : 2 ) ) { continue; }
				const auto unwrapped = static_cast< int64_t >( tile->coord.x ) + dx;
				const auto x = ( unwrapped % width + width ) % width;
				result.insert( y * ( width / 2 ) + x / 2 );
			}
		}
	};
	for ( const auto& [ id, base ] : game.GetBM()->GetBases() ) {
		if ( base->m_owner->GetIndex() == player ) { add_sight( base->GetTile(), true ); }
	}
	for ( const auto& [ id, unit ] : game.GetUM()->GetUnits() ) {
		if ( unit->m_owner && unit->m_owner->GetIndex() == player ) { add_sight( unit->GetTile(), false ); }
	}
	return result;
}

void Relationships::Write( types::Buffer& buffer ) const {
	const bool shared = std::any_of( m_shared.begin(), m_shared.end(), []( const auto& tiles ) { return !tiles.empty(); } );
	if ( !shared ) { return; }
	buffer.WriteString( "shared-tiles-v1" );
	for ( const auto& tiles : m_shared ) {
		buffer.WriteInt( tiles.size() );
		for ( const auto index : tiles ) { buffer.WriteInt( index ); }
	}
}

Relationships Relationships::Read( types::Buffer& buffer, const std::string& version, size_t tile_count, diplomacy::State& diplomacy ) {
	Relationships result;
	if ( version == "relationships-v1" || version == "relationships-v2" ) {
		for ( size_t from = 0; from < PLAYERS; ++from ) {
			for ( size_t to = 0; to < PLAYERS; ++to ) {
				const auto value = buffer.ReadInt();
				if ( value < 0 || value > UINT32_MAX || ( from == to && value ) ) {
					throw std::invalid_argument( "Invalid saved relationship" );
				}
				auto relation = diplomacy.Get( from, to );
				relation.status = static_cast< uint32_t >( value );
				diplomacy.Set( from, to, relation );
			}
		}
	}
	else if ( version != "shared-tiles-v1" ) { throw std::invalid_argument( "Unknown relationship snapshot" ); }
	if ( version != "relationships-v1" ) {
		for ( auto& tiles : result.m_shared ) {
			const auto count = buffer.ReadInt();
			if ( count < 0 || count > tile_count ) { throw std::invalid_argument( "Invalid map upload size" ); }
			for ( int64_t i = 0; i < count; ++i ) {
				const auto index = buffer.ReadInt();
				if ( index < 0 || index >= tile_count || !tiles.insert( index ).second ) {
					throw std::invalid_argument( "Invalid tile in map upload" );
				}
			}
		}
	}
	return result;
}

}// namespace game::backend::social
