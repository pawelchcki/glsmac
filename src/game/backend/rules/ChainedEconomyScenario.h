#pragma once

#include "game/backend/base/EnergyAllocationRules.h"
#include "game/backend/base/GarrisonPsychRules.h"
#include "game/backend/base/HurryCostRules.h"
#include "game/backend/ecology/EcoDamageRules.h"
#include "game/backend/faction/SocialEngineeringRules.h"

#include <array>
#include <cstdint>
#include <span>
#include <stdexcept>
#include <vector>

namespace game::backend::rules {

enum class EconomyFacilitySet : int {
	Bare = 0,
	BankTheatre = 1,
	TreeNode = 2,
};

struct ChainedEconomyInput {
	faction::SocialModels models = { 0, 0, 0, 0 };
	int difficulty = 2;
	bool partial_payment_mode = false;
	int64_t partial_payment = 0;
	EconomyFacilitySet facilities = EconomyFacilitySet::Bare;
	int intake = 18;
	int psych_tenths = 1;
	std::span< const base::GarrisonUnitKind > units = {};
};

struct ChainedEconomyResult {
	// Step 1: switch_quote
	int switch_cost = 0;
	int64_t switch_quote_treasury = 0;

	// Step 2: switch_payment
	int switch_ledger = 0;
	faction::SocialModels pending_models = { 0, 0, 0, 0 };
	int64_t switch_payment_treasury = 0;

	// Step 3: policy_ratings
	faction::SocialModels current_models = { 0, 0, 0, 0 };
	faction::SocialRatings pending_ratings = {};

	// Step 4 & 5: hurry_quote & hurry_payment
	int hurry_cost = 0;
	int hurry_initial_minerals = 4;
	int hurry_target_minerals = 0;
	int64_t hurry_quote_treasury = 0;
	int hurry_final_minerals = 0;
	bool hurry_partial = false;
	int64_t hurry_payment_treasury = 0;

	// Steps 6, 7, 8: energy_split, energy_facilities, energy_final
	base::BaseEnergyResult energy = {};

	// Step 9 & 12: support & psych
	base::GarrisonPsychResult garrison_psych = {};

