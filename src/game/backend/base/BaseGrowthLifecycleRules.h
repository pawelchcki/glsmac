#pragma once

#include "game/backend/base/NutrientCost.h"

#include <algorithm>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace game::backend::base {

enum class GrowthProjectHost : int {
	Unbuilt = 0,
	Own = 1,
	Rival = 2,
};

enum class GrowthDecisionProjectSite : int {
	Absent = 0,
	Local = 1,
	OwnElsewhere = 2,
	Foreign = 3,
};

enum class BaseMoodState : int {
	Ordinary = 0,
	GoldenAge = 1,
	Riot = 2,
};

// Shared nutrient-step stock adjustment: negative surplus at zero stock sets -1,
// while non-negative surplus clears any negative deficit marker back to zero.
inline int ApplyBaseNutrientStockSignRule( const int stock, const int surplus ) {
	if ( surplus < 0 && stock == 0 ) {
		return -1;
	}
	if ( surplus >= 0 && stock < 0 ) {
		return 0;
	}
	return stock;
}

inline int ComputeEffectiveGrowthRating(
	const int social_growth,
	const bool has_childrens_creche,
	const bool has_golden_age ) {
	return social_growth
		+ ( has_childrens_creche ? 2 : 0 )
		+ ( has_golden_age ? 2 : 0 );
}

inline int ComputeRequiredHabFacility(
	const int population,
	const bool has_hab_complex,
	const bool has_habitation_dome,
	const int effective_hab_limit,
	const int effective_dome_limit ) {
	constexpr int kFacilityHabComplex = 24;
	constexpr int kFacilityHabitationDome = 25;
	if ( !has_hab_complex && population >= effective_hab_limit ) {
		return kFacilityHabComplex;
	}
	if ( !has_habitation_dome && population >= effective_dome_limit ) {
		return kFacilityHabitationDome;
	}
	return 0;
}

inline int ComputeBasePopulationGoal(
	const int population,
	const bool has_hab_complex,
	const bool has_habitation_dome,
	const int effective_hab_limit,
	const int effective_dome_limit ) {
	const int uncapped_goal = population + ( 36 - population ) / 6;
	if ( !has_hab_complex ) {
		return std::min( uncapped_goal, effective_hab_limit );
	}
	if ( !has_habitation_dome ) {
		return std::min( uncapped_goal, effective_dome_limit );
	}
	return uncapped_goal;
}

// --- base_lifecycle.growth_and_upkeep.v1: operation = "growth" ---

struct GrowthLifecycleInput {
	int social_growth = 0;
	bool creche = false;
	bool golden_age = false;
	bool hab_complex = false;
	bool hab_dome = false;
	bool objective = false;
	GrowthProjectHost cloning_vats = GrowthProjectHost::Unbuilt;
	int population = 1;
	int nutrient_storage = 0;
	int nutrient_intake = 2;
};

struct GrowthLifecycleEvent {
	std::string event;
	int population = 0;
	int storage = 0;
};

struct GrowthLifecycleResult {
	std::string checkpoint = "returned";
	int consumption = 0;
	int effective_growth = 0;
	std::vector< GrowthLifecycleEvent > events = {};
	int final_surplus = 0;
	int nutrient_cost_factor = 10;
	int population = 1;
	std::vector< std::string > popup_requests = {};
	int storage = 0;
	int storage_after_nutrients = 0;
	int surplus = 0;
	std::optional< int > threshold = std::nullopt;
};

