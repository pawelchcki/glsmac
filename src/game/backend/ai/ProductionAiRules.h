#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

namespace game::backend::ai {

// ---------------------------------------------------------------------------
// 1. ai.production_claimed.v1
// ---------------------------------------------------------------------------

struct ProductionPriorityRecommendation {
	bool active = false;
	int item = 0;
	int score = 0;
};

struct ProductionClaimedInput {
	int item = 0;
	int score = 0;
	ProductionPriorityRecommendation explore;
	ProductionPriorityRecommendation discover;
	ProductionPriorityRecommendation build;
	ProductionPriorityRecommendation conquer;
};

[[nodiscard]] inline int EvaluateProductionClaimed( const ProductionClaimedInput& in ) noexcept {
	const std::array< ProductionPriorityRecommendation, 4 > slots = {
		in.explore, in.discover, in.build, in.conquer };
	for ( const auto& slot : slots ) {
		if ( !slot.active && slot.item == in.item && in.score >= slot.score ) {
			return 1;
		}
	}
	return 0;
}

// ---------------------------------------------------------------------------
// 2. ai.production_retool_class.v1
// ---------------------------------------------------------------------------

struct ProductionRetoolClassInput {
	int base = 0;
	int item = 0;
	int queued = 0;
	int strictness = 0;
	std::vector< int > installed;
};

[[nodiscard]] inline int EvaluateProductionRetoolClass( const ProductionRetoolClassInput& in ) noexcept {
	auto has_facility = [ & ]( const int fac_id ) noexcept -> bool {
		for ( const int installed_id : in.installed ) {
			if ( installed_id == fac_id ) {
				return true;
			}
		}
		return false;
	};

	if ( in.item < 0 && in.queued < 0 && has_facility( -in.queued ) ) {
		return -1;
	}

	int strictness = in.strictness;
	if ( has_facility( 10 ) && strictness > 1 ) {
		// Skunkworks reduces retool strictness to category-level (1).
		strictness = 1;
	}

	if ( strictness == 0 ) {
		return 0;
	}
	if ( strictness == 1 ) {
		if ( in.item >= 0 ) {
			return 0;
		}
		if ( in.item <= -70 ) {
			return 1;
		}
		if ( in.item <= -65 ) {
			return 2;
		}
		return 3;
	}
	if ( strictness == 2 ) {
		return in.item <= -70 ? -70 : in.item;
	}
	return in.item;
}

// ---------------------------------------------------------------------------
// 3. ai.production_facility_upkeep.v1
// ---------------------------------------------------------------------------

struct FacilityUpkeepBonus {
	int kind = 0;
	int facility = 0;
};

struct ProductionFacilityUpkeepInput {
	int faction = 1;
	int facility = 1;
	int nominal_fee = 0;
	int prerequisite = -1;
	int difficulty = 0;
	std::vector< int > known_techs;
	std::vector< FacilityUpkeepBonus > bonuses;
};

[[nodiscard]] inline int EvaluateProductionFacilityUpkeep( const ProductionFacilityUpkeepInput& in ) noexcept {
	auto has_tech = [ & ]( const int tech_id ) noexcept -> bool {
		if ( tech_id < 0 || tech_id >= 88 ) {
			return false;
		}
		for ( const int owned : in.known_techs ) {
			if ( owned == tech_id ) {
				return true;
			}
		}
		return false;
	};

	// Command Center (facility 27) scales upkeep by best reactor, capped by difficulty tier.
	if ( in.facility == 27 ) {
		int best_reactor = 1;
		if ( has_tech( 2 ) ) {
			best_reactor = 4;
		}
		else if ( has_tech( 1 ) ) {
			best_reactor = 3;
		}
		else if ( has_tech( 0 ) ) {
			best_reactor = 2;
		}
		const int cap = ( in.difficulty + 1 ) / 2;
		return std::min( best_reactor, cap );
	}

	for ( const auto& bonus : in.bonuses ) {
		if ( bonus.facility != in.facility ) {
			continue;
		}
		if ( bonus.kind == 2 ) {
			return 0;
		}
		if ( bonus.kind == 12 ) {
			if ( in.prerequisite == -1 || has_tech( in.prerequisite ) ) {
				return 0;
			}
		}
	}
	return in.nominal_fee;
}

// ---------------------------------------------------------------------------
// 4. ai.production_wants_prototype.v1
// ---------------------------------------------------------------------------

struct PrototypeDesignSpec {
	int slot = 0;
	int flags = 0;
	int plan = 0;
	int triad = 0;
	int speed = 0;
	int mode = 0;
	int offense = 0;
	int armor = 0;
};

struct ProductionWantsPrototypeInput {
	int faction = 1;
	int design_slot = 0;
	PrototypeDesignSpec design;
	std::vector< PrototypeDesignSpec > alternatives;
	std::vector< int > armor_defenses;
};

[[nodiscard]] inline int EvaluateProductionWantsPrototype( const ProductionWantsPrototypeInput& in ) noexcept {
	// Only active and prototyped shared designs are considered.
	if ( ( in.design.flags & 5 ) != 5 ) {
		return 0;
	}
	const auto armor_defense = [ & ]( const int armor_idx ) noexcept -> int {
		if ( armor_idx < 0 || static_cast< size_t >( armor_idx ) >= in.armor_defenses.size() ) {
			return 0;
		}
		return in.armor_defenses[ static_cast< size_t >( armor_idx ) ];
	};

	const int target_def = armor_defense( in.design.armor );
	const int effective_target_def = target_def < 0 ? 2 : target_def;

	for ( const auto& alt : in.alternatives ) {
		if ( ( alt.flags & 5 ) != 5 ) {
			continue;
		}
		if ( alt.plan != in.design.plan || alt.triad != in.design.triad ) {
			continue;
		}
		if ( alt.mode <= 2 ) {
			if ( alt.offense < in.design.offense ) {
				continue;
			}
		}
		else {
			if ( alt.mode != in.design.mode ) {
				continue;
			}
		}
		if ( alt.armor != in.design.armor ) {
			const int alt_def = armor_defense( alt.armor );
			if ( alt_def < 0 || alt_def < effective_target_def ) {
				continue;
			}
		}
		if ( alt.speed < in.design.speed ) {
			continue;
		}
		return 0;
	}
	return 1;
}

// ---------------------------------------------------------------------------
// 5. ai.production_unit_choice.v1
// ---------------------------------------------------------------------------

enum class UnitChoiceTerrain : int {
	Arid = 0,
	Farm = 1,
	Forest = 2,
	Mine = 3,
	Rocky = 4,
};

struct ProductionUnitChoiceInput {
	int population = 1;
	int region_plan = 0;
	UnitChoiceTerrain terrain = UnitChoiceTerrain::Arid;
	bool garrison = false;
	int food_per_citizen = 2;
	bool former_available = false;
};

struct ProductionUnitChoiceOutput {
	int selected_item = 2;
	int second_item = 99999;
	int third_item = 2;
	int score = 0;
	std::array< int, 3 > intake = { 2, 1, 1 };
	std::array< int, 3 > surplus = { 0, 1, 1 };
	int worked_mask = 1;
	int talents = 0;
	int drones = 0;
	int queue_head = 2;
};

[[nodiscard]] inline ProductionUnitChoiceOutput EvaluateProductionUnitChoice(
	const ProductionUnitChoiceInput& in ) noexcept {
	ProductionUnitChoiceOutput out;
	out.queue_head = 2;
	out.talents = 0;

	static constexpr std::array< std::array< int, 3 >, 5 > kYields = { {
		{ 0, 0, 0 },// Arid
		{ 3, 0, 0 },// Farm
		{ 1, 2, 1 },// Forest
		{ 0, 4, 0 },// Mine
		{ 0, 1, 0 },// Rocky
	} };

	const int ti = static_cast< int >( in.terrain );
	const bool is_arid = ( in.terrain == UnitChoiceTerrain::Arid );
	const int workers = is_arid ? 0 : in.population;
	out.worked_mask = is_arid ? 1 : ( ( 1 << ( in.population + 1 ) ) - 1 );
	out.intake = {
		2 + workers * kYields[ static_cast< size_t >( ti ) ][ 0 ],
		1 + workers * kYields[ static_cast< size_t >( ti ) ][ 1 ],
		1 + workers * kYields[ static_cast< size_t >( ti ) ][ 2 ],
	};
	// No headquarters -> distance 16 -> energy inefficiency = intake[2] / 2.
	const int energy_loss = out.intake[ 2 ] / 2;
	out.surplus = {
		out.intake[ 0 ] - in.population * in.food_per_citizen,
		out.intake[ 1 ],
		out.intake[ 2 ] - energy_loss,
	};
	// Difficulty 3 (Librarian) grants 3 content citizens; garrison Scout pacifies 1 drone.
	out.drones = is_arid ? 0 : std::max( 0, in.population - 3 - ( in.garrison ? 1 : 0 ) );

	if ( in.region_plan == 2 ) {
		out.second_item = 99999;
		if ( !in.garrison ) {
			out.selected_item = 2;
			out.third_item = 2;
			out.score = in.former_available ? 6144 : 0;
		}
		else {
			out.selected_item = 128;
			out.third_item = 128;
			out.score = 4096;
		}
		return out;
	}

	if ( in.region_plan == 0 ) {
		if ( in.former_available ) {
			out.second_item = 1;
			out.third_item = 128;
			out.score = 288;
			out.selected_item = in.garrison ? 1 : 2;
		}
		else if ( !in.garrison ) {
			out.selected_item = 2;
			out.second_item = ( in.population == 1 ) ? 99999 : 0;
			out.third_item = 2;
			out.score = 0;
		}
		else {
			out.selected_item = 128;
			out.second_item = 0;
			out.third_item = 128;
			out.score = 3072;
		}
		return out;
	}

	if ( in.region_plan == 1 ) {
		if ( in.former_available ) {
			out.second_item = 1;
			out.score = 128;
			out.selected_item = in.garrison ? 1 : 2;
			out.third_item = in.garrison ? 128 : 2;
		}
		else if ( !in.garrison ) {
			out.selected_item = 2;
			out.second_item = ( in.population == 1 ) ? 99999 : 0;
			out.third_item = 2;
			out.score = 0;
		}
		else {
			out.selected_item = 128;
			out.second_item = 0;
			out.third_item = 128;
			out.score = 4096;
		}
		return out;
	}

	// Regional plans 3..8
	if ( in.former_available ) {
		out.second_item = 1;
		out.score = ( in.region_plan == 7 ) ? 2 : 16;
		out.selected_item = in.garrison ? 1 : 2;
		out.third_item = in.garrison ? 128 : 2;
		return out;
	}
	if ( !in.garrison ) {
		out.selected_item = 2;
		out.second_item = ( in.region_plan < 7 && in.population == 1 ) ? 99999 : 0;
		out.third_item = 2;
		out.score = ( in.region_plan >= 7 && in.population == 1 ) ? 4096 : 0;
		return out;
	}
	out.second_item = 0;
	out.score = 8192;
	const bool pick_scout = ( in.region_plan >= 8 )
		? ( in.population >= 7 )
		: ( in.population >= 3 && in.population <= 6 );
	out.selected_item = pick_scout ? 2 : 128;
	out.third_item = out.selected_item;
	return out;
}

}// namespace game::backend::ai
