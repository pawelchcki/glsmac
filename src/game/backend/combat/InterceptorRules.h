#pragma once

#include "game/backend/combat/TerrainDefenseRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <map>
#include <stdexcept>
#include <utility>
#include <vector>

namespace game::backend::combat {

// Stationed air interceptor selection and lift/drop dispatch for
// `combat.interceptor_dispatch.v1`.
enum class StationSite {
	Base = 0,
	Airbase = 1,
	OpenOcean = 2,
};

constexpr uint32_t TILE_ITEM_BASE = 0x1u;
constexpr uint32_t TILE_ITEM_VEH_IN_TILE = 0x2u;
constexpr uint32_t TILE_ITEM_AIRBASE = 0x40000u;
constexpr uint32_t TILE_ITEM_SUPPLY_REMOVE = 0x100000u;
constexpr uint32_t INTERCEPTOR_ALLOWED_STATE_MASK = 0x03004304u;
constexpr uint32_t INTERCEPTOR_CLEAR_ON_DISPATCH_MASK = 0x03004200u;

struct InterceptorUnitInput {
	std::array< int, 2 > position = { 0, 0 };
	StationSite site = StationSite::Base;
	int owner = 1;// 1 or 2
	CombatTriad triad = CombatTriad::Air;
	bool air_superiority = false;
	bool carrier_deck = false;
	int offense = 1;   // 1..16
	int reactor = 1;   // 1..4
	int damage = 0;    // 0 .. 10*reactor - 1
	uint32_t state = 0;// restricted to INTERCEPTOR_ALLOWED_STATE_MASK
	int order = 0;     // 0, 1, 2
};

struct InterceptorDispatchInput {
	int map_width = 16;
	int map_height = 8;
	int defending_faction = 1;
	bool flat = false;
	std::array< int, 2 > target = { 0, 0 };
	std::vector< InterceptorUnitInput > units;
};

struct InterceptorUnitOutput {
	std::array< int, 2 > position = { 0, 0 };
	uint32_t state = 0;
	int damage = 0;
	int order = 0;
	int previous = -1;
	int next = -1;
};

struct InterceptorTileOutput {
	std::array< int, 2 > position = { 0, 0 };
	uint32_t items = 0;
	int occupant = 15;
};

struct InterceptorLiftOutput {
	std::array< int, 2 > position = { -1, -1 };
	int vehicle = -1;
};

struct InterceptorDispatchOutput {
	int dispatched = 0;
	InterceptorLiftOutput lift{};
	std::vector< InterceptorUnitOutput > units;
	std::vector< InterceptorTileOutput > tiles;
};

inline int InterceptorTileRange(
	const std::array< int, 2 >& a,
	const std::array< int, 2 >& b,
	const int map_width,
	const bool flat ) {
	int dx = std::abs( a[ 0 ] - b[ 0 ] );
	if ( !flat ) {
		dx = std::min( dx, map_width - dx );
	}
	const int dy = std::abs( a[ 1 ] - b[ 1 ] );
	return ( dx + dy ) / 2;
}

inline void ValidateMapCoord( const std::array< int, 2 >& pos, const int width, const int height ) {
	if ( pos[ 0 ] < 0 || pos[ 0 ] >= width || pos[ 1 ] < 0 || pos[ 1 ] >= height || ( pos[ 0 ] % 2 ) != ( pos[ 1 ] % 2 ) ) {
		throw std::out_of_range( "Invalid staggered map coordinate" );
	}
}

inline InterceptorDispatchOutput EvaluateInterceptorDispatch( const InterceptorDispatchInput& input ) {
	if ( input.map_width < 4 || ( input.map_width % 2 ) != 0 || input.map_height < 2 ) {
		throw std::out_of_range( "Invalid map dimensions" );
	}
	ValidateMapCoord( input.target, input.map_width, input.map_height );

	using Coord = std::pair< int, int >;
	struct TileState {
		uint32_t items = 0;
		int occupant = 15;
		int head = -1;
		int tail = -1;
		bool has_unit_site = false;
		StationSite site = StationSite::Base;
	};

	std::map< Coord, TileState > tiles;
	tiles[ { input.target[ 0 ], input.target[ 1 ] } ] = TileState{};

	std::vector< InterceptorUnitOutput > units;
	units.reserve( input.units.size() );

	for ( size_t idx = 0; idx < input.units.size(); ++idx ) {
		const auto& u = input.units[ idx ];
		ValidateMapCoord( u.position, input.map_width, input.map_height );
		if ( u.owner < 1 || u.owner > 2 || u.offense < 1 || u.offense > 16 || u.reactor < 1 || u.reactor > 4 || u.damage < 0 || u.damage >= 10 * u.reactor || ( u.state & ~INTERCEPTOR_ALLOWED_STATE_MASK ) != 0 || u.order < 0 || u.order > 2 ) {
			throw std::out_of_range( "Invalid interceptor unit input" );
		}

		const Coord coord{ u.position[ 0 ], u.position[ 1 ] };
		auto& tile = tiles[ coord ];
		if ( tile.has_unit_site && ( tile.site != u.site || tile.occupant != u.owner ) ) {
			throw std::invalid_argument( "Stacked units must share station site and owner" );
		}
		tile.has_unit_site = true;
		tile.site = u.site;

		if ( u.site == StationSite::Base ) {
			tile.items |= TILE_ITEM_BASE;
		}
		else if ( u.site == StationSite::Airbase ) {
			tile.items |= TILE_ITEM_AIRBASE;
		}
		tile.items |= TILE_ITEM_VEH_IN_TILE;
		if ( u.triad != CombatTriad::Air ) {
			tile.items |= TILE_ITEM_SUPPLY_REMOVE;
		}
		tile.occupant = u.owner;

		InterceptorUnitOutput unit_out{
			.position = u.position,
			.state = u.state,
			.damage = u.damage,
			.order = u.order,
			.previous = -1,
			.next = -1,
		};
		const int i = static_cast< int >( idx );
		if ( tile.head == -1 ) {
			tile.head = i;
			tile.tail = i;
		}
		else {
			units[ static_cast< size_t >( tile.tail ) ].next = i;
			unit_out.previous = tile.tail;
			tile.tail = i;
		}
		units.push_back( unit_out );
	}

	const auto stack_has_carrier = [ & ]( const Coord& coord ) {
		const auto it = tiles.find( coord );
		if ( it == tiles.end() ) {
			return false;
		}
		for ( int cur = it->second.head; cur != -1; cur = units[ static_cast< size_t >( cur ) ].next ) {
			if ( input.units[ static_cast< size_t >( cur ) ].carrier_deck ) {
				return true;
			}
		}
		return false;
	};

	int best_index = -1;
	int best_score = -1;
	for ( size_t idx = 0; idx < input.units.size(); ++idx ) {
		const auto& u = input.units[ idx ];
		if ( u.owner != input.defending_faction ) {
			continue;
		}
		if ( u.triad != CombatTriad::Air || !u.air_superiority ) {
			continue;
		}
		const Coord coord{ u.position[ 0 ], u.position[ 1 ] };
		const auto& tile = tiles.at( coord );
		const bool stationed = ( ( tile.items & ( TILE_ITEM_BASE | TILE_ITEM_AIRBASE ) ) != 0 ) || stack_has_carrier( coord );
		if ( !stationed ) {
			continue;
		}
		if ( InterceptorTileRange( u.position, input.target, input.map_width, input.flat ) > 2 ) {
			continue;
		}
		const int score = u.offense * ( 10 * u.reactor - u.damage );
		if ( score >= best_score ) {
			best_score = score;
			best_index = static_cast< int >( idx );
		}
	}

	InterceptorDispatchOutput out{};
	if ( best_index != -1 ) {
		out.dispatched = 1;
		auto& chosen = units[ static_cast< size_t >( best_index ) ];
		const Coord old_coord{ chosen.position[ 0 ], chosen.position[ 1 ] };
		const Coord dst_coord{ input.target[ 0 ], input.target[ 1 ] };

		// Lift chosen vehicle from its current stack.
		out.lift.position = chosen.position;
		out.lift.vehicle = best_index;

		auto& old_tile = tiles.at( old_coord );
		if ( chosen.previous != -1 ) {
			units[ static_cast< size_t >( chosen.previous ) ].next = chosen.next;
		}
		else {
			old_tile.head = chosen.next;
		}
		if ( chosen.next != -1 ) {
			units[ static_cast< size_t >( chosen.next ) ].previous = chosen.previous;
		}
		else {
			old_tile.tail = chosen.previous;
		}
		chosen.previous = -1;
		chosen.next = -1;
		if ( old_tile.head == -1 ) {
			old_tile.items &= ~TILE_ITEM_VEH_IN_TILE;
		}

		// Drop chosen vehicle onto the head of the destination stack.
		chosen.position = input.target;
		auto& dst_tile = tiles.at( dst_coord );
		if ( dst_tile.head != -1 ) {
			chosen.next = dst_tile.head;
			units[ static_cast< size_t >( dst_tile.head ) ].previous = best_index;
			dst_tile.head = best_index;
		}
		else {
			dst_tile.head = best_index;
			dst_tile.tail = best_index;
		}
		dst_tile.items |= TILE_ITEM_VEH_IN_TILE;
		dst_tile.occupant = input.units[ static_cast< size_t >( best_index ) ].owner;
		out.lift.vehicle = -1;

		chosen.order = 0;
		chosen.state &= ~INTERCEPTOR_CLEAR_ON_DISPATCH_MASK;
	}

	out.units = std::move( units );
	out.tiles.reserve( tiles.size() );
	for ( const auto& [ coord, tile ] : tiles ) {
		out.tiles.push_back( InterceptorTileOutput{
			.position = { coord.first, coord.second },
			.items = tile.items,
			.occupant = tile.occupant,
		} );
	}
	return out;
}

}// namespace game::backend::combat