inline GrowthLifecycleResult EvaluateBaseGrowthLifecycle( const GrowthLifecycleInput& input ) {
	constexpr int kHabLimit = 7;
	constexpr int kDomeLimit = 14;
	constexpr int kNutrientsPerCitizen = 2;
	constexpr int kAridBaseSquareNutrients = 2;

	GrowthLifecycleResult result;
	int pop = input.population;
	result.consumption = pop * kNutrientsPerCitizen;
	result.surplus = input.nutrient_intake - result.consumption;
	result.effective_growth = ComputeEffectiveGrowthRating(
		input.social_growth,
		input.creche,
		input.golden_age );
	result.nutrient_cost_factor = HumanNutrientFactor( 2, 10, result.effective_growth );

	int storage = ApplyBaseNutrientStockSignRule( input.nutrient_storage, result.surplus );
	result.storage_after_nutrients = storage;
	result.final_surplus = result.surplus;

	if ( storage < 0 ) {
		result.popup_requests.emplace_back( "STARVE" );
		if ( pop <= 1 && input.objective ) {
			storage = result.surplus;
		}
		else {
			result.events.push_back( GrowthLifecycleEvent{ "starvation_loss", pop, storage } );
			--pop;
			if ( pop <= 0 ) {
				result.checkpoint = "base_removal";
			}
			else {
				storage = result.surplus;
			}
		}
	}
	else {
		const int threshold = ( pop + 1 ) * result.nutrient_cost_factor;
		result.threshold = threshold;
		const bool is_boom =
			( input.cloning_vats == GrowthProjectHost::Own || result.effective_growth >= 6 )
			&& result.surplus >= 2;
		const bool needs_hab = ComputeRequiredHabFacility(
								   pop, input.hab_complex, input.hab_dome, kHabLimit, kDomeLimit )
			!= 0;

		if ( is_boom && !needs_hab ) {
			if ( pop < 127 ) {
				++pop;
			}
			result.events.push_back( GrowthLifecycleEvent{ "boom_recalculation", pop, storage } );
			result.final_surplus = kAridBaseSquareNutrients - pop * kNutrientsPerCitizen;
			storage = ApplyBaseNutrientStockSignRule( storage, result.final_surplus );
			if ( storage > threshold ) {
				storage = threshold;
			}
		}
		else if ( result.effective_growth <= -3 && storage >= threshold ) {
			result.events.push_back( GrowthLifecycleEvent{ "growth_rate_floor", pop, storage } );
			storage = threshold;
		}
		else if ( storage >= threshold ) {
			if ( needs_hab ) {
				storage = threshold / 2;
				result.events.push_back( GrowthLifecycleEvent{ "hab_limit_notice", pop, storage } );
				result.popup_requests.emplace_back( "POPULATIONLIMIT" );
				storage += result.final_surplus;
			}
			else {
				pop = static_cast< int >( static_cast< int8_t >( pop + 1 ) );
				storage = 0;
				result.events.push_back( GrowthLifecycleEvent{ "growth_recalculation", pop, storage } );
				result.final_surplus = kAridBaseSquareNutrients - pop * kNutrientsPerCitizen;
				storage = ApplyBaseNutrientStockSignRule( storage, result.final_surplus );
				storage += result.final_surplus;
			}
		}
		else {
			storage += result.final_surplus;
			if ( result.final_surplus < 0 && storage < -result.final_surplus * 4 ) {
				result.events.push_back( GrowthLifecycleEvent{ "shortage_tile_search", pop, storage } );
				result.popup_requests.emplace_back( "LOWNUTRIENT" );
			}
		}
	}

	result.population = pop;
	result.storage = storage;
	return result;
}

// --- base_lifecycle.growth_and_upkeep.v1: operation = "happiness" ---

struct HappinessTransitionInput {
	int population = 1;
	int talents = 0;
	int drones = 0;
	bool prior_age = false;
	bool prior_riot = false;
	int staple_turns = 0;
	GrowthProjectHost telepathic_matrix = GrowthProjectHost::Unbuilt;
};

struct HappinessTransitionResult {
	bool golden_age = false;
	bool drone_riot = false;
	std::vector< std::string > popup_requests = {};
	bool riot_handler_entered = false;
};

