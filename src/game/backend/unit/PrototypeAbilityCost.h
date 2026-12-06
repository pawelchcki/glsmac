#pragma once

#include "game/backend/unit/PrototypeCost.h"

#include <algorithm>
#include <cstdint>
#include <span>

namespace game {
namespace backend {
namespace unit {

struct AbilityCostEntry {
	int slot = 0;
	int cost_code = 0;
	bool land_surcharge = false;
};

struct PrototypeComponents {
	int chassis_cost = 1;
	int triad = 0;
	bool missile = false;
	int offense = 0;
	int weapon_mode = 0;
	int weapon_cost = 1;
	int armor_cost = 1;
	int reactor = 1;
};

// Ability-adjusted prototype cost in mineral rows (before map/faction factors).
// Abilities must be supplied in ascending slot order.
inline int PrototypeAbilityCost(
	const PrototypeComponents& components,
	std::span< const AbilityCostEntry > abilities ) {
	if ( components.missile && components.offense >= 99 ) {
		return components.weapon_cost;
	}

	const int base_rows = PrototypeBaseCost(
		components.chassis_cost,
		components.triad,
		components.missile,
		components.offense,
		components.weapon_mode,
		components.weapon_cost,
		components.armor_cost,
		components.reactor );

	int ability_factor = 0;
	int land_factor = 0;

	for ( const auto& ability : abilities ) {
		if ( ability_factor > 0 ) {
			ability_factor += 1;
		}
		int delta = 0;
		switch ( ability.cost_code ) {
			case -1:
				delta = std::min( 2, components.weapon_cost / components.armor_cost );
				break;
			case -2:
				delta = components.weapon_cost - 1;
				break;
			case -3:
				delta = components.armor_cost - 1;
				break;
			case -4:
				delta = components.chassis_cost - 1;
				break;
			case -5:
				delta = components.weapon_cost + components.armor_cost - 2;
				break;
			case -6:
				delta = components.weapon_cost + components.chassis_cost - 2;
				break;
			case -7:
				delta = components.armor_cost + components.chassis_cost - 2;
				break;
			default:
				delta = ability.cost_code;
				break;
		}
		ability_factor += delta;
		if ( ability.land_surcharge && components.triad == 0 ) {
			land_factor += 1;
		}
	}

	const int64_t total_factor = 4 + int64_t( ability_factor ) + int64_t( land_factor );
	return int( ( int64_t( base_rows ) * total_factor + 2 ) / 4 );
}

struct UpgradeDesignStats {
	int design_id = 0;
	int chassis_speed = 1;
	int weapon_cost = 1;
	int armor_cost = 1;
	int stored_rows = 0;
	bool prototyped = false;
};

// Single-unit upgrade quote in treasury energy credits (10 credits per raw unit).
inline int UpgradeEnergyQuote(
	const UpgradeDesignStats& source,
	const UpgradeDesignStats& target,
	bool owns_nano_factory ) {
	int64_t cost = int64_t( target.stored_rows );
	if ( target.design_id >= 64 && !target.prototyped ) {
		const int64_t proto_rows = ( 3 * cost + 1 ) / 2;
		cost = proto_rows * ( proto_rows + 1 );
	}

	cost += std::max( 0, target.weapon_cost - source.weapon_cost )
		+ std::max( 0, target.armor_cost - source.armor_cost )
		+ std::max( 0, target.chassis_speed - source.chassis_speed );

	if ( owns_nano_factory ) {
		cost /= 2;
	}

	return int( cost * 10 );
}

}
}
}// namespace game::backend::unit
