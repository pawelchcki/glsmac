#pragma once

#include "game/backend/map/tile/Geometry.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <span>
#include <vector>

namespace game::backend::event {

inline constexpr uint32_t kTileItemBase = 0x1u;
inline constexpr uint32_t kTileItemVehicle = 0x2u;
inline constexpr uint32_t kTileItemFungus = 0x20u;
inline constexpr uint32_t kTileItemCondenser = 0x2000u;
inline constexpr uint32_t kTileItemMine = 0x8000u;
inline constexpr uint32_t kTileItemVisitedNonAir = 0x100000u;
inline constexpr uint32_t kTileItemMirror = 0x200000u;
inline constexpr uint32_t kTileItemBorehole = 0x400000u;
inline constexpr uint32_t kTileItemMonolith = 0x1000000u;
inline constexpr uint32_t kTileItemSensorArray = 0x80000000u;
inline constexpr uint32_t kGoodSensorBlockingItemsMask = 0x81402050u;

struct SensorBaseSite {
	int x = 0;
	int y = 0;
	bool survey = false;
};

struct SensorQueryInput {
	int x = 0;
	int y = 0;
	bool flat = false;
	uint32_t items = 0;
	std::span< const SensorBaseSite > bases = {};
};

struct SensorQueryResult {
	int sensor_source = 0;
	int nearest_distance_cache = -1;
};

inline SensorQueryResult EvaluateSensorSource( const SensorQueryInput& input ) {
	if ( ( input.items & kTileItemSensorArray ) != 0u ) {
		return SensorQueryResult{
			.sensor_source = 1,
			.nearest_distance_cache = -1,
		};
	}

	int best_dist = 9999;
	const SensorBaseSite* best_base = nullptr;
	for ( const auto& base : input.bases ) {
		const int dist = map::tile::GetVectorDistance( input.x, input.y, base.x, base.y, 16, input.flat );
		if ( dist <= best_dist ) {
			best_dist = dist;
			best_base = &base;
		}
	}

	if ( best_base == nullptr ) {
		return SensorQueryResult{
			.sensor_source = 0,
			.nearest_distance_cache = -1,
		};
	}

	int source = 0;
	if ( best_base->survey && best_dist <= 2
		 && ( ( input.x - best_base->x ) & 1 ) == 0
		 && ( ( input.y - best_base->y ) & 1 ) == 0 ) {
		source = 2;
	}
	return SensorQueryResult{
		.sensor_source = source,
		.nearest_distance_cache = best_dist,
	};
}

struct DesignAvailabilityInput {
	int slot = 0;
	int faction = 1;
	bool active = false;
	uint32_t obsolete = 0;
	int tech = -1;
	int prereq_a = -1;
	int prereq_b = -1;
	uint32_t tech_owners = 0;
	int triad = 0;
	int weapon = 1;
	int armor = 1;
	uint32_t ability_bits = 0;
	int plan = 0;
	bool expansion = true;
	bool no_colonies = false;
	bool use_base = false;
	int base_x = 0;
	int base_y = 0;
	bool flat = false;
	uint32_t sea_tiles = 0;
};

struct DesignAvailabilityResult {
	bool available = false;
	std::optional< int > coast_index = std::nullopt;
};

inline int EvaluateCoastNeighborIndex( const int bx, const int by, const bool flat, const uint32_t sea_tiles ) {
	static constexpr std::array< std::array< int, 3 >, 8 > kDirs = { {
		{ 1, -1, 1 },
		{ 2, 0, 2 },
		{ 1, 1, 3 },
		{ 0, 2, 4 },
		{ -1, 1, 5 },
		{ -2, 0, 6 },
		{ -1, -1, 7 },
		{ 0, -2, 8 },
	} };
	for ( const auto& dir : kDirs ) {
		int nx = bx + dir[ 0 ];
		const int ny = by + dir[ 1 ];
		if ( ny < 0 || ny >= 8 ) {
			continue;
		}
		if ( flat ) {
			if ( nx < 0 || nx >= 8 ) {
				continue;
			}
		}
		else {
			nx = ( ( nx % 8 ) + 8 ) % 8;
		}
		const unsigned bit = static_cast< unsigned >( 4 * ny + ( nx / 2 ) );
		if ( ( sea_tiles & ( 1u << bit ) ) != 0u ) {
			return dir[ 2 ];
		}
	}
	return 0;
}

inline DesignAvailabilityResult EvaluateDesignAvailability( const DesignAvailabilityInput& input ) {
	DesignAvailabilityResult result;
	int coast = 0;
	if ( input.use_base ) {
		coast = EvaluateCoastNeighborIndex( input.base_x, input.base_y, input.flat, input.sea_tiles );
		result.coast_index = coast;
	}

	bool avail = true;
	if ( !input.active || input.faction < 0 || input.faction > 7
		 || ( input.obsolete & ( 1u << static_cast< unsigned >( input.faction ) ) ) != 0u ) {
		avail = false;
	}
	else if ( input.slot >= 64 ) {
		if ( ( input.slot / 64 ) != input.faction ) {
			avail = false;
		}
	}
	else {
		if ( input.faction == 0 ) {
			avail = false;
		}
		if ( !input.expansion && input.slot >= 14 && input.slot <= 20 ) {
			avail = false;
		}
		if ( input.tech == -2 || input.tech >= 88 ) {
			avail = false;
		}
		else if ( input.tech >= 0 ) {
			const bool enabled = ( input.prereq_a == -1 )
				|| ( input.prereq_a >= 0 && input.prereq_b != -2 );
			if ( !enabled
				 || ( input.tech_owners & ( 1u << static_cast< unsigned >( input.faction ) ) ) == 0u ) {
				avail = false;
			}
		}
	}

	if ( avail ) {
		if ( !input.expansion ) {
			if ( ( input.weapon >= 12 && input.weapon <= 14 ) || input.weapon == 24 || input.weapon == 25 ) {
				avail = false;
			}
			if ( input.armor >= 10 && input.armor <= 13 ) {
				avail = false;
			}
			if ( ( input.ability_bits & 0x1F000000u ) != 0u ) {
				avail = false;
			}
		}
		if ( input.no_colonies && input.plan == 8 ) {
			avail = false;
		}
		if ( input.use_base && input.triad == 1 && coast == 0 ) {
			avail = false;
		}
	}

	result.available = avail;
	return result;
}

struct PlacementAvailabilityInput {
	int action = 0;
	int land_tech = -1;
	int sea_tech = -1;
	uint32_t known = 0;
	int owner = 1;
	int project_owner = 0;
	bool no_terraform = false;
};

struct PlacementAvailabilityResult {
	bool land_available = false;
	bool sea_available = false;
};

inline PlacementAvailabilityResult EvaluatePlacementAvailability( const PlacementAvailabilityInput& input ) {
	const bool owns_weather_paradigm = ( input.project_owner == input.owner );
	const auto check = [ & ]( const int tech ) -> bool {
		if ( tech == -2 ) {
			return false;
		}
		if ( input.no_terraform && ( input.action == 16 || input.action == 17 ) ) {
			return false;
		}
		if ( owns_weather_paradigm && input.action >= 12 ) {
			return true;
		}
		if ( tech == -1 ) {
			return true;
		}
		return ( input.known & ( 1u << static_cast< unsigned >( tech ) ) ) != 0u;
	};
	return PlacementAvailabilityResult{
		.land_available = check( input.land_tech ),
		.sea_available = check( input.sea_tech ),
	};
}

enum class NearbySensorKind : int {
	None = 0,
	Adjacent = 1,
	TwoAway = 2,
	Far = 3,
};

struct PlacementSiteInput {
	int altitude = 3;
	int rainfall = 0;
	int rockiness = 0;
	uint32_t items = 0;
	bool knows_tech = false;
	NearbySensorKind sensor = NearbySensorKind::None;
	int tile_owner = 1;
	int surround_owner = -1;
};

struct PlacementSiteResult {
	int former_choice_code = 0;
	bool good_sensor = false;
};

inline PlacementSiteResult EvaluatePlacementSite( const PlacementSiteInput& input ) {
	const bool good_sensor =
		input.tile_owner == 1
		&& input.surround_owner != 1
		&& ( input.sensor == NearbySensorKind::None || input.sensor == NearbySensorKind::Far )
		&& ( input.items & kGoodSensorBlockingItemsMask ) == 0u
		&& !( input.altitude >= 2 && ( input.items & kTileItemFungus ) != 0u && !input.knows_tech )
		&& !( input.rainfall > 0 && input.rockiness < 2 );

	int code = 0;
	if ( !input.knows_tech ) {
		code = 0;
	}
	else if ( input.altitude < 2 ) {
		code = 20;
	}
	else if ( ( input.items & kTileItemMonolith ) != 0u ) {
		code = 0;
	}
	else if ( input.altitude == 2 ) {
		if ( ( input.items & kTileItemFungus ) != 0u ) {
			code = 14;
		}
		else if ( ( input.items & kTileItemMine ) != 0u ) {
			code = 6;
		}
		else {
			code = 4;
		}
	}
	else if ( ( input.items & ( kTileItemCondenser | kTileItemMine ) ) != 0u ) {
		code = 0;
	}
	else if ( ( input.items & kTileItemFungus ) != 0u ) {
		code = 14;
	}
	else if ( input.rockiness == 2 ) {
		code = ( ( input.items & kTileItemBorehole ) != 0u ) ? 0 : 6;
	}
	else if ( input.rainfall == 2 ) {
		code = ( ( input.items & ( kTileItemMirror | kTileItemBorehole ) ) != 0u ) ? 4 : 7;
	}
	else {
		code = 4;
	}

	return PlacementSiteResult{
		.former_choice_code = code,
		.good_sensor = good_sensor,
	};
}

struct StackUnitSpec {
	int owner = 0;
	int design = 0;
	int morale = 0;
};

struct StackTransferInput {
	std::span< const StackUnitSpec > units = {};
	std::span< const int > source = {};
	std::span< const int > destination = {};
	uint32_t source_items = 0;
	uint32_t destination_items = 0;
	int move = 0;
	bool same_site = false;
	int owner_filter = -1;
};

struct StackQueryResult {
	int owner_count = 0;
	int land = 0;
	int sea = 0;
	int air = 0;
	int offense_sum = 0;
	int armor_sum = 0;
	int artillery_bit = 0;
	int clean_reactor_bit = 0;
	int encryption_bit = 0;
	int cost_sum = 0;
	int transport_balance = 0;
	int missile_count = 0;
};

struct StackTileSnapshot {
	int head = -1;
	uint32_t items = 0;
	int occupant_byte = 0xAF;
};

struct StackWorldSnapshot {
	int lifted_id = -1;
	std::array< int, 2 > lifted_origin = { -1, -1 };
	std::array< StackTileSnapshot, 2 > tiles = {};
	std::vector< std::array< int, 4 > > vehicles = {};
};

struct StackTransferResult {
	StackQueryResult stack_query = {};
	StackWorldSnapshot before = {};
	int lift_result = 0;
	StackWorldSnapshot lifted = {};
	int drop_result = 0;
	StackWorldSnapshot dropped = {};
};

inline StackTransferResult EvaluateStackTransfer( const StackTransferInput& input ) {
	struct SyntheticDesign {
		int triad;
		int weapon;
		int armor;
		uint32_t abilities;
		int cost;
		int plan;
		int capacity;
		bool missile;
	};
	static constexpr std::array< SyntheticDesign, 6 > kDesigns = { {
		{ 0, 1, 1, 0x00000u, 1, 0, 0, false },
		{ 1, -1, -1, 0x08000u, 8, 2, 4, false },
		{ 2, 12, 3, 0x10000u, 127, 1, 0, false },
		{ 0, 0, 4, 0x18000u, 16, 6, 0, false },
		{ 1, 4, 2, 0x01000u, 21, 7, 6, false },
		{ 2, 99, 1, 0x08000u, 64, 3, 0, true },
	} };

	StackTransferResult result;
	std::vector< int > src( input.source.begin(), input.source.end() );
	std::vector< int > dst( input.destination.begin(), input.destination.end() );

	for ( const int uid : src ) {
		const auto& u = input.units[ static_cast< size_t >( uid ) ];
		if ( input.owner_filter != -1 && u.owner != input.owner_filter ) {
			continue;
		}
		const auto& d = kDesigns[ static_cast< size_t >( u.design ) ];
		result.stack_query.owner_count += 1;
		if ( d.triad == 0 ) { result.stack_query.land += 1; }
		else if ( d.triad == 1 ) { result.stack_query.sea += 1; }
		else { result.stack_query.air += 1; }
		result.stack_query.offense_sum += d.weapon;
		result.stack_query.armor_sum += d.armor;
		result.stack_query.cost_sum += d.cost;
		if ( ( d.abilities & 0x08000u ) != 0u ) { result.stack_query.artillery_bit += 1; }
		if ( ( d.abilities & 0x10000u ) != 0u ) { result.stack_query.clean_reactor_bit += 1; }
		if ( ( d.abilities & 0x01000u ) != 0u ) { result.stack_query.encryption_bit += 1; }
		if ( d.missile ) { result.stack_query.missile_count += 1; }
		if ( d.triad == 1 ) {
			result.stack_query.transport_balance += ( d.weapon == -1 ) ? ( u.morale + 1 ) : d.capacity;
		}
		else if ( d.triad == 0 ) {
			result.stack_query.transport_balance -= 1;
		}
	}

	uint32_t s_items = input.source_items | ( src.empty() ? 0u : kTileItemVehicle );
	uint32_t d_items = input.destination_items | ( dst.empty() ? 0u : kTileItemVehicle );
	int s_occ = 0xA0 | ( src.empty() ? 0x0F : ( input.units[ static_cast< size_t >( src.front() ) ].owner & 0x0F ) );
	int d_occ = 0xA0 | ( dst.empty() ? 0x0F : ( input.units[ static_cast< size_t >( dst.front() ) ].owner & 0x0F ) );

	const auto make_snapshot = [ & ]( const int lifted_id, const std::array< int, 2 > origin ) {
		StackWorldSnapshot snap;
		snap.lifted_id = lifted_id;
		snap.lifted_origin = origin;
		snap.tiles[ 0 ] = StackTileSnapshot{
			.head = src.empty() ? -1 : src.front(),
			.items = s_items,
			.occupant_byte = s_occ,
		};
		snap.tiles[ 1 ] = StackTileSnapshot{
			.head = dst.empty() ? -1 : dst.front(),
			.items = d_items,
			.occupant_byte = d_occ,
		};
		snap.vehicles.assign( input.units.size(), { -1, -1, -1, -1 } );
		for ( size_t i = 0; i < src.size(); ++i ) {
			const int u = src[ i ];
			snap.vehicles[ static_cast< size_t >( u ) ] = {
				0,
				0,
				( i + 1 < src.size() ) ? src[ i + 1 ] : -1,
				( i > 0 ) ? src[ i - 1 ] : -1,
			};
		}
		for ( size_t i = 0; i < dst.size(); ++i ) {
			const int u = dst[ i ];
			snap.vehicles[ static_cast< size_t >( u ) ] = {
				15,
				7,
				( i + 1 < dst.size() ) ? dst[ i + 1 ] : -1,
				( i > 0 ) ? dst[ i - 1 ] : -1,
			};
		}
		return snap;
	};

	result.before = make_snapshot( -1, { -1, -1 } );

	// Lift moving vehicle from source stack.
	const int mv = input.move;
	src.erase( std::remove( src.begin(), src.end(), mv ), src.end() );
	if ( src.empty() ) {
		s_items &= ~kTileItemVehicle;
	}
	result.lift_result = mv;
	result.lifted = make_snapshot( mv, { 0, 0 } );

	// Drop onto target stack.
	const auto& mv_unit = input.units[ static_cast< size_t >( mv ) ];
	const int mv_triad = kDesigns[ static_cast< size_t >( mv_unit.design ) ].triad;
	auto& target_stack = input.same_site ? src : dst;
	uint32_t& target_items = input.same_site ? s_items : d_items;
	int& target_occ = input.same_site ? s_occ : d_occ;

	const bool was_empty = target_stack.empty();
	target_stack.insert( target_stack.begin(), mv );
	target_items |= kTileItemVehicle;
	if ( mv_unit.owner != 0 && mv_triad != 2 ) {
		target_items |= kTileItemVisitedNonAir;
	}
	if ( was_empty && ( target_items & kTileItemBase ) == 0u ) {
		target_occ = ( target_occ & 0xF0 ) | ( mv_unit.owner & 0x0F );
	}

	result.drop_result = mv;
	result.dropped = make_snapshot( -1, { 0, 0 } );
	return result;
}

}// namespace game::backend::event
