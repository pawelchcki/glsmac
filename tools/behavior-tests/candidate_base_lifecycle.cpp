#include "game/backend/base/BaseCaptureRules.h"
#include "game/backend/base/BaseGrowthLifecycleRules.h"
#include "game/backend/base/BaseProductionQuoteRules.h"
#include "game/backend/base/CommerceRules.h"
#include "game/backend/base/FacilityUpkeepRules.h"
#include "game/backend/base/OrbitalOutputRules.h"
#include "game/backend/base/SpecialistRules.h"

#include <array>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

int64_t ReadInt64( std::istringstream& input, const int64_t minimum, const int64_t maximum ) {
	int64_t value = 0;
	if ( !( input >> value ) || value < minimum || value > maximum ) {
		throw std::invalid_argument( "Invalid candidate base-lifecycle input integer" );
	}
	return value;
}

int ReadInt( std::istringstream& input, const int minimum, const int maximum ) {
	return static_cast< int >( ReadInt64( input, minimum, maximum ) );
}

uint32_t ReadUInt32( std::istringstream& input ) {
	const int64_t value = ReadInt64( input, 0, 4294967295LL );
	return static_cast< uint32_t >( value );
}

bool ReadBool( std::istringstream& input ) {
	return ReadInt( input, 0, 1 ) != 0;
}

const char* SpecialistRoleName( const game::backend::base::SpecialistRole role ) {
	static constexpr std::array< const char*, game::backend::base::kSpecialistRoleCount > kNames = {
		"technician",
		"doctor",
		"librarian",
		"engineer",
		"empath",
		"thinker",
		"transcend",
	};
	return kNames[ static_cast< size_t >( role ) ];
}

void PrintCitizenMoodJson( std::ostream& out, const game::backend::base::CitizenMood& mood ) {
	out << "{\"drones\":" << mood.drones
		<< ",\"superdrones\":" << mood.superdrones
		<< ",\"talents\":" << mood.talents << '}';
}

void PrintIntArrayJson( std::ostream& out, const std::vector< int >& values ) {
	out << '[';
	for ( size_t i = 0; i < values.size(); ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		out << values[ i ];
	}
	out << ']';
}

void PrintStringArrayJson( std::ostream& out, const std::vector< std::string >& values ) {
	out << '[';
	for ( size_t i = 0; i < values.size(); ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		out << '"' << values[ i ] << '"';
	}
	out << ']';
}

