#pragma once

#include <cstdint>

namespace game {
namespace backend {
namespace map {

struct MovementTileState {
	int altitude = 3; // 0..2 water (2 = shelf), 3..7 land
	int rockiness = 0;// 0 flat, 1 rolling, 2 rocky
	bool has_base = false;
	bool has_road = false;
	bool has_tube = false;
	bool has_fungus = false;
	bool has_river = false;
	bool has_forest = false;
};

struct MovementStepQuery {
	MovementTileState source;
	MovementTileState destination;
	bool is_diagonal = true;// True for diagonal/seam steps (dx != 0 && dy != 0)
	int chassis = 0;        // 0..2 land (2 = hovertank), 3..4 sea, 5..8 air
	int chassis_speed = 1;  // Whole movement points 1..8
	int unit_slot = 0;      // Basic prototype slot 0..63
	int offense = 1;        // Signed weapon offense -1..127 (< 0 = psi)
	int plan = 0;           // Native unit plan 0..12
	int faction = 1;        // Moving faction 0..7 (0 = Planet/native life)
	int planet = 0;         // Faction PLANET rating -4..4
	int xeno_owner = -1;    // Xenoempathy Dome owner -1 or 0..7
	bool antigrav = false;  // Antigrav Struts ability
	bool toggle = false;    // Bypass rough terrain / forest check
	int road_rate = 3;      // Subunits per whole movement point 1..12
};

inline int MovementChassisTriad( int chassis ) {
	if ( chassis <= 2 ) {
		return 0;// Land
	}
	if ( chassis <= 4 ) {
		return 1;// Sea
	}
	return 2;// Air
}

// Adjacent tile movement cost in movement subunits (road_rate per whole point).
inline int MovementStepCost( const MovementStepQuery& query ) {
	const int triad = MovementChassisTriad( query.chassis );
	const int rr = query.road_rate;
	const bool owns_xeno = query.xeno_owner == query.faction;

	// Air units always spend one whole movement point per adjacent step.
	if ( triad == 2 ) {
		return rr;
	}

	// Sea units only pay a fungus penalty when entering shelf fungus (altitude == 2).
	if ( triad == 1 ) {
		if ( query.destination.altitude == 2 && query.destination.has_fungus ) {
			if ( query.faction == 0 || query.unit_slot == 9 || owns_xeno ) {
				return rr;
			}
			return 3 * rr;
		}
		return rr;
	}

	// Land unit stepping from or into water (coastal / embark / disembark).
	if ( query.destination.altitude < 3 || query.source.altitude < 3 ) {
		return rr;
	}

	// Non-native factions benefit from connected mag tubes, roads, and diagonal rivers.
	if ( query.faction != 0 ) {
		const bool src_tube = query.source.has_tube || query.source.has_base;
		const bool dst_tube = query.destination.has_tube || query.destination.has_base;
		if ( src_tube && dst_tube ) {
			return 0;
		}
		const bool src_road = query.source.has_road || query.source.has_base;
		const bool dst_road = query.destination.has_road || query.destination.has_base;
		if ( src_road && dst_road ) {
			return 1;
		}
		if ( query.is_diagonal && query.source.has_river && query.destination.has_river ) {
			return 1;
		}
	}

	int cost = rr;

	// Land fungus handling.
	if ( query.destination.has_fungus ) {
		if ( query.faction == 0 || query.unit_slot == 8 || query.unit_slot == 15 || owns_xeno ) {
			return 1;
		}
		if ( !query.antigrav && query.chassis != 2 && query.offense >= 0 ) {
			if ( query.planet >= 1 || query.plan == 9 || query.plan == 12 ) {
				return ( query.unit_slot == 19 ? 1 : query.chassis_speed ) * rr;
			}
			cost += 2 * rr;
		}
	}

	// Forest and rocky terrain penalties (ignored by hovertanks, antigrav, or toggle).
	if ( !query.toggle && !query.antigrav && query.chassis != 2 ) {
		if ( query.destination.has_forest ) {
			cost += rr;
		}
		if ( query.destination.rockiness == 2 ) {
			cost += rr;
		}
	}

	return cost;
}

}
}
}// namespace game::backend::map