inline HappinessTransitionResult EvaluateHappinessTransition( const HappinessTransitionInput& input ) {
	HappinessTransitionResult result;
	result.golden_age = input.prior_age;
	result.drone_riot = input.prior_riot;

	const bool suppressed =
		input.staple_turns > 0
		|| input.telepathic_matrix == GrowthProjectHost::Own;

	if ( input.drones > input.talents ) {
		result.golden_age = false;
		if ( !suppressed ) {
			result.drone_riot = true;
			result.riot_handler_entered = true;
		}
		else if ( result.drone_riot ) {
			result.drone_riot = false;
			result.popup_requests.emplace_back( "DRONERIOTSOVER" );
		}
	}
	else if ( input.population >= 3
			  && input.drones == 0
			  && input.talents >= ( input.population + 1 ) / 2 ) {
		if ( !result.golden_age ) {
			result.golden_age = true;
			result.popup_requests.emplace_back( "GOLDENAGE" );
		}
		result.drone_riot = false;
	}
	else {
		if ( result.golden_age ) {
			result.golden_age = false;
			result.popup_requests.emplace_back( "GOLDENAGEOVER" );
		}
		if ( result.drone_riot ) {
			result.drone_riot = false;
			result.popup_requests.emplace_back( "DRONERIOTSOVER" );
		}
	}

	return result;
}

// --- base_lifecycle.growth_and_upkeep.v1: operation = "stockpile" ---

struct StockpileEnergyInput {
	int mineral_surplus = 0;
	int prior_economy = 17;
	bool queued = false;
	bool was_queued = false;
	GrowthProjectHost energy_grid = GrowthProjectHost::Unbuilt;
};

inline int EvaluateStockpileEnergyEconomy( const StockpileEnergyInput& input ) {
	int economy = input.prior_economy;
	if ( input.queued && input.was_queued && input.mineral_surplus > 0 ) {
		int contribution = ( input.mineral_surplus + 1 ) / 2;
		if ( input.energy_grid == GrowthProjectHost::Own ) {
			contribution = ( contribution * 5 + 3 ) / 4;
		}
		economy += contribution;
	}
	return economy;
}

// --- base_lifecycle.growth_and_upkeep.v1: operation = "colony" ---

struct ColonyPodCostInput {
	int population = 1;
	int difficulty = 0;
	int nutrient_storage = 0;
	bool objective = false;
	bool colony_plan = false;
};

struct ColonyPodCostResult {
	int population = 1;
	int storage = 0;
	bool base_removal_requested = false;
};

inline ColonyPodCostResult EvaluateColonyPodPopulationCost( const ColonyPodCostInput& input ) {
	ColonyPodCostResult result;
	result.population = input.population;
	result.storage = input.nutrient_storage;
	result.base_removal_requested = false;

	if ( !input.colony_plan ) {
		return result;
	}

	if ( result.storage < 0 ) {
		result.storage = 0;
	}
	if ( result.population > 1 ) {
		--result.population;
	}
	else if ( !input.objective && input.difficulty >= 2 ) {
		result.population = 0;
		result.base_removal_requested = true;
	}
	return result;
}

// --- base.nutrient_growth_decision.v1 ---

struct NutrientGrowthDecisionInput {
	int population = 1;
	bool hab_complex = false;
	bool habitation_dome = false;
	int hab_limit = 7;
	int dome_limit = 14;
	int population_rule = 0;
	GrowthDecisionProjectSite ascetic_virtues = GrowthDecisionProjectSite::Absent;
	GrowthDecisionProjectSite cloning_vats = GrowthDecisionProjectSite::Absent;
	bool creche = false;
	int growth = 0;
	BaseMoodState state = BaseMoodState::Ordinary;
	int intake = 2;
	int stock = 0;
};

struct NutrientAccountingSnapshot {
	int intake = 0;
	int consumption = 0;
	int surplus = 0;
	int growth_rating = 0;
	int stock = 0;
};

