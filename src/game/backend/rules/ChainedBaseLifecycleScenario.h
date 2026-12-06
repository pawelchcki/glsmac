#pragma once

#include "game/backend/base/BaseCaptureRules.h"
#include "game/backend/base/BaseGrowthLifecycleRules.h"
#include "game/backend/base/EnergyAllocationRules.h"
#include "game/backend/base/GarrisonPsychRules.h"
#include "game/backend/base/OrbitalOutputRules.h"
#include "game/backend/base/SpecialistRules.h"
#include "game/backend/ecology/EcoDamageRules.h"
#include "game/backend/map/TileYieldRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace game::backend::rules {

enum class LifecycleBackgroundKind : int {
	Arid = 0,
	Rainy = 1,
};

enum class LifecycleEastLandKind : int {
	Arid = 0,
	Farm = 1,
	Forest = 2,
	Borehole = 3,
};

struct ChainedBaseLifecycleInput {
	LifecycleBackgroundKind background = LifecycleBackgroundKind::Arid;
	LifecycleEastLandKind land = LifecycleEastLandKind::Arid;
	int population = 3;
	int food_store = -3;
	int saved_specialists = 0;
	int psych_tenths = 0;
	int social_talent = -3;
	uint32_t seed = 0u;
	int orbitals = 0;
	bool aerospace_complex = false;
	bool stockpile = false;
	bool probe_capture = false;
};

struct ChainedBaseLifecycleResult {
	// 1-3. tile_nutrients, tile_minerals, tile_energy
	map::ResourceTriple east_tile_yields = {};

	// 4. satellites
	std::array< int, 3 > orbital_intake = { 0, 0, 0 };

	// 5. worked_land
	uint32_t worked_mask = 1u;
	std::vector< int > worked_jobs;
	std::array< int, 3 > worked_intake = { 0, 0, 0 };
	int terraforming_weight = 0;

	// 6. nutrients
	int nutrient_consumption = 0;
	int nutrient_food_store = 0;
	int nutrient_food_surplus = 0;
	int nutrient_population = 0;
	int nutrient_talents = 0;
	int nutrient_drones = 0;

	// 7. minerals
	int mineral_surplus = 0;
	int eco_damage = 0;

	// 8. specialists
	std::vector< int > assigned_jobs;
	std::array< int, 3 > specialist_stage_income = { 0, 0, 0 };

	// 9. stockpile_entry
	int stockpile_entry_economy = 0;
	int stockpile_entry_mineral_surplus = 0;

	// 10. stockpile_exit
	int stockpile_exit_economy = 0;
	int stockpile_exit_mineral_surplus = 0;

	// 11. psych
	std::array< int, 3 > psych_income = { 0, 0, 0 };
	int psych_population = 0;
	int psych_food_store = 0;
	int psych_food_surplus = 0;
	int psych_talents = 0;
	int psych_drones = 0;

	// 12. growth
	int growth_population = 0;
	int growth_food_store = 0;
	int growth_food_surplus = 0;
	int growth_talents = 0;
	int growth_drones = 0;
	std::optional< int > growth_threshold = std::nullopt;
	std::vector< base::GrowthLifecycleEvent > growth_events;
	std::vector< std::string > growth_popups;

	// 13. happiness
	bool golden_age = false;
	bool drone_riot = false;
	bool riot_handler = false;
	int happiness_population = 0;
	int happiness_food_store = 0;
	int happiness_food_surplus = 0;
	int happiness_talents = 0;
	int happiness_drones = 0;
	std::vector< std::string > happiness_popups;

	// 14. plunder_quote
	int quote_credits = 0;
	int quote_captor_credits = 23;
	int quote_defender_credits = 997;
	int quote_owner = 2;
	int quote_population = 0;
	std::array< int, 2 > quote_position = { 12, 8 };
	std::vector< int > quote_facilities;

	// 15. captured
	int captured_owner = 1;
	int captured_population = 0;
	std::array< int, 2 > captured_position = { 12, 8 };
	std::vector< int > captured_facilities;
	int captured_captor_credits = 0;
	int captured_defender_credits = 0;
	int captured_captor_bases = 0;
	int captured_defender_bases = 0;
};