	// Steps 10 & 11: radius_scan & minerals
	ecology::BaseEcoDamageResult eco_damage = {};
};

// Synthetic model-1 social effects defined by the chained_scenarios.economy.v1 contract.
// Order: ECONOMY, EFFIC, SUPPORT, TALENT, MORALE, POLICE, GROWTH, PLANET, PROBE, INDUSTRY, RESEARCH.
inline constexpr std::array< faction::SocialRatings, faction::kSocialCategoryCount >
	kChainedEconomyModel1Effects = { {
		{ 0, 0, 2, 0, 1, 2, 0, 0, 0, 0, 0 },   // Politics
		{ 2, -2, 0, 0, 0, 0, 0, -2, 0, 2, 0 }, // Economics
		{ 0, 2, -1, 1, 0, 0, 1, 1, -1, -1, 1 },// Values
		{ 0, 1, 0, 0, 0, -2, 1, 2, 2, 0, -1 }, // Future society
	} };

inline ChainedEconomyResult RunChainedEconomyScenario( const ChainedEconomyInput& input ) {
	for ( const int model : input.models ) {
		if ( model < 0 || model > 1 ) {
			throw std::invalid_argument( "Chained economy model index must be 0 or 1" );
		}
	}
	if ( input.difficulty < 0 || input.difficulty > 5 ) {
		throw std::invalid_argument( "Chained economy difficulty must be in [0, 5]" );
	}
	if ( input.intake < 0 || input.intake > 12000 ) {
		throw std::invalid_argument( "Chained economy intake out of range" );
	}
	if ( input.psych_tenths < 0 || input.psych_tenths > 7 ) {
		throw std::invalid_argument( "Chained economy psych_tenths must leave room for 3 labs_tenths" );
	}

	ChainedEconomyResult out;

	// Initial faction state: model-0 policies, zero ledger, treasury determined by payment mode.
	const faction::SocialModels current_models = { 0, 0, 0, 0 };
	int64_t treasury = input.partial_payment_mode ? 120 : 2000;
	int ledger = 0;

	// Step 1: switch_quote (non-alien human confirmation upheaval cost).
	const int upheaval = faction::ComputeSocialUpheavalCredits(
		faction::StockFactionId::Gaians,
		current_models,
		input.models,
		true,
		input.difficulty );
	const int switch_cost = std::max( 0, upheaval - ledger );
	out.switch_cost = switch_cost;
	out.switch_quote_treasury = treasury;

	// Step 2: switch_payment.
	ledger += switch_cost;
	treasury -= switch_cost;
	out.switch_ledger = ledger;
	out.pending_models = input.models;
	out.switch_payment_treasury = treasury;

	// Step 3: policy_ratings (pending ratings take effect immediately; current_models stays 0 until next upkeep).
	out.current_models = current_models;
	faction::SocialRatings ratings = {};
	for ( int category = 0; category < faction::kSocialCategoryCount; ++category ) {
		if ( input.models[ static_cast< size_t >( category ) ] == 1 ) {
			const auto& delta = kChainedEconomyModel1Effects[ static_cast< size_t >( category ) ];
			for ( int factor = 0; factor < faction::kSocialFactorCount; ++factor ) {
				ratings[ static_cast< size_t >( factor ) ] += delta[ static_cast< size_t >( factor ) ];
			}
		}
	}
	out.pending_ratings = ratings;

	// Steps 4 & 5: hurry_quote & hurry_payment (Recreation Commons, 12 rows, 4 initial minerals).
	base::HurryQuoteInput hurry_req;
	hurry_req.item = -5;// Recreation Commons (ordinary facility)
	hurry_req.cost_rows = 12;
	hurry_req.minerals = 4;
	hurry_req.industry = ratings[ static_cast< size_t >( faction::SocialFactor::Industry ) ];
	hurry_req.map_size_level = 2;
	hurry_req.faction_id = 1;
	hurry_req.difficulty = input.difficulty;
	hurry_req.early_threshold = 10;
	hurry_req.faction_hurry_percent = 100;
	hurry_req.voice_built = false;
	hurry_req.credits = treasury;
	hurry_req.payment_kind = input.partial_payment_mode
		? base::HurryPaymentKind::Partial
		: base::HurryPaymentKind::Full;
	hurry_req.partial_payment = input.partial_payment;

	const base::HurryQuoteResult hurry_res = base::EvaluateBaseHurry( hurry_req );
	out.hurry_cost = hurry_res.full_cost_energy;
	out.hurry_initial_minerals = 4;
	out.hurry_target_minerals = hurry_res.target_minerals;
	out.hurry_quote_treasury = treasury;
	out.hurry_final_minerals = hurry_res.accumulated_minerals;
	out.hurry_partial = hurry_res.partial_hurry_flag;
	out.hurry_payment_treasury = hurry_res.energy_credits;

	// Steps 6, 7, 8: energy_split, energy_facilities, energy_final.
	base::BaseEnergyInput energy_req;
	energy_req.map_width = 16;
	energy_req.flat = true;
	energy_req.base_x = 8;
	energy_req.base_y = 8;
	energy_req.has_hq = true;
	energy_req.hq_x = 0;
	energy_req.hq_y = 0;
	energy_req.faction_id = 1;
	energy_req.efficiency = ratings[ static_cast< size_t >( faction::SocialFactor::Effic ) ];
	energy_req.intake = input.intake;
	energy_req.convoy_in = 0;
	energy_req.convoy_out = 0;
	energy_req.psych_tenths = input.psych_tenths;
	energy_req.labs_tenths = 3;
	if ( input.facilities == EconomyFacilitySet::BankTheatre ) {
		energy_req.facilities.energy_bank = true;
		energy_req.facilities.hologram_theatre = true;
	}
	else if ( input.facilities == EconomyFacilitySet::TreeNode ) {
		energy_req.facilities.tree_farm = true;
		energy_req.facilities.network_node = true;
	}
	out.energy = base::EvaluateBaseEnergyAllocation( energy_req );

	// Steps 9 & 12: support & psych (population 9, 2 bases total).
	base::GarrisonPsychInput garrison_req;
	garrison_req.population = 9;
	garrison_req.support = ratings[ static_cast< size_t >( faction::SocialFactor::Support ) ];
	garrison_req.police = ratings[ static_cast< size_t >( faction::SocialFactor::Police ) ];
	garrison_req.talent = ratings[ static_cast< size_t >( faction::SocialFactor::Talent ) ];
	garrison_req.difficulty = input.difficulty;
	garrison_req.psych = out.energy.final_output.psych;
	garrison_req.faction_base_count = 2;
	garrison_req.facilities.hologram_theatre = ( input.facilities == EconomyFacilitySet::BankTheatre );
	garrison_req.units = input.units;
	out.garrison_psych = base::EvaluateGarrisonSupportAndPsych( garrison_req );

	// Steps 10 & 11: radius_scan & minerals (20 non-base squares with road + thermal borehole, all worked).
	std::array< ecology::EcoTile, 20 > eco_tiles = {};
	for ( int slot = 0; slot < 20; ++slot ) {
		eco_tiles[ static_cast< size_t >( slot ) ] = ecology::EcoTile{
			slot + 1,
			true,
			ecology::kEcoItemRoad | ecology::kEcoItemThermalBorehole,
		};
	}

	ecology::BaseEcoDamageInput eco_req;
	eco_req.minerals = 32;
	eco_req.clean_mineral_modifier = 0;
	eco_req.planet = ratings[ static_cast< size_t >( faction::SocialFactor::Planet ) ];
	eco_req.difficulty = input.difficulty;
	eco_req.native_life = 1;
	eco_req.tech_ranking = 36;
	eco_req.transcendent_techs = 0;
	eco_req.convoy_in = 0;
	eco_req.convoy_out = 0;
	eco_req.unit_upkeep = out.garrison_psych.upkeep_minerals;
	eco_req.facilities.tree_farm = ( input.facilities == EconomyFacilitySet::TreeNode );
	eco_req.tiles = eco_tiles;
	out.eco_damage = ecology::EvaluateBaseEcoDamage( eco_req );

	return out;
}

}// namespace game::backend::rules