struct GrowthDecisionCheckpointResult {
	std::string checkpoint;
	int population = 1;
	int stock = 0;
	int recalculation_base_id = -1;
};

struct NutrientGrowthDecisionResult {
	int required_facility_id = 0;
	int population_goal = 0;
	NutrientAccountingSnapshot after_nutrient = {};
	GrowthDecisionCheckpointResult growth = {};
};

inline NutrientGrowthDecisionResult EvaluateNutrientGrowthDecision(
	const NutrientGrowthDecisionInput& input ) {
	constexpr int kActiveBaseSlot = 1;
	const auto is_owned_site = []( const GrowthDecisionProjectSite site ) {
		return site == GrowthDecisionProjectSite::Local
			|| site == GrowthDecisionProjectSite::OwnElsewhere;
	};

	const bool owns_ascetic = is_owned_site( input.ascetic_virtues );
	const bool owns_cloning = is_owned_site( input.cloning_vats );
	const int effective_hab_limit = input.hab_limit - input.population_rule + ( owns_ascetic ? 2 : 0 );
	const int effective_dome_limit = input.dome_limit - input.population_rule + ( owns_ascetic ? 2 : 0 );

	NutrientGrowthDecisionResult result;
	result.required_facility_id = ComputeRequiredHabFacility(
		input.population,
		input.hab_complex,
		input.habitation_dome,
		effective_hab_limit,
		effective_dome_limit );
	result.population_goal = ComputeBasePopulationGoal(
		input.population,
		input.hab_complex,
		input.habitation_dome,
		effective_hab_limit,
		effective_dome_limit );

	result.after_nutrient.intake = input.intake;
	result.after_nutrient.consumption = input.population * 2;
	result.after_nutrient.surplus = input.intake - result.after_nutrient.consumption;
	result.after_nutrient.growth_rating = ComputeEffectiveGrowthRating(
		input.growth,
		input.creche,
		input.state == BaseMoodState::GoldenAge );
	result.after_nutrient.stock = ApplyBaseNutrientStockSignRule(
		input.stock,
		result.after_nutrient.surplus );

	result.growth.population = input.population;
	result.growth.stock = result.after_nutrient.stock;
	result.growth.recalculation_base_id = -1;

	if ( result.growth.stock < 0 ) {
		result.growth.checkpoint = "starvation_notice_dispatch";
		return result;
	}

	const int cost_factor = HumanNutrientFactor( 2, 10, result.after_nutrient.growth_rating );
	const int threshold = ( input.population + 1 ) * cost_factor;
	const bool is_boom =
		( owns_cloning || result.after_nutrient.growth_rating >= 6 )
		&& result.after_nutrient.surplus >= 2;
	const bool needs_hab = result.required_facility_id != 0;

	if ( is_boom && !needs_hab ) {
		if ( result.growth.population < 127 ) {
			++result.growth.population;
		}
		result.growth.recalculation_base_id = kActiveBaseSlot;
		result.growth.checkpoint = "boom_before_recalculation";
	}
	else if ( result.after_nutrient.growth_rating <= -3 && result.growth.stock >= threshold ) {
		result.growth.stock = threshold;
		result.growth.checkpoint = "stagnation_return";
	}
	else if ( result.growth.stock >= threshold ) {
		if ( needs_hab ) {
			result.growth.stock = threshold / 2;
			result.growth.checkpoint = "hab_limit_before_notice";
		}
		else {
			result.growth.population = static_cast< int >(
				static_cast< int8_t >( result.growth.population + 1 ) );
			result.growth.stock = 0;
			result.growth.recalculation_base_id = kActiveBaseSlot;
			result.growth.checkpoint = "normal_growth_before_recalculation";
		}
	}
	else {
		result.growth.stock += result.after_nutrient.surplus;
		result.growth.checkpoint = "surplus_applied";
	}

	return result;
}

}// namespace game::backend::base