namespace detail {

struct LifecycleBaseState {
	int population = 3;
	int saved_specialists = 0;
	int food_store = 0;
	uint32_t worked_mask = 1u;
	std::vector< int > jobs;
	std::array< int, 3 > orbital_intake = { 0, 0, 0 };
	std::array< int, 3 > intake = { 0, 0, 0 };
	int terraforming_weight = 0;
	int nutrient_consumption = 0;
	int food_surplus = 0;
	int mineral_surplus = 0;
	int eco_damage = 0;
	std::array< int, 3 > specialist_stage_income = { 0, 0, 0 };
	int stockpile_entry_economy = 0;
	int stockpile_exit_economy = 0;
	std::array< int, 3 > final_income = { 0, 0, 0 };
	int talents = 0;
	int drones = 0;
};

inline map::ResourceTriple QueryEastLandYields( const LifecycleEastLandKind land ) {
	static constexpr std::array< int, 3 > kCapLiftTechs = { 49, 60, 59 };
	map::TileYieldQuery q;
	q.altitude = 3;
	q.rockiness = 0;
	q.techs = kCapLiftTechs;
	switch ( land ) {
		case LifecycleEastLandKind::Arid:
			q.rainfall = 0;
			q.surface = map::TileSurface::Bare;
			break;
		case LifecycleEastLandKind::Farm:
			q.rainfall = 2;
			q.surface = map::TileSurface::Farm;
			break;
		case LifecycleEastLandKind::Forest:
			q.rainfall = 0;
			q.surface = map::TileSurface::Forest;
			break;
		case LifecycleEastLandKind::Borehole:
			q.rainfall = 0;
			q.surface = map::TileSurface::Borehole;
			break;
	}
	return map::EvaluateTileYields( q ).yields;
}

inline map::ResourceTriple QueryBackgroundYields( const LifecycleBackgroundKind bg ) {
	map::TileYieldQuery q;
	q.altitude = 3;
	q.rockiness = 0;
	q.rainfall = ( bg == LifecycleBackgroundKind::Rainy ) ? 2 : 0;
	q.surface = map::TileSurface::Bare;
	return map::EvaluateTileYields( q ).yields;
}

inline uint32_t EastEcoItemBits( const LifecycleEastLandKind land ) {
	switch ( land ) {
		case LifecycleEastLandKind::Arid:
			return 0u;
		case LifecycleEastLandKind::Farm:
			return ecology::kEcoItemFarm;
		case LifecycleEastLandKind::Forest:
			return ecology::kEcoItemForest;
		case LifecycleEastLandKind::Borehole:
			return ecology::kEcoItemThermalBorehole;
	}
	return 0u;
}

inline void RunBaseRecalculation(
	const ChainedBaseLifecycleInput& input,
	const map::ResourceTriple& east_yields,
	const map::ResourceTriple& bg_yields,
	LifecycleBaseState& st ) {
	constexpr int kEastSlot = 2;
	constexpr int kHqDistance = 7;// vector distance from (12, 8) to faction 2's HQ
	constexpr int kAiPsychDifficulty = 3;
	constexpr int kLabsTenths = 2;

	// 1. Orbital intake (base_yield satellite hook).
	base::OrbitalOutputInput orb_req;
	orb_req.owner = 2;
	orb_req.base_slot = 0;
	orb_req.population = st.population;
	orb_req.aerospace_complex = input.aerospace_complex;
	orb_req.satellites = { input.orbitals, input.orbitals, input.orbitals, 0 };
	const base::OrbitalOutputResult orb_res = base::EvaluateOrbitalOutput( orb_req );
	st.orbital_intake = { orb_res.nutrient, orb_res.mineral, orb_res.energy };

	// 2. Base center (slot 0) + existing worked tiles + auto-assign remaining workers.
	// Base center produces (2, 1, 1) plus orbital intake.
	st.worked_mask |= 1u;
	int cur_n = 2 + orb_res.nutrient;
	int cur_m = 1 + orb_res.mineral;
	int cur_e = 1 + orb_res.energy;

	const auto tile_yield = [ & ]( const int slot ) -> map::ResourceTriple {
		return ( slot == kEastSlot ) ? east_yields : bg_yields;
	};

	int already_worked = 0;
	for ( int slot = 1; slot <= 20; ++slot ) {
		if ( ( st.worked_mask & ( 1u << slot ) ) != 0u ) {
			const auto y = tile_yield( slot );
			cur_n += y.nutrients;
			cur_m += y.minerals;
			cur_e += y.energy;
			++already_worked;
		}
	}

	const int desired_workers = std::max( 0, st.population - st.saved_specialists );
	int assigned_workers = already_worked;
	const int need_n = st.population * 2;
	const int need_m = st.population;

	while ( assigned_workers < desired_workers ) {
		const int def_n = std::max( 0, need_n - cur_n );
		const int def_m = std::max( 0, need_m - cur_m );

		int best_slot = -1;
		int best_score = 0;
		for ( int slot = 1; slot <= 20; ++slot ) {
			if ( ( st.worked_mask & ( 1u << slot ) ) != 0u ) {
				continue;
			}
			const auto y = tile_yield( slot );
			if ( y.nutrients == 0 && y.minerals == 0 && y.energy == 0 ) {
				continue;
			}
			const int n_hi = std::min( y.nutrients, def_n );
			const int n_lo = y.nutrients - n_hi;
			const int m_hi = std::min( y.minerals, def_m );
			const int m_lo = y.minerals - m_hi;
			const int score = n_hi * 33 + n_lo * 2 + m_hi * 18 + m_lo * 4 + y.energy * 2;
			if ( score > best_score ) {
				best_score = score;
				best_slot = slot;
			}
		}

		if ( best_slot < 0 ) {
			break;
		}
		st.worked_mask |= ( 1u << best_slot );
		const auto y = tile_yield( best_slot );
		cur_n += y.nutrients;
		cur_m += y.minerals;
		cur_e += y.energy;
		++assigned_workers;
	}

	const int specialist_count = std::max( 0, st.population - assigned_workers );
	st.jobs.assign( static_cast< size_t >( specialist_count ), static_cast< int >( base::SpecialistRole::Doctor ) );
	st.intake = { cur_n, cur_m, cur_e };

	// Radius terraforming weight (only east square has any terraforming improvement).
	const std::array< ecology::EcoTile, 1 > eco_tiles = { {
		ecology::EcoTile{
			kEastSlot,
			( st.worked_mask & ( 1u << kEastSlot ) ) != 0u,
			EastEcoItemBits( input.land ),
		},
	} };
	ecology::EcoFacilities eco_facs{};
	st.terraforming_weight = ecology::ComputeTerraformWeight( eco_facs, eco_tiles );

	// 3. base_nutrient
	st.nutrient_consumption = st.population * 2;
	st.food_surplus = st.intake[ 0 ] - st.nutrient_consumption;
	st.food_store = base::ApplyBaseNutrientStockSignRule( st.food_store, st.food_surplus );

	// 4. base_minerals
	ecology::BaseEcoDamageInput eco_req;
	eco_req.minerals = st.intake[ 1 ];
	eco_req.clean_mineral_modifier = 0;
	eco_req.planet = 0;
	eco_req.difficulty = kAiPsychDifficulty;
	eco_req.native_life = 1;
	eco_req.tech_ranking = 0;
	eco_req.transcendent_techs = 0;
	eco_req.unit_upkeep = 0;
	eco_req.tiles = eco_tiles;
	const ecology::BaseEcoDamageResult eco_res = ecology::EvaluateBaseEcoDamage( eco_req );
	st.mineral_surplus = eco_res.final_mineral_surplus;
	st.eco_damage = eco_res.eco_damage;

	// 5. base_energy: inefficiency -> raw split -> specialists -> facilities -> slider penalty -> stockpile -> psych.
	const int ineff = base::ComputeEnergyInefficiency( st.intake[ 2 ], kHqDistance, 0, false );
	const int energy_surplus = st.intake[ 2 ] - ineff;
	const base::EnergyTriplet raw_split = base::ComputeRawEnergySplit(
		energy_surplus, input.psych_tenths, kLabsTenths );

	// No upgrade techs owned: every specialist remains Doctor (+2 psych).
	const int spec_psych = specialist_count * 2;
	base::EnergyTriplet after_spec = raw_split;
	after_spec.psych += spec_psych;
	st.specialist_stage_income = { after_spec.economy, after_spec.psych, after_spec.labs };

	// Every target base has Energy Bank (+50% economy) and Network Node (+50% labs).
	base::EnergyFacilities energy_facs{};
	energy_facs.energy_bank = true;
	energy_facs.network_node = true;
	const base::EnergyTriplet with_facs = base::ApplyEnergyFacilities( after_spec, energy_facs );
	const base::EnergyTriplet after_penalty = base::ApplySliderImbalancePenalty(
		with_facs, 0, input.psych_tenths, kLabsTenths );
	st.stockpile_entry_economy = after_penalty.economy;

	base::StockpileEnergyInput sp_req;
	sp_req.mineral_surplus = st.mineral_surplus;
	sp_req.prior_economy = after_penalty.economy;
	sp_req.queued = input.stockpile;
	sp_req.was_queued = true;// prior queue item is always Stockpile Energy per contract
	sp_req.energy_grid = base::GrowthProjectHost::Unbuilt;
	st.stockpile_exit_economy = base::EvaluateStockpileEnergyEconomy( sp_req );

	st.final_income = { st.stockpile_exit_economy, after_penalty.psych, after_penalty.labs };

	// 6. base_psych (AI faction uses Librarian difficulty=3; workers = population - specialist_count).
	const int workers = std::max( 0, st.population - specialist_count );
	base::CitizenMood mood;
	mood.drones = std::max( 0, st.population - ( 6 - kAiPsychDifficulty ) );
	if ( input.social_talent < 0 ) {
		mood.drones -= input.social_talent;
	}
	else if ( input.social_talent > 0 ) {
		mood.talents += input.social_talent;
	}
	base::detail::NormalizeCitizenMood( workers, mood );

	mood.talents += st.final_income[ 1 ] / 2;
	base::detail::NormalizeCitizenMood( workers, mood );
	st.talents = mood.talents;
	st.drones = mood.drones;
}

}// namespace detail

