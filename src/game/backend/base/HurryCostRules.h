#pragma once

#include "game/backend/base/ProductionCost.h"

#include <algorithm>
#include <cstdint>
#include <stdexcept>

namespace game::backend::base {

enum class HurryPaymentKind {
	QuoteOnly,
	Full,
	Partial,
};

struct HurryQuoteInput {
	int item = 0;
	int cost_rows = 1;
	int minerals = 0;
	int industry = 0;
	int map_size_level = 2;
	int faction_id = 1;
	int difficulty = 0;
	int early_threshold = 10;
	int faction_hurry_percent = 100;
	bool voice_built = false;
	int64_t credits = 0;
	HurryPaymentKind payment_kind = HurryPaymentKind::QuoteOnly;
	int64_t partial_payment = 0;
	int mineral_rule_factor = 10;
};

struct HurryQuoteResult {
	int full_cost_energy = 0;
	int target_minerals = 0;
	int accumulated_minerals = 0;
	int64_t energy_credits = 0;
	bool partial_hurry_flag = false;
};

// Compute total whole minerals needed to complete an item for a human base.
inline int ComputeHurryTargetMinerals(
	const int cost_rows,
	const int map_size_level,
	const int industry,
	const int mineral_rule_factor = 10 ) {
	if ( cost_rows < 1 || cost_rows > 1000 ) {
		throw std::invalid_argument( "Invalid hurry cost_rows" );
	}
	const int factor = HumanMineralFactor( map_size_level, mineral_rule_factor, industry );
	return cost_rows * factor;
}

// Compute the full hurry quote in whole energy credits for a human base window.
// Signed item IDs follow SMACX convention:
//   item >= 0:       unit prototype
//   -69 <= item < 0: ordinary or orbital facility
//   item <= -70:     secret project
inline int ComputeHurryFullCost(
	const int item,
	const int target_minerals,
	const int minerals,
	const int early_threshold,
	const int faction_hurry_percent,
	const bool voice_built,
	const int mineral_factor ) {
	const int remaining = std::max( 0, target_minerals - minerals );
	if ( remaining == 0 ) {
		return 0;
	}

	int64_t cost = 0;
	if ( item >= 0 ) {
		// Unit hurry curve: quadratic plus linear term, doubled below early threshold.
		const int64_t rem = remaining;
		cost = ( rem * rem ) / 20 + 2 * rem;
		if ( minerals < early_threshold ) {
			cost *= 2;
		}
	}
	else if ( item > -70 ) {
		// Ordinary and orbital facilities: 2 credits/mineral, doubled below early threshold.
		cost = 2 * static_cast< int64_t >( remaining );
		if ( minerals < early_threshold ) {
			cost *= 2;
		}
	}
	else {
		// Secret projects: 4 credits/mineral, doubled independently below early
		// threshold and below four production rows.
		cost = 4 * static_cast< int64_t >( remaining );
		if ( minerals < early_threshold ) {
			cost *= 2;
		}
		const int project_threshold = 4 * mineral_factor;
		if ( minerals < project_threshold ) {
			cost *= 2;
		}
	}

	if ( voice_built ) {
		cost *= 2;
	}

	cost = ( cost * faction_hurry_percent ) / 100;
	return static_cast< int >( cost );
}

// Evaluate a human base hurry quote and optional confirmed full or partial payment.
inline HurryQuoteResult EvaluateBaseHurry( const HurryQuoteInput& input ) {
	const int mineral_factor = HumanMineralFactor(
		input.map_size_level,
		input.mineral_rule_factor,
		input.industry );
	const int target = input.cost_rows * mineral_factor;
	const int remaining = std::max( 0, target - input.minerals );
	const int full_cost = ComputeHurryFullCost(
		input.item,
		target,
		input.minerals,
		input.early_threshold,
		input.faction_hurry_percent,
		input.voice_built,
		mineral_factor );

	HurryQuoteResult result;
	result.full_cost_energy = full_cost;
	result.target_minerals = target;
	result.accumulated_minerals = input.minerals;
	result.energy_credits = input.credits;
	result.partial_hurry_flag = false;

	if ( input.payment_kind == HurryPaymentKind::QuoteOnly ) {
		return result;
	}

	if ( input.payment_kind == HurryPaymentKind::Full ) {
		result.energy_credits -= full_cost;
		result.accumulated_minerals = target;
		result.partial_hurry_flag = false;
		return result;
	}

	// Confirmed partial payment: clamp spending to available treasury, credit
	// proportional whole minerals, and mark the base's partial-hurry flag.
	const int64_t spent = std::clamp< int64_t >( input.partial_payment, 0, input.credits );
	if ( spent > 0 && full_cost > 0 ) {
		const int64_t added = ( spent * remaining ) / full_cost;
		result.accumulated_minerals += static_cast< int >( added );
		result.energy_credits -= spent;
	}
	result.partial_hurry_flag = true;
	return result;
}

}// namespace game::backend::base