void EvaluateLine( std::istringstream& input, std::ostream& out ) {
	std::string operation;
	if ( !( input >> operation ) ) {
		throw std::invalid_argument( "Missing candidate base-lifecycle operation" );
	}

	if ( operation == "orbital_output" ) {
		game::backend::base::OrbitalOutputInput req;
		req.owner = ReadInt( input, 1, 7 );
		req.base_slot = ReadInt( input, 0, 7 );
		req.population = ReadInt( input, 1, 127 );
		req.aerospace_complex = ReadBool( input );
		req.space_elevator = static_cast< game::backend::base::OrbitalProjectHost >( ReadInt( input, 0, 3 ) );
		req.cloudbase_academy = static_cast< game::backend::base::OrbitalProjectHost >( ReadInt( input, 0, 3 ) );
		req.satellites.nutrient = ReadInt( input, 0, 1024 );
		req.satellites.mineral = ReadInt( input, 0, 1024 );
		req.satellites.energy = ReadInt( input, 0, 1024 );
		req.satellites.defense = ReadInt( input, 0, 1024 );

		const auto res = game::backend::base::EvaluateOrbitalOutput( req );
		out << "{\"energy\":" << res.energy
			<< ",\"fourth_intake_row\":" << res.fourth_intake_row
			<< ",\"mineral\":" << res.mineral
			<< ",\"nutrient\":" << res.nutrient << "}\n";
		return;
	}

	if ( operation == "specialists" ) {
		game::backend::base::SpecialistEvaluationInput req;
		const uint32_t tech_mask = static_cast< uint32_t >( ReadInt( input, 0, ( 1 << 5 ) - 1 ) );
		req.known_techs.fusion_power = ( tech_mask & ( 1u << 0 ) ) != 0;
		req.known_techs.planetary_networks = ( tech_mask & ( 1u << 1 ) ) != 0;
		req.known_techs.mind_machine_interface = ( tech_mask & ( 1u << 2 ) ) != 0;
		req.known_techs.centauri_meditation = ( tech_mask & ( 1u << 3 ) ) != 0;
		req.known_techs.secrets_of_alpha_centauri = ( tech_mask & ( 1u << 4 ) ) != 0;
		req.population = ReadInt( input, 1, 127 );
		req.minimum_size = ReadInt( input, 1, 16 );
		req.overflow = ReadInt( input, 0, 127 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.social_talent = ReadInt( input, -8, 8 );
		const bool has_edited = ReadBool( input );
		const int edited_slot = ReadInt( input, 0, 126 );
		if ( has_edited ) {
			req.edited_slot = edited_slot;
		}
		const int job_count = ReadInt( input, 0, 16 );
		std::vector< game::backend::base::SpecialistRole > jobs;
		jobs.reserve( static_cast< size_t >( job_count ) );
		for ( int i = 0; i < job_count; ++i ) {
			jobs.push_back( static_cast< game::backend::base::SpecialistRole >( ReadInt( input, 0, 6 ) ) );
		}
		req.jobs = jobs;

		const auto res = game::backend::base::EvaluateBaseSpecialists( req );
		out << "{\"assigned_jobs\":[";
		for ( size_t i = 0; i < res.assigned_jobs.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << '"' << SpecialistRoleName( res.assigned_jobs[ i ] ) << '"';
		}
		out << "],\"best_job\":\"" << SpecialistRoleName( res.best_job )
			<< "\",\"final_mood\":";
		PrintCitizenMoodJson( out, res.final_mood );
		out << ",\"offered_jobs\":[";
		for ( size_t i = 0; i < res.offered_jobs.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << '"' << SpecialistRoleName( res.offered_jobs[ i ] ) << '"';
		}
		out << "],\"psych_rows\":[";
		for ( size_t i = 0; i < res.psych_rows.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			PrintCitizenMoodJson( out, res.psych_rows[ i ] );
		}
		out << "],\"qualifies_for_golden_age\":" << ( res.qualifies_for_golden_age ? "true" : "false" )
			<< ",\"specialist_income\":{\"economy\":" << res.specialist_income.economy
			<< ",\"labs\":" << res.specialist_income.labs
			<< ",\"psych\":" << res.specialist_income.psych << "}}\n";
		return;
	}

	if ( operation == "ranked_commerce" ) {
		game::backend::base::RankedCommerceInput req;
		req.current_base = ReadInt( input, 0, 31 );
		req.convoy_energy = ReadInt( input, 0, 1024 );
		req.commerce_tech_count = ReadInt( input, 0, 8 );
		req.governor = ReadInt( input, -1, 7 );
		req.trade_passes = ReadInt( input, 0, 16 );
		req.trade_repeals = ReadInt( input, 0, 16 );
		req.empath_guild_base = ReadInt( input, -1, 31 );
		req.planetary_energy_grid_base = ReadInt( input, -1, 31 );

		const int base_count = ReadInt( input, 1, 32 );
		if ( req.current_base >= base_count ) {
			throw std::invalid_argument( "current_base out of range" );
		}
		std::vector< game::backend::base::CommerceBaseEntry > bases;
		bases.reserve( static_cast< size_t >( base_count ) );
		for ( int i = 0; i < base_count; ++i ) {
			game::backend::base::CommerceBaseEntry entry;
			entry.owner = ReadInt( input, 1, 7 );
			entry.gross_energy = ReadInt( input, 0, 16384 );
			bases.push_back( entry );
		}

		const int faction_count = ReadInt( input, 1, 7 );
		std::vector< game::backend::base::CommerceFactionState > factions;
		factions.reserve( static_cast< size_t >( faction_count ) );
		for ( int i = 0; i < faction_count; ++i ) {
			game::backend::base::CommerceFactionState fac;
			fac.slot = ReadInt( input, 1, 7 );
			fac.rule_commerce = ReadInt( input, 0, 10 );
			fac.pending_economy = ReadInt( input, -8, 10 );
			fac.owned_commerce_techs = ReadInt( input, 0, 8 );
			fac.sanction_turns = ReadInt( input, 0, 100 );
			fac.alien = ReadBool( input );
			factions.push_back( fac );
		}

		const int rel_count = ReadInt( input, 0, 6 );
		std::vector< game::backend::base::CommerceRelationEntry > relations;
		relations.reserve( static_cast< size_t >( rel_count ) );
		for ( int i = 0; i < rel_count; ++i ) {
			game::backend::base::CommerceRelationEntry rel;
			rel.peer = ReadInt( input, 1, 7 );
			rel.forward = static_cast< game::backend::base::DiplomaticStatus >( ReadInt( input, 0, 5 ) );
			rel.reverse = static_cast< game::backend::base::DiplomaticStatus >( ReadInt( input, 0, 5 ) );
			rel.atrocity_victim = ReadBool( input );
			relations.push_back( rel );
		}

		req.bases = bases;
		req.factions = factions;
		req.relations = relations;

		const auto res = game::backend::base::EvaluateRankedCommerce( req );
		out << "{\"current_rank\":" << res.current_rank
			<< ",\"effective_commerce\":[";
		for ( size_t i = 0; i < res.effective_commerce.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << res.effective_commerce[ i ];
		}
		out << "],\"energy_intake_after_trade\":" << res.energy_intake_after_trade
			<< ",\"export_energy\":[";
		for ( size_t i = 0; i < res.export_energy.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << res.export_energy[ i ];
		}
		out << "],\"import_energy\":[";
		for ( size_t i = 0; i < res.import_energy.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << res.import_energy[ i ];
		}
		out << "],\"partner_lookups\":[";
		for ( size_t i = 0; i < res.partner_lookups.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"base\":" << res.partner_lookups[ i ].base
				<< ",\"faction\":" << res.partner_lookups[ i ].faction << '}';
		}
		out << "]}\n";
		return;
	}

	if ( operation == "capture" ) {
		game::backend::base::BaseCaptureInput req;
		req.population = ReadInt( input, 1, 127 );
		req.defender_credits = ReadInt( input, -100000, 100000 );
		req.captor_credits = ReadInt( input, 0, 1000000 );
		req.market_reserve = ReadInt( input, 0, 100000 );
		req.market_deadline = ReadInt( input, 0, 1000 );
		req.rng_seed = ReadUInt32( input );
		req.visible = ReadBool( input );
		req.probe = ReadBool( input );
		req.recapture = ReadBool( input );
		req.objective = static_cast< game::backend::base::CaptureObjectiveMode >( ReadInt( input, 0, 3 ) );
		req.host_project = ReadBool( input );
		req.protected_home = ReadBool( input );
		req.shared_techs = ReadInt( input, 0, 64 );
		req.defender_only_techs = ReadInt( input, 0, 64 );
		req.spoils_of_war = ReadBool( input );
		req.faction_techsteal = ReadBool( input );
		req.follow_acquisition = ReadBool( input );

		const int other_count = ReadInt( input, 0, 2 );
		std::vector< int > other_pops;
		other_pops.reserve( static_cast< size_t >( other_count ) );
		for ( int i = 0; i < other_count; ++i ) {
			other_pops.push_back( ReadInt( input, 1, 127 ) );
		}

		const int fac_count = ReadInt( input, 0, 41 );
		std::vector< int > facs;
		facs.reserve( static_cast< size_t >( fac_count ) );
		int prev_fid = 0;
		for ( int i = 0; i < fac_count; ++i ) {
			const int fid = ReadInt( input, 1, 41 );
			if ( fid <= prev_fid ) {
				throw std::invalid_argument( "Capture facilities must be strictly ascending" );
			}
			prev_fid = fid;
			facs.push_back( fid );
		}

		req.other_base_pops = other_pops;
		req.facilities = facs;

		const auto res = game::backend::base::EvaluateBaseCapture( req );
		out << "{\"acquisition\":";
		if ( res.acquisition.has_value() ) {
			out << "{\"captor\":" << res.acquisition->captor
				<< ",\"selected\":" << res.acquisition->selected
				<< ",\"source\":" << res.acquisition->source
				<< ",\"tech_77_owners\":" << res.acquisition->tech_77_owners
				<< ",\"tech_77_source\":" << res.acquisition->tech_77_source << '}';
		}
		else {
			out << "null";
		}
		out << ",\"bases\":[";
		for ( size_t i = 0; i < res.bases.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			const auto& b = res.bases[ i ];
			out << "{\"assimilation_turns\":" << b.assimilation_turns
				<< ",\"facilities\":";
			PrintIntArrayJson( out, b.facilities );
			out << ",\"former_owner\":" << b.former_owner
				<< ",\"nerve_staple_turns\":" << b.nerve_staple_turns
				<< ",\"owner\":" << b.owner
				<< ",\"population\":" << b.population
				<< ",\"x\":" << b.x
				<< ",\"y\":" << b.y << '}';
		}
		out << "],\"captor_bases\":" << res.captor_bases
			<< ",\"captor_credits\":" << res.captor_credits
			<< ",\"captor_research\":" << res.captor_research
			<< ",\"defender_bases\":" << res.defender_bases
			<< ",\"defender_credits\":" << res.defender_credits
			<< ",\"energy_quote\":" << res.energy_quote
			<< ",\"genome_project_base\":" << res.genome_project_base
			<< ",\"market_deadline\":" << res.market_deadline
			<< ",\"market_reserve\":" << res.market_reserve
			<< ",\"merchant_exchange_base\":" << res.merchant_exchange_base
			<< ",\"tech_picker\":";
		if ( res.tech_picker.has_value() ) {
			out << "{\"captor\":" << res.tech_picker->captor
				<< ",\"mode\":" << res.tech_picker->mode
				<< ",\"source\":" << res.tech_picker->source << '}';
		}
		else {
			out << "null";
		}
		out << "}\n";
		return;
	}

	if ( operation == "growth_lifecycle" ) {
		game::backend::base::GrowthLifecycleInput req;
		req.social_growth = ReadInt( input, -8, 10 );
		req.creche = ReadBool( input );
		req.golden_age = ReadBool( input );
		req.hab_complex = ReadBool( input );
		req.hab_dome = ReadBool( input );
		req.objective = ReadBool( input );
		req.cloning_vats = static_cast< game::backend::base::GrowthProjectHost >( ReadInt( input, 0, 2 ) );
		req.population = ReadInt( input, 1, 127 );
		req.nutrient_storage = ReadInt( input, -1000, 4096 );
		req.nutrient_intake = ReadInt( input, 0, 1024 );

		const auto res = game::backend::base::EvaluateBaseGrowthLifecycle( req );
		out << "{\"checkpoint\":\"" << res.checkpoint
			<< "\",\"consumption\":" << res.consumption
			<< ",\"effective_growth\":" << res.effective_growth
			<< ",\"events\":[";
		for ( size_t i = 0; i < res.events.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"event\":\"" << res.events[ i ].event
				<< "\",\"population\":" << res.events[ i ].population
				<< ",\"storage\":" << res.events[ i ].storage << '}';
		}
		out << "],\"final_surplus\":" << res.final_surplus
			<< ",\"nutrient_cost_factor\":" << res.nutrient_cost_factor
			<< ",\"population\":" << res.population
			<< ",\"popup_requests\":";
		PrintStringArrayJson( out, res.popup_requests );
		out << ",\"storage\":" << res.storage
			<< ",\"storage_after_nutrients\":" << res.storage_after_nutrients
			<< ",\"surplus\":" << res.surplus
			<< ",\"threshold\":";
		if ( res.threshold.has_value() ) {
			out << *res.threshold;
		}
		else {
			out << "null";
		}
		out << "}\n";
		return;
	}

	if ( operation == "happiness" ) {
		game::backend::base::HappinessTransitionInput req;
		req.population = ReadInt( input, 1, 127 );
		req.talents = ReadInt( input, 0, req.population );
		req.drones = ReadInt( input, 0, req.population );
		req.prior_age = ReadBool( input );
		req.prior_riot = ReadBool( input );
		req.staple_turns = ReadInt( input, 0, 100 );
		req.telepathic_matrix = static_cast< game::backend::base::GrowthProjectHost >( ReadInt( input, 0, 2 ) );

		const auto res = game::backend::base::EvaluateHappinessTransition( req );
		out << "{\"drone_riot\":" << ( res.drone_riot ? "true" : "false" )
			<< ",\"golden_age\":" << ( res.golden_age ? "true" : "false" )
			<< ",\"popup_requests\":";
		PrintStringArrayJson( out, res.popup_requests );
		out << ",\"riot_handler_entered\":" << ( res.riot_handler_entered ? "true" : "false" )
			<< "}\n";
		return;
	}

	if ( operation == "stockpile" ) {
		game::backend::base::StockpileEnergyInput req;
		req.mineral_surplus = ReadInt( input, -1024, 4096 );
		req.prior_economy = ReadInt( input, 0, 4096 );
		req.queued = ReadBool( input );
		req.was_queued = ReadBool( input );
		req.energy_grid = static_cast< game::backend::base::GrowthProjectHost >( ReadInt( input, 0, 2 ) );

		const int economy = game::backend::base::EvaluateStockpileEnergyEconomy( req );
		out << "{\"economy\":" << economy << "}\n";
		return;
	}

	if ( operation == "colony" ) {
		game::backend::base::ColonyPodCostInput req;
		req.population = ReadInt( input, 1, 127 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.nutrient_storage = ReadInt( input, -1000, 4096 );
		req.objective = ReadBool( input );
		req.colony_plan = ReadBool( input );

		const auto res = game::backend::base::EvaluateColonyPodPopulationCost( req );
		out << "{\"base_removal_requested\":" << ( res.base_removal_requested ? "true" : "false" )
			<< ",\"population\":" << res.population
			<< ",\"storage\":" << res.storage << "}\n";
		return;
	}

	if ( operation == "nutrient_growth_decision" ) {
		game::backend::base::NutrientGrowthDecisionInput req;
		req.population = ReadInt( input, 1, 127 );
		req.hab_complex = ReadBool( input );
		req.habitation_dome = ReadBool( input );
		req.hab_limit = ReadInt( input, 1, 32 );
		req.dome_limit = ReadInt( input, 1, 64 );
		req.population_rule = ReadInt( input, -8, 8 );
		req.ascetic_virtues = static_cast< game::backend::base::GrowthDecisionProjectSite >( ReadInt( input, 0, 3 ) );
		req.cloning_vats = static_cast< game::backend::base::GrowthDecisionProjectSite >( ReadInt( input, 0, 3 ) );
		req.creche = ReadBool( input );
		req.growth = ReadInt( input, -8, 10 );
		req.state = static_cast< game::backend::base::BaseMoodState >( ReadInt( input, 0, 2 ) );
		req.intake = ReadInt( input, 0, 1024 );
		req.stock = ReadInt( input, -1000, 4096 );

		const auto res = game::backend::base::EvaluateNutrientGrowthDecision( req );
		out << "{\"after_nutrient\":{\"consumption\":" << res.after_nutrient.consumption
			<< ",\"growth_rating\":" << res.after_nutrient.growth_rating
			<< ",\"intake\":" << res.after_nutrient.intake
			<< ",\"stock\":" << res.after_nutrient.stock
			<< ",\"surplus\":" << res.after_nutrient.surplus
			<< "},\"growth\":{\"checkpoint\":\"" << res.growth.checkpoint
			<< "\",\"population\":" << res.growth.population
			<< ",\"recalculation_base_id\":" << res.growth.recalculation_base_id
			<< ",\"stock\":" << res.growth.stock
			<< "},\"population_goal\":" << res.population_goal
			<< ",\"required_facility_id\":" << res.required_facility_id << "}\n";
		return;
	}

	if ( operation == "facility_upkeep" ) {
		game::backend::base::FacilityUpkeepInput req;
		req.owner = ReadInt( input, 1, 7 );
		req.base_id = ReadInt( input, 0, 7 );
		req.has_prerequisite = ReadBool( input );
		req.best_reactor = ReadInt( input, 1, 4 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.project = static_cast< game::backend::base::UpkeepProjectSite >( ReadInt( input, 0, 2 ) );
		req.carry = ReadBool( input );
		req.credits = ReadInt( input, 0, 1000 );
		req.current_item = ReadInt( input, -41, 63 );
		req.industry = ReadInt( input, -3, 5 );

		const int fac_count = ReadInt( input, 0, 8 );
		std::vector< game::backend::base::UpkeepFacilitySpec > facs;
		facs.reserve( static_cast< size_t >( fac_count ) );
		int prev_fid = 0;
		for ( int i = 0; i < fac_count; ++i ) {
			game::backend::base::UpkeepFacilitySpec spec;
			spec.id = ReadInt( input, 1, 41 );
			if ( spec.id <= prev_fid ) {
				throw std::invalid_argument( "Upkeep facilities must be strictly ascending" );
			}
			prev_fid = spec.id;
			spec.upkeep = ReadInt( input, 0, 16 );
			spec.cost_rows = ReadInt( input, 1, 64 );
			facs.push_back( spec );
		}

		const int bonus_count = ReadInt( input, 0, 8 );
		std::vector< game::backend::base::UpkeepBonusRule > bonuses;
		bonuses.reserve( static_cast< size_t >( bonus_count ) );
		for ( int i = 0; i < bonus_count; ++i ) {
			game::backend::base::UpkeepBonusRule bonus;
			bonus.kind = static_cast< game::backend::base::UpkeepBonusKind >( ReadInt( input, 0, 1 ) );
			bonus.facility = ReadInt( input, 1, 41 );
			bonuses.push_back( bonus );
		}

		req.facilities = facs;
		req.bonuses = bonuses;

		const auto res = game::backend::base::EvaluateFacilityUpkeep( req );
		out << "{\"carry\":" << ( res.carry ? "true" : "false" )
			<< ",\"checkpoint\":\"" << res.checkpoint
			<< "\",\"credits\":" << res.credits
			<< ",\"facility_quotes\":";
		PrintIntArrayJson( out, res.facility_quotes );
		out << ",\"installed\":";
		PrintIntArrayJson( out, res.installed );
		out << ",\"maintenance_total\":" << res.maintenance_total << "}\n";
		return;
	}

	if ( operation == "facility_availability" ) {
		game::backend::base::FacilityAvailabilityInput req;
		req.facility = ReadInt( input, 1, 41 );
		req.prerequisite = static_cast< game::backend::base::FacilityPrereqStatus >( ReadInt( input, 0, 3 ) );
		req.site = static_cast< game::backend::base::FacilitySiteKind >( ReadInt( input, 0, 3 ) );
		req.expansion = ReadBool( input );
		req.alien = ReadBool( input );
		req.project = static_cast< game::backend::base::FacilityProjectGrant >( ReadInt( input, 0, 12 ) );
		req.host = static_cast< game::backend::base::FacilityProjectHost >( ReadInt( input, 0, 2 ) );
		req.queue_count = ReadInt( input, 0, 8 );

		const int inst_count = ReadInt( input, 0, 8 );
		std::vector< int > installed;
		installed.reserve( static_cast< size_t >( inst_count ) );
		for ( int i = 0; i < inst_count; ++i ) {
			installed.push_back( ReadInt( input, 1, 41 ) );
		}

		const int queue_len = ReadInt( input, 0, 8 );
		if ( req.queue_count > queue_len ) {
			throw std::invalid_argument( "queue_count exceeds queue length" );
		}
		std::vector< int > queue;
		queue.reserve( static_cast< size_t >( queue_len ) );
		for ( int i = 0; i < queue_len; ++i ) {
			queue.push_back( ReadInt( input, 1, 41 ) );
		}

		req.installed = installed;
		req.queue = queue;

		const auto res = game::backend::base::EvaluateFacilityAvailability( req );
		out << "{\"available\":" << ( res.available ? "true" : "false" )
			<< ",\"checkpoint\":\"" << res.checkpoint << "\"}\n";
		return;
	}

	if ( operation == "production_quote" ) {
		game::backend::base::BaseProductionQuoteInput req;
		req.unit_id = ReadInt( input, 0, 511 );
		req.base_id = ReadInt( input, 0, 7 );
		req.stored_rows = ReadInt( input, 0, 255 );
		req.plan = ReadInt( input, 0, 14 );
		req.offense = ReadInt( input, -1, 16 );
		req.brood_pit = ReadBool( input );
		req.prototyped = ReadBool( input );
		req.free_prototypes = ReadBool( input );
		req.skunkworks = ReadBool( input );
		req.difficulty = ReadInt( input, 0, 5 );
		req.triad = ReadInt( input, 0, 2 );
		req.reactor = ReadInt( input, 1, 4 );
		req.component_cost = ReadInt( input, 1, 32 );
		req.surcharge_percent = ReadInt( input, 0, 200 );

		const auto res = game::backend::base::EvaluateBaseProductionQuote( req );
		out << "{\"has_prototype_surcharge\":" << ( res.has_prototype_surcharge ? "true" : "false" )
			<< ",\"production_rows\":" << res.production_rows << "}\n";
		return;
	}

	throw std::invalid_argument( "Unknown candidate base-lifecycle operation" );
}

}// namespace

int main() {
	try {
		std::string line;
		while ( std::getline( std::cin, line ) ) {
			std::istringstream input( line );
			EvaluateLine( input, std::cout );
			std::string extra;
			if ( input >> extra ) {
				throw std::invalid_argument( "Trailing candidate base-lifecycle input" );
			}
		}
		if ( !std::cin.eof() ) {
			throw std::invalid_argument( "Cannot read candidate base-lifecycle input" );
		}
	}
	catch ( const std::exception& error ) {
		std::cerr << error.what() << '\n';
		return 1;
	}
	return 0;
}