inline ChainedBaseLifecycleResult RunChainedBaseLifecycleScenario( const ChainedBaseLifecycleInput& input ) {
	if ( input.population < 1 || input.population > 127 ) {
		throw std::invalid_argument( "Chained base lifecycle population out of range" );
	}
	if ( input.saved_specialists < 0 || input.saved_specialists > input.population ) {
		throw std::invalid_argument( "Chained base lifecycle saved_specialists out of range" );
	}
	if ( input.psych_tenths < 0 || input.psych_tenths > 8 ) {
		throw std::invalid_argument( "Chained base lifecycle psych_tenths must leave room for 2 labs_tenths" );
	}
	if ( input.orbitals < 0 || input.orbitals > 100 ) {
		throw std::invalid_argument( "Chained base lifecycle orbitals out of range" );
	}

	ChainedBaseLifecycleResult out;

	// 1-3. East tile resource_yield queries.
	const map::ResourceTriple east_yields = detail::QueryEastLandYields( input.land );
	const map::ResourceTriple bg_yields = detail::QueryBackgroundYields( input.background );
	out.east_tile_yields = east_yields;

	// 4-11. Initial base_yield -> base_nutrient -> base_minerals -> base_energy -> base_psych.
	detail::LifecycleBaseState st;
	st.population = input.population;
	st.saved_specialists = input.saved_specialists;
	st.food_store = input.food_store;
	st.worked_mask = 1u;

	detail::RunBaseRecalculation( input, east_yields, bg_yields, st );

	out.orbital_intake = st.orbital_intake;
	out.worked_mask = st.worked_mask;
	out.worked_jobs = st.jobs;
	out.worked_intake = st.intake;
	out.terraforming_weight = st.terraforming_weight;

	out.nutrient_consumption = st.nutrient_consumption;
	out.nutrient_food_store = st.food_store;
	out.nutrient_food_surplus = st.food_surplus;
	out.nutrient_population = st.population;
	out.nutrient_talents = 0;// base_psych has not run yet at nutrients checkpoint
	out.nutrient_drones = 0;

	out.mineral_surplus = st.mineral_surplus;
	out.eco_damage = st.eco_damage;

	out.assigned_jobs = st.jobs;
	out.specialist_stage_income = st.specialist_stage_income;

	out.stockpile_entry_economy = st.stockpile_entry_economy;
	out.stockpile_entry_mineral_surplus = st.mineral_surplus;
	out.stockpile_exit_economy = st.stockpile_exit_economy;
	out.stockpile_exit_mineral_surplus = st.mineral_surplus;

	out.psych_income = st.final_income;
	out.psych_population = st.population;
	out.psych_food_store = st.food_store;
	out.psych_food_surplus = st.food_surplus;
	out.psych_talents = st.talents;
	out.psych_drones = st.drones;

	// 12. base_growth (AI faction 2 on Citizen difficulty -> nutrient cost factor 13, hab limit 7).
	constexpr int kAiNutrientCostFactor = 13;
	constexpr int kHabLimit = 7;

	if ( st.food_store < 0 ) {
		out.growth_popups.emplace_back( "STARVE" );
		out.growth_events.push_back( base::GrowthLifecycleEvent{
			"starvation_loss", st.population, st.food_store } );
		--st.population;
		st.food_store = st.food_surplus;
	}
	else {
		const int threshold = ( st.population + 1 ) * kAiNutrientCostFactor;
		out.growth_threshold = threshold;
		if ( st.food_store >= threshold ) {
			if ( st.population >= kHabLimit ) {
				st.food_store = threshold / 2;
				out.growth_events.push_back( base::GrowthLifecycleEvent{
					"hab_limit_notice", st.population, st.food_store } );
				out.growth_popups.emplace_back( "POPULATIONLIMIT" );
				st.food_store += st.food_surplus;
				if ( st.food_surplus < 0 && st.food_store < -st.food_surplus * 5 ) {
					out.growth_events.push_back( base::GrowthLifecycleEvent{
						"shortage_tile_search", st.population, st.food_store } );
					const bool all_specialists = ( static_cast< int >( st.jobs.size() ) >= st.population );
					out.growth_popups.emplace_back( all_specialists ? "LOWNUTRIENTSPEC2" : "LOWNUTRIENTSPEC1" );
				}
			}
			else {
				++st.population;
				st.food_store = 0;
				out.growth_events.push_back( base::GrowthLifecycleEvent{
					"growth_recalculation", st.population, st.food_store } );
				// Full post-growth recalculation preserves existing worked tiles and assigns the new citizen.
				detail::RunBaseRecalculation( input, east_yields, bg_yields, st );
				st.food_store += st.food_surplus;
			}
		}
		else {
			st.food_store += st.food_surplus;
			if ( st.food_surplus < 0 && st.food_store < -st.food_surplus * 4 ) {
				out.growth_events.push_back( base::GrowthLifecycleEvent{
					"shortage_tile_search", st.population, st.food_store } );
				out.growth_popups.emplace_back( "LOWNUTRIENT" );
			}
		}
	}

	out.growth_population = st.population;
	out.growth_food_store = st.food_store;
	out.growth_food_surplus = st.food_surplus;
	out.growth_talents = st.talents;
	out.growth_drones = st.drones;

	// 13. happiness (base_drones)
	base::HappinessTransitionInput hap_req;
	hap_req.population = st.population;
	hap_req.talents = st.talents;
	hap_req.drones = st.drones;
	hap_req.prior_age = false;
	hap_req.prior_riot = false;
	hap_req.staple_turns = 0;
	hap_req.telepathic_matrix = base::GrowthProjectHost::Unbuilt;

	const base::HappinessTransitionResult hap_res = base::EvaluateHappinessTransition( hap_req );
	out.golden_age = hap_res.golden_age;
	out.drone_riot = hap_res.drone_riot;
	out.riot_handler = hap_res.riot_handler_entered;
	out.happiness_population = st.population;
	out.happiness_food_store = st.food_store;
	out.happiness_food_surplus = st.food_surplus;
	out.happiness_talents = st.talents;
	out.happiness_drones = st.drones;
	out.happiness_popups = hap_res.popup_requests;

	// 14 & 15. plunder_quote (steal_energy) & captured (capture_base).
	// Note: faction 2's cached pop_total retains the initial population sum (input.population + 4)
	// because base_growth mutated base.pop_size without recomputing faction-wide pop_total.
	constexpr int kInitialDefenderCredits = 997;
	constexpr int kInitialCaptorCredits = 23;
	constexpr int kDefenderHqPop = 4;

	std::vector< int > facilities = { 7, 8 };// Energy Bank (7), Network Node (8)
	if ( input.aerospace_complex ) {
		facilities.push_back( 29 );// Aerospace Complex (29)
	}

	const int cached_total_defender_pop = input.population + kDefenderHqPop;
	const int plunder = base::ComputeCaptureEnergyPlunderQuote(
		kInitialDefenderCredits, st.population, cached_total_defender_pop );

	out.quote_credits = plunder;
	out.quote_captor_credits = kInitialCaptorCredits;
	out.quote_defender_credits = kInitialDefenderCredits;
	out.quote_owner = 2;
	out.quote_population = st.population;
	out.quote_position = { 12, 8 };
	out.quote_facilities = facilities;

	// Delegate facility survival and population loss rules to BaseCaptureRules.h.
	const std::array< int, 1 > other_pops = { kDefenderHqPop };
	base::BaseCaptureInput cap_req;
	cap_req.population = st.population;
	cap_req.other_base_pops = other_pops;
	cap_req.defender_credits = kInitialDefenderCredits;
	cap_req.captor_credits = kInitialCaptorCredits;
	cap_req.facilities = facilities;
	cap_req.rng_seed = input.seed;
	cap_req.visible = false;
	cap_req.probe = input.probe_capture;
	cap_req.recapture = false;

	const base::BaseCaptureResult cap_res = base::EvaluateBaseCapture( cap_req );
	out.captured_owner = 1;
	out.captured_population = cap_res.bases[ 0 ].population;
	out.captured_position = { 12, 8 };
	out.captured_facilities = cap_res.bases[ 0 ].facilities;
	out.captured_captor_credits = kInitialCaptorCredits + plunder;
	out.captured_defender_credits = kInitialDefenderCredits - plunder;
	out.captured_captor_bases = cap_res.captor_bases;
	out.captured_defender_bases = cap_res.defender_bases;

	return out;
}

}// namespace game::backend::rules
