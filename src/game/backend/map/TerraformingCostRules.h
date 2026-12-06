#pragma once

#include "game/backend/map/tile/Geometry.h"

#include <algorithm>
#include <cstdint>
#include <span>

namespace game {
namespace backend {
namespace map {

struct FormerWorkQuery {
	int action = 0;   // Terraforming rule slot 0..18
	int altitude = 3; // 0..2 sea, 3..7 land
	int rockiness = 0;// 0 flat, 1 rolling, 2 rocky
	bool has_farm = false;
	bool has_road = false;
	bool has_river = false;
	bool has_forest = false;
	bool has_fungus = false;
	int rule_turns = 1;         // Ordinary terrain rule turns 1..32
	int advanced_rule_turns = 1;// Soil Enricher / Mag Tube rule turns 1..32
	bool super_former = false;
	bool fungicidal = false;
	bool weather_paradigm = false;
	bool xenoempathy_dome = false;
	int moves_spent = 0;   // Movement thirds spent this turn (0..3)
	int work_done = 0;     // Accumulated work counter (0..255)
	int speed_subunits = 3;// Total movement subunits per turn (default 3 for 1-move Former)
};

struct FormerWorkEstimate {
	int contribution_points = 0;
	int remaining_turns = 0;
};

// Resolve automatic promotion/demotion between basic and advanced orders
// (Farm -> Soil Enricher on land with farm; Road <-> Mag Tube based on road presence).
inline int ResolveTerraformingAction( int action, bool is_sea, bool has_farm, bool has_road ) {
	if ( action == 0 && !is_sea && has_farm ) {
		return 1;
	}
	if ( action == 5 && has_road ) {
		return 6;
	}
	if ( action == 6 && !has_road ) {
		return 5;
	}
	return action;
}

// Per-turn work contribution points for a Former executing the given order.
inline int FormerWorkContribution( const FormerWorkQuery& query ) {
	const int effective_action = ResolveTerraformingAction(
		query.action, query.altitude < 3, query.has_farm, query.has_road );

	int points = 2;
	if ( query.super_former ) {
		points *= 2;
	}
	if ( effective_action == 10 || effective_action == 11 ) {
		if ( query.xenoempathy_dome ) {
			points *= 2;
		}
	}
	else if ( query.weather_paradigm ) {
		points = ( points * 3 ) / 2;
	}
	return points;
}

// Compute Former per-turn work contribution and remaining-turn estimate.
inline FormerWorkEstimate EstimateFormerWork( const FormerWorkQuery& query ) {
	const bool is_sea = query.altitude < 3;
	const int effective_action = ResolveTerraformingAction(
		query.action, is_sea, query.has_farm, query.has_road );
	const int contribution = FormerWorkContribution( query );

	int turns = ( effective_action == 1 || effective_action == 6 )
		? query.advanced_rule_turns
		: query.rule_turns;

	if ( effective_action == 10 && query.fungicidal ) {
		turns /= 2;
	}

	if ( effective_action == 3 ) {
		// Mine / rocky-sensitive terrain scales by +50% on rolling and +100% on rocky.
		turns += ( turns * query.rockiness ) / 2;
	}
	else if ( effective_action == 5 || effective_action == 6 ) {
		// Road / Mag Tube terrain penalties.
		turns += query.has_forest ? 2 : query.rockiness;
		if ( query.has_river ) {
			turns += 1;
		}
		if ( query.has_fungus && query.altitude >= 2 ) {
			turns += 2;
		}
	}

	int remaining_work = turns * 2 - query.work_done;
	if ( query.moves_spent < query.speed_subunits ) {
		remaining_work -= contribution;
	}

	// Preserve C++ signed truncation toward zero for synthetic over-completed work counters.
	const int remaining_turns = ( remaining_work + contribution - 1 ) / contribution;
	return { contribution, remaining_turns };
}

struct ElevationFeeBase {
	int x = 0;
	int y = 0;
	int owner = 1;
	int population = 1;
};

struct ElevationFeeQuery {
	int target_x = 2;
	int target_y = 2;
	int map_width = 256;
	int altitude = 3;
	bool fungus = false;
	bool flat_map = true;
	int actor_faction = 1;
	bool doctrine_air_known = false;
	bool discount = false;
	bool pact_with_foreign = false;
	std::span< const ElevationFeeBase > bases;
};

struct ElevationFeeQuote {
	int energy_credits = 0;
	int final_base_search_distance = 9999;
};

// Staggered tile-step distance used by elevation fee scaling: (dx + dy) / 2.
inline int GetElevationTileDistance( int x1, int y1, int x2, int y2, int map_width, bool flat_map ) {
	int dx = std::abs( x1 - x2 );
	if ( !flat_map ) {
		dx = std::min( dx, map_width - dx );
	}
	const int dy = std::abs( y1 - y2 );
	return ( dx + dy ) / 2;
}

// Compute the elevation (raise/lower terrain) energy fee quote and final base search distance.
inline ElevationFeeQuote QuoteElevationFee( const ElevationFeeQuery& query ) {
	int64_t cost = 0;
	if ( query.altitude < 3 ) {
		const int factor = 5 - query.altitude;
		cost = int64_t( factor ) * factor * 4;
	}
	else {
		const int factor = query.altitude - 1;
		cost = int64_t( factor ) * factor;
	}

	if ( query.fungus && query.altitude >= 2 ) {
		cost *= 3;
	}
	if ( query.doctrine_air_known && query.altitude < 3 ) {
		cost /= 2;
	}

	// Search 1: nearest base belonging to the acting faction (using vector distance).
	const ElevationFeeBase* own_base = nullptr;
	int own_vdist = 9999;
	for ( const auto& base : query.bases ) {
		if ( base.owner == query.actor_faction ) {
			const int d = tile::GetVectorDistance(
				query.target_x, query.target_y, base.x, base.y, query.map_width, query.flat_map );
			if ( d < own_vdist ) {
				own_vdist = d;
				own_base = &base;
			}
		}
	}

	int own_tdist = 0;
	if ( own_base != nullptr ) {
		own_tdist = GetElevationTileDistance(
			query.target_x, query.target_y, own_base->x, own_base->y, query.map_width, query.flat_map );
		cost *= std::clamp( own_tdist, 1, 100 );
	}

	// Search 2: nearest foreign base (using vector distance).
	const ElevationFeeBase* foreign_base = nullptr;
	int foreign_vdist = 9999;
	for ( const auto& base : query.bases ) {
		if ( base.owner != query.actor_faction ) {
			const int d = tile::GetVectorDistance(
				query.target_x, query.target_y, base.x, base.y, query.map_width, query.flat_map );
			if ( d < foreign_vdist ) {
				foreign_vdist = d;
				foreign_base = &base;
			}
		}
	}

	if ( own_base != nullptr && foreign_base != nullptr && foreign_vdist > 0 && !query.pact_with_foreign ) {
		const int foreign_tdist = GetElevationTileDistance(
			query.target_x, query.target_y, foreign_base->x, foreign_base->y, query.map_width, query.flat_map );
		if ( foreign_tdist > 0 ) {
			const int64_t foreign_weight = ( int64_t( own_tdist ) * ( foreign_base->population + 2 ) ) / 3;
			const int64_t own_weight = std::max< int64_t >( 1, ( int64_t( foreign_tdist ) * ( own_base->population + 2 ) ) / 3 );
			if ( foreign_weight > own_weight ) {
				cost = ( cost * foreign_weight ) / own_weight;
			}
		}
	}

	if ( query.discount ) {
		cost /= 2;
	}
	cost = std::min< int64_t >( 30000, cost );

	return { int( cost ), foreign_vdist };
}

}
}
}// namespace game::backend::map
