#include "game/backend/ai/ColonyFormerUpgradeAiRules.h"
#include "game/backend/ai/DiplomacyAiRules.h"
#include "game/backend/ai/GovernorAiRules.h"
#include "game/backend/ai/ProductionAiRules.h"
#include "game/backend/ai/SocialAiRules.h"
#include "game/backend/faction/SmaxExpansionRules.h"
#include "game/backend/faction/SmaxNativeRules.h"
#include "game/backend/faction/SmaxProjectRules.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace ai = game::backend::ai;
namespace base_rules = game::backend::base;
namespace faction = game::backend::faction;

namespace {

int ReadInt( std::istringstream& input, const int64_t minimum, const int64_t maximum ) {
	int64_t value = 0;
	if ( !( input >> value ) || value < minimum || value > maximum ) {
		throw std::invalid_argument( "Invalid candidate input integer" );
	}
	return static_cast< int >( value );
}

uint32_t ReadU32( std::istringstream& input, const uint64_t maximum = 0xFFFFFFFFull ) {
	uint64_t value = 0;
	if ( !( input >> value ) || value > maximum ) {
		throw std::invalid_argument( "Invalid candidate input uint32" );
	}
	return static_cast< uint32_t >( value );
}

bool ReadBool( std::istringstream& input ) {
	return ReadInt( input, 0, 1 ) != 0;
}

template< size_t N >
void WriteIntArray( std::ostringstream& out, const std::array< int, N >& values ) {
	out << '[';
	for ( size_t i = 0; i < N; ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		out << values[ i ];
	}
	out << ']';
}

void WriteEnergyTriplet( std::ostringstream& out, const base_rules::EnergyTriplet& t ) {
	out << "{\"economy\":" << t.economy
		<< ",\"labs\":" << t.labs
		<< ",\"psych\":" << t.psych << '}';
}

void WriteCitizenMood( std::ostringstream& out, const base_rules::CitizenMood& m ) {
	out << "{\"drones\":" << m.drones
		<< ",\"superdrones\":" << m.superdrones
		<< ",\"talents\":" << m.talents << '}';
}

ai::AttackProfile ReadAttackProfile( std::istringstream& input ) {
	ai::AttackProfile p;
	p.base_count = ReadInt( input, 0, 1024 );
	p.fight = ReadInt( input, -2, 2 );
	p.difficulty = ReadInt( input, 0, 5 );
	p.major_atrocities = ReadInt( input, 0, 1000 );
	p.commerce_bonus = ReadInt( input, 0, 1000 );
	p.blemishes = ReadInt( input, 0, 1000 );
	p.morale_pending = ReadInt( input, -16, 16 );
	p.rule_morale = ReadInt( input, -16, 16 );
	p.best_weapon = ReadInt( input, 0, 255 );
	p.best_armor = ReadInt( input, 0, 255 );
	p.military_strength = ReadInt( input, 0, 1000000 );
	p.alien = ReadBool( input );
	return p;
}

std::string Evaluate( std::istringstream& input ) {
	std::string op;
	if ( !( input >> op ) ) {
		throw std::invalid_argument( "Missing candidate operation" );
	}
	std::ostringstream out;

	// ------------------------------------------------------------------------
	// Part A: SMAX Expansion Mechanics
	// ------------------------------------------------------------------------

	if ( op == "smax_generators" ) {
		faction::GeneratorCensusInput req;
		req.alien_mask = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.minimum_population = ReadInt( input, 0, 10000 );
		const int count = ReadInt( input, 0, 128 );
		std::vector< faction::GeneratorBaseRecord > bases;
		bases.reserve( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			faction::GeneratorBaseRecord rec;
			rec.owner = ReadInt( input, 1, 7 );
			rec.population = ReadInt( input, 0, 127 );
			rec.facility_bits = ReadU32( input );
			bases.push_back( rec );
		}
		req.bases = bases;
		const auto rows = faction::EvaluateProgenitorGenerators( req );
		out << "{\"factions\":[";
		for ( size_t i = 0; i < rows.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"active\":" << rows[ i ].active
				<< ",\"active_without_counter\":" << rows[ i ].active_without_counter
				<< ",\"faction\":" << rows[ i ].faction
				<< ",\"undersized\":" << rows[ i ].undersized << '}';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "smax_convene" ) {
		faction::CouncilConveneInput req;
		req.alien_mask = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.living_mask = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.human_mask = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.current_player = ReadInt( input, 1, 7 );
		req.guild_owner = ReadInt( input, 0, 7 );
		for ( size_t i = 0; i < 7; ++i ) {
			req.commlink_masks[ i ] = static_cast< uint8_t >( ReadU32( input, 255u ) );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.alternate_contact_masks[ i ] = static_cast< uint8_t >( ReadU32( input, 255u ) );
		}
		req.sunspot_turns = ReadInt( input, 0, 10000 );
		req.disable_council = ReadBool( input );
		req.editor = ReadBool( input );
		req.omniscient = ReadBool( input );
		req.pbem = ReadBool( input );
		req.session_pending = ReadBool( input );
		req.multiplayer = ReadBool( input );
		const auto rows = faction::EvaluateCouncilConvene( req );
		out << "{\"factions\":[";
		for ( size_t i = 0; i < rows.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"can_convene\":" << ( rows[ i ].can_convene ? "true" : "false" )
				<< ",\"faction\":" << rows[ i ].faction << '}';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "smax_ability" ) {
		faction::PrototypeAbilityQuery req;
		req.design = ReadInt( input, 0, 511 );
		req.weapon = ReadInt( input, 0, 25 );
		req.alien = ReadBool( input );
		req.installed_mask = ReadU32( input );
		req.query_mask = ReadU32( input );
		req.nethack_owner = ReadInt( input, -1, 7 );
		const int rule_count = ReadInt( input, 0, 32 );
		std::vector< faction::FreeAbilityRule > rules;
		rules.reserve( static_cast< size_t >( rule_count ) );
		for ( int i = 0; i < rule_count; ++i ) {
			faction::FreeAbilityRule r;
			r.slot = ReadInt( input, 0, 28 );
			r.gate = static_cast< faction::AbilityTechGate >( ReadInt( input, 0, 5 ) );
			rules.push_back( r );
		}
		req.free_rules = rules;
		out << "{\"has_ability\":" << ( faction::EvaluatePrototypeHasAbility( req ) ? "true" : "false" ) << '}';
		return out.str();
	}

	if ( op == "smax_psych" ) {
		faction::SmaxFactionPsychInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.population = ReadInt( input, 1, 127 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.police = ReadInt( input, -16, 16 );
		req.psych = ReadInt( input, 0, 1000 );
		req.nodrone = ReadInt( input, 0, 16 );
		req.wormpolice = ReadBool( input );
		req.brood_pit = ReadBool( input );
		const int count = ReadInt( input, 0, 32 );
		std::vector< faction::SmaxGarrisonUnitKind > garrison;
		garrison.reserve( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			garrison.push_back( static_cast< faction::SmaxGarrisonUnitKind >( ReadInt( input, 0, 7 ) ) );
		}
		req.garrison = garrison;
		const auto res = faction::EvaluateSmaxFactionPsych( req );
		out << "{\"final\":";
		WriteCitizenMood( out, res.final_mood );
		out << ",\"psych_rows\":[";
		for ( size_t i = 0; i < res.psych_rows.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			WriteCitizenMood( out, res.psych_rows[ i ] );
		}
		out << "]}";
		return out.str();
	}

	if ( op == "smax_tech_share" ) {
		faction::TechShareInput req;
		req.source = ReadInt( input, 1, 7 );
		req.recipient = ReadInt( input, 1, 7 );
		req.tech = ReadInt( input, 0, 88 );
		req.threshold = ReadInt( input, 0, 8 );
		req.owners = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.pacts = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.infiltrated = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.aliens = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.governor = ReadInt( input, -1, 7 );
		req.guild_owner = ReadInt( input, -1, 7 );
		req.techshare = ReadBool( input );
		req.expansion = ReadBool( input );
		const auto res = faction::EvaluateTechShare( req );
		out << "{\"counted_owners\":";
		if ( res.counted_owners.has_value() ) {
			out << *res.counted_owners;
		}
		else {
			out << "null";
		}
		out << ",\"share_call\":";
		if ( res.share_call.has_value() ) {
			out << "{\"recipient\":" << res.share_call->recipient
				<< ",\"sharing_flag\":" << res.share_call->sharing_flag
				<< ",\"source\":" << res.share_call->source
				<< ",\"tech\":" << res.share_call->tech << '}';
		}
		else {
			out << "null";
		}
		out << '}';
		return out.str();
	}

	if ( op == "smax_tech_conquest" ) {
		faction::TechConquestInput req;
		req.captor = ReadInt( input, 1, 7 );
		req.victim = ReadInt( input, 1, 7 );
		req.population = ReadInt( input, 0, 127 );
		req.tech_ranking = ReadInt( input, 0, 1000 );
		req.research = ReadInt( input, 0, 1000000 );
		req.victim_techs = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.captor_techs = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.techsteal = ReadBool( input );
		req.spoils = ReadBool( input );
		const auto res = faction::EvaluateTechConquest( req );
		out << "{\"research\":" << res.research << ",\"steal_call\":";
		if ( res.steal_call.has_value() ) {
			out << "{\"captor\":" << res.steal_call->captor
				<< ",\"mode\":" << res.steal_call->mode
				<< ",\"victim\":" << res.steal_call->victim << '}';
		}
		else {
			out << "null";
		}
		out << '}';
		return out.str();
	}

	if ( op == "smax_native_lifecycle" ) {
		faction::WildNativeLifecycleInput req;
		req.prototype = ReadInt( input, 0, 511 );
		req.turn = ReadInt( input, 0, 100000 );
		req.vehicle_state = ReadU32( input );
		req.vehicle_flags = static_cast< uint16_t >( ReadU32( input, 0xFFFFu ) );
		req.opponent = ReadInt( input, 0, 7 );
		req.major_atrocities = ReadInt( input, 0, 1000 );
		req.tectonic_detonations = ReadInt( input, 0, 1000 );
		out << "{\"lifecycle\":" << faction::EvaluateWildNativeLifecycle( req ) << '}';
		return out.str();
	}

	if ( op == "smax_native_tower" ) {
		faction::FungalTowerLifecycleInput req;
		req.x = ReadInt( input, 0, 7 );
		req.y = ReadInt( input, 0, 7 );
		req.flat = ReadBool( input );
		req.fungus_tiles = ReadU32( input );
		req.upper_tiles = ReadU32( input );
		req.lower_altitude = ReadInt( input, 0, 7 );
		req.upper_altitude = ReadInt( input, 0, 7 );
		out << "{\"lifecycle\":" << faction::EvaluateFungalTowerLifecycle( req ) << '}';
		return out.str();
	}

	if ( op == "smax_native_artillery" ) {
		faction::NativeArtilleryInput req;
		req.prototype = ReadInt( input, 0, 511 );
		req.triad = ReadInt( input, 0, 2 );
		req.weapon_rating = ReadInt( input, -128, 127 );
		req.armor_rating = ReadInt( input, -128, 127 );
		req.ability_bits = ReadU32( input );
		const auto res = faction::EvaluateNativeArtilleryEligibility( req );
		out << "{\"excluding_sea\":" << res.excluding_sea
			<< ",\"including_sea\":" << res.including_sea << '}';
		return out.str();
	}

	if ( op == "smax_nexus" ) {
		faction::ManifoldNexusInput req;
		req.alien_mask = static_cast< uint8_t >( ReadU32( input, 255u ) );
		for ( size_t i = 0; i < 7; ++i ) {
			req.innate_planet[ i ] = ReadInt( input, -16, 16 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.innate_research[ i ] = ReadInt( input, -16, 16 );
		}
		const int count = ReadInt( input, 0, 64 );
		std::vector< faction::NexusTileRecord > tiles;
		tiles.reserve( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			faction::NexusTileRecord t;
			t.x = ReadInt( input, 0, 255 );
			t.y = ReadInt( input, 0, 255 );
			t.owner = ReadInt( input, -1, 7 );
			t.visibility = static_cast< uint8_t >( ReadU32( input, 255u ) );
			t.landmark = static_cast< faction::NexusLandmarkKind >( ReadInt( input, 0, 4 ) );
			t.code = ReadInt( input, 0, 127 );
			t.disabled = ReadBool( input );
			tiles.push_back( t );
		}
		req.tiles = tiles;
		const auto rows = faction::EvaluateManifoldNexusRoster( req );
		out << "{\"factions\":[";
		for ( size_t i = 0; i < rows.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"faction\":" << rows[ i ].faction
				<< ",\"has_nexus\":" << ( rows[ i ].has_nexus ? "true" : "false" )
				<< ",\"planet\":" << rows[ i ].planet
				<< ",\"research\":" << rows[ i ].research << '}';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "smax_projects" ) {
		faction::SmaxProjectEnergyInput req;
		req.owner = ReadInt( input, 1, 7 );
		req.intake = ReadInt( input, 0, 100000 );
		req.psych_tenths = ReadInt( input, 0, 10 );
		req.labs_tenths = ReadInt( input, 0, 10 );
		req.mineral_surplus = ReadInt( input, -1000, 10000 );
		req.current_stockpile = ReadBool( input );
		req.previous_stockpile = ReadBool( input );
		req.has_energy_bank = ReadBool( input );
		req.has_network_node = ReadBool( input );
		req.has_biology_lab = ReadBool( input );
		req.has_fusion_lab = ReadBool( input );
		req.has_research_hospital = ReadBool( input );
		req.planetary_energy_grid = static_cast< faction::ProjectHostState >( ReadInt( input, 0, 4 ) );
		req.cloudbase_academy = static_cast< faction::ProjectHostState >( ReadInt( input, 0, 4 ) );
		req.space_elevator = static_cast< faction::ProjectHostState >( ReadInt( input, 0, 4 ) );
		req.supercollider = static_cast< faction::ProjectHostState >( ReadInt( input, 0, 4 ) );
		req.theory_of_everything = static_cast< faction::ProjectHostState >( ReadInt( input, 0, 4 ) );
		const auto res = faction::EvaluateSmaxProjectEnergy( req );
		out << "{\"after_projects\":";
		WriteEnergyTriplet( out, res.after_projects );
		out << ",\"allocation\":";
		WriteEnergyTriplet( out, res.allocation );
		out << ",\"before_mood\":";
		WriteEnergyTriplet( out, res.before_mood );
		out << ",\"before_stockpile\":";
		WriteEnergyTriplet( out, res.before_stockpile );
		out << ",\"redundant\":{\"aerospace_complex\":"
			<< ( res.aerospace_complex_redundant ? "true" : "false" )
			<< ",\"energy_bank\":"
			<< ( res.energy_bank_redundant ? "true" : "false" ) << "}}";
		return out.str();
	}

	// ------------------------------------------------------------------------
	// Part B: Strategic AI Decisions
	// ------------------------------------------------------------------------

	if ( op == "ai_social_policy" ) {
		ai::SocialPolicyInput req;
		req.slot = ReadInt( input, 1, 7 );
		for ( size_t i = 0; i < 4; ++i ) {
			req.priorities[ i ] = ReadInt( input, 0, 1 );
		}
		req.fight = ReadInt( input, -1, 1 );
		req.focus_rating = ReadInt( input, 0, 10 );
		req.agenda = ReadInt( input, 0, 12 );
		req.opposition = ReadInt( input, 0, 12 );
		for ( size_t i = 0; i < 4; ++i ) {
			req.current[ i ] = ReadInt( input, 0, 3 );
		}
		req.known_tech_mask = ReadU32( input, 4095u );
		const int pop_count = ReadInt( input, 1, 16 );
		req.population.reserve( static_cast< size_t >( pop_count ) );
		for ( int i = 0; i < pop_count; ++i ) {
			req.population.push_back( ReadInt( input, 1, 127 ) );
		}
		req.relation = static_cast< ai::SocialRelation >( ReadInt( input, 0, 4 ) );
		req.rival_mind_control_total = ReadInt( input, 0, 100000 );
		const auto res = ai::EvaluateSocialPolicyRecommendation( req );
		out << "{\"recommended\":";
		WriteIntArray( out, res.recommended );
		out << ",\"scores\":[";
		for ( size_t i = 0; i < res.scores.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << '[' << res.scores[ i ].combo << ',' << res.scores[ i ].score << ']';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "ai_production_claimed" ) {
		ai::ProductionClaimedInput req;
		constexpr int64_t kI32Min = std::numeric_limits< int32_t >::min();
		constexpr int64_t kI32Max = std::numeric_limits< int32_t >::max();
		req.item = ReadInt( input, -512, 512 );
		req.score = ReadInt( input, kI32Min, kI32Max );
		auto read_slot = [ & ]() {
			ai::ProductionPriorityRecommendation slot;
			slot.active = ReadBool( input );
			slot.item = ReadInt( input, -512, 512 );
			slot.score = ReadInt( input, kI32Min, kI32Max );
			return slot;
		};
		req.explore = read_slot();
		req.discover = read_slot();
		req.build = read_slot();
		req.conquer = read_slot();
		out << "{\"claimed\":" << ai::EvaluateProductionClaimed( req ) << '}';
		return out.str();
	}

	if ( op == "ai_production_retool_class" ) {
		ai::ProductionRetoolClassInput req;
		req.base = ReadInt( input, 0, 64 );
		req.item = ReadInt( input, -512, 512 );
		req.queued = ReadInt( input, -512, 512 );
		req.strictness = ReadInt( input, 0, 3 );
		const int count = ReadInt( input, 0, 64 );
		req.installed.reserve( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			req.installed.push_back( ReadInt( input, 0, 127 ) );
		}
		out << "{\"retool_class\":" << ai::EvaluateProductionRetoolClass( req ) << '}';
		return out.str();
	}

	if ( op == "ai_production_facility_upkeep" ) {
		ai::ProductionFacilityUpkeepInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.facility = ReadInt( input, 1, 127 );
		req.nominal_fee = ReadInt( input, 0, 1000 );
		req.prerequisite = ReadInt( input, -2, 88 );
		req.difficulty = ReadInt( input, 0, 5 );
		const int tech_count = ReadInt( input, 0, 89 );
		req.known_techs.reserve( static_cast< size_t >( tech_count ) );
		for ( int i = 0; i < tech_count; ++i ) {
			req.known_techs.push_back( ReadInt( input, 0, 88 ) );
		}
		const int bonus_count = ReadInt( input, 0, 32 );
		req.bonuses.reserve( static_cast< size_t >( bonus_count ) );
		for ( int i = 0; i < bonus_count; ++i ) {
			ai::FacilityUpkeepBonus b;
			b.kind = ReadInt( input, 0, 64 );
			b.facility = ReadInt( input, 0, 127 );
			req.bonuses.push_back( b );
		}
		out << "{\"energy_credits\":" << ai::EvaluateProductionFacilityUpkeep( req ) << '}';
		return out.str();
	}

	if ( op == "ai_production_wants_prototype" ) {
		ai::ProductionWantsPrototypeInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.design_slot = ReadInt( input, 0, 63 );
		auto read_design = [ & ]() {
			ai::PrototypeDesignSpec d;
			d.slot = ReadInt( input, 0, 63 );
			d.flags = ReadInt( input, 0, 0xFFFF );
			d.plan = ReadInt( input, 0, 32 );
			d.triad = ReadInt( input, 0, 2 );
			d.speed = ReadInt( input, 0, 255 );
			d.mode = ReadInt( input, 0, 32 );
			d.offense = ReadInt( input, -128, 127 );
			d.armor = ReadInt( input, 0, 32 );
			return d;
		};
		req.design = read_design();
		const int alt_count = ReadInt( input, 0, 64 );
		req.alternatives.reserve( static_cast< size_t >( alt_count ) );
		for ( int i = 0; i < alt_count; ++i ) {
			req.alternatives.push_back( read_design() );
		}
		const int armor_count = ReadInt( input, 0, 32 );
		req.armor_defenses.reserve( static_cast< size_t >( armor_count ) );
		for ( int i = 0; i < armor_count; ++i ) {
			req.armor_defenses.push_back( ReadInt( input, -128, 127 ) );
		}
		out << "{\"wanted\":" << ai::EvaluateProductionWantsPrototype( req ) << '}';
		return out.str();
	}

	if ( op == "ai_production_unit_choice" ) {
		ai::ProductionUnitChoiceInput req;
		req.population = ReadInt( input, 1, 127 );
		req.region_plan = ReadInt( input, 0, 32 );
		req.terrain = static_cast< ai::UnitChoiceTerrain >( ReadInt( input, 0, 4 ) );
		req.garrison = ReadBool( input );
		req.food_per_citizen = ReadInt( input, 1, 10 );
		req.former_available = ReadBool( input );
		const auto res = ai::EvaluateProductionUnitChoice( req );
		out << "{\"drones\":" << res.drones
			<< ",\"intake\":";
		WriteIntArray( out, res.intake );
		out << ",\"queue_head\":" << res.queue_head
			<< ",\"score\":" << res.score
			<< ",\"second_item\":" << res.second_item
			<< ",\"selected_item\":" << res.selected_item
			<< ",\"surplus\":";
		WriteIntArray( out, res.surplus );
		out << ",\"talents\":" << res.talents
			<< ",\"third_item\":" << res.third_item
			<< ",\"worked_mask\":" << res.worked_mask << '}';
		return out.str();
	}

	if ( op == "ai_best_specialist" ) {
		ai::BestSpecialistInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.population = ReadInt( input, 1, 127 );
		req.minimum_size = ReadInt( input, 1, 127 );
		req.known_mask = ReadU32( input, 255u );
		for ( size_t i = 0; i < 7; ++i ) {
			req.specialists[ i ].prerequisite = ReadInt( input, -2, 88 );
			req.specialists[ i ].economy = ReadInt( input, -128, 127 );
			req.specialists[ i ].psych = ReadInt( input, -128, 127 );
			req.specialists[ i ].labs = ReadInt( input, -128, 127 );
		}
		out << "{\"slot\":" << ai::EvaluateBestSpecialist( req ) << '}';
		return out.str();
	}

	if ( op == "ai_base_yield" ) {
		ai::BaseYieldInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.population = ReadInt( input, 1, 127 );
		req.doctors = ReadInt( input, 0, 127 );
		req.mode = static_cast< ai::GovernorYieldMode >( ReadInt( input, 0, 5 ) );
		req.background = static_cast< ai::StrategyTerrain >( ReadInt( input, 0, 18 ) );
		for ( size_t i = 0; i < 4; ++i ) {
			req.tiles[ i ] = static_cast< ai::StrategyTerrain >( ReadInt( input, 0, 18 ) );
		}
		req.food_per_citizen = ReadInt( input, 1, 10 );
		req.support = ReadInt( input, 0, 127 );
		for ( size_t i = 0; i < 3; ++i ) {
			req.satellites[ i ] = ReadInt( input, 0, 127 );
		}
		req.project = ReadBool( input );
		const auto res = ai::EvaluateBaseYield( req );
		out << "{\"eco_damage\":" << res.eco_damage
			<< ",\"intake\":";
		WriteIntArray( out, res.intake );
		out << ",\"specialist_adjust\":" << res.specialist_adjust
			<< ",\"specialist_count\":" << res.specialist_count
			<< ",\"specialist_slots\":[";
		for ( size_t i = 0; i < res.specialist_slots.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << res.specialist_slots[ i ];
		}
		out << "],\"state_flags\":" << res.state_flags
			<< ",\"worked_mask\":" << res.worked_mask
			<< ",\"worked_tiles\":[";
		for ( size_t i = 0; i < res.worked_tiles.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << '[' << res.worked_tiles[ i ][ 0 ] << ',' << res.worked_tiles[ i ][ 1 ] << ']';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "ai_wants_to_attack" ) {
		ai::WantsToAttackInput req;
		for ( size_t i = 0; i < 3; ++i ) {
			req.slots[ i ] = ReadInt( input, 1, 7 );
		}
		req.human = static_cast< ai::DiplomacyRole >( ReadInt( input, 0, 3 ) );
		req.leader = static_cast< ai::DiplomacyRole >( ReadInt( input, 0, 3 ) );
		req.support = ReadBool( input );
		req.turn = ReadInt( input, 0, 100000 );
		req.intense_rivalry = ReadBool( input );
		req.team_up = ReadBool( input );
		req.agenda = ReadBool( input );
		req.link_actor_target = ReadU32( input );
		req.link_actor_third = ReadU32( input );
		req.link_target_third = ReadU32( input );
		req.link_third_target = ReadU32( input );
		req.actor = ReadAttackProfile( input );
		req.target = ReadAttackProfile( input );
		req.third = ReadAttackProfile( input );
		req.actor_hq_region = ReadInt( input, -1, 127 );
		req.target_hq_region = ReadInt( input, -1, 127 );
		const int region_count = ReadInt( input, 0, 16 );
		std::vector< ai::AttackRegionRecord > regions;
		regions.reserve( static_cast< size_t >( region_count ) );
		for ( int i = 0; i < region_count; ++i ) {
			ai::AttackRegionRecord r;
			r.region = ReadInt( input, 0, 127 );
			r.actor_bases = ReadInt( input, 0, 255 );
			r.target_bases = ReadInt( input, 0, 255 );
			r.actor_combat = ReadInt( input, 0, 65535 );
			r.target_combat = ReadInt( input, 0, 65535 );
			r.actor_force = ReadInt( input, 0, 65535 );
			r.target_force = ReadInt( input, 0, 65535 );
			r.third_force = ReadInt( input, 0, 65535 );
			regions.push_back( r );
		}
		req.regions = regions;
		out << "{\"wants_to_attack\":" << ( ai::EvaluateWantsToAttack( req ) ? "true" : "false" ) << '}';
		return out.str();
	}

	if ( op == "ai_colony_site" ) {
		ai::ColonySiteInput req;
		req.x = ReadInt( input, 0, 23 );
		req.y = ReadInt( input, 0, 15 );
		req.wrapped = ReadBool( input );
		req.water_mode = ReadBool( input );
		req.background = static_cast< ai::StrategyTerrain >( ReadInt( input, 0, 18 ) );
		req.ring = static_cast< ai::StrategyTerrain >( ReadInt( input, 0, 18 ) );
		req.terrain = static_cast< ai::StrategyTerrain >( ReadInt( input, 0, 18 ) );
		req.bonus = static_cast< ai::StrategyBonus >( ReadInt( input, 0, 3 ) );
		req.ring_bonus = static_cast< ai::StrategyBonus >( ReadInt( input, 0, 3 ) );
		req.bases = static_cast< ai::ColonyBasePattern >( ReadInt( input, 0, 4 ) );
		req.seed = ReadU32( input, 65535u );
		req.turn = ReadInt( input, 0, 100000 );
		out << "{\"site_value\":" << ai::EvaluateColonySite( req ) << '}';
		return out.str();
	}

	if ( op == "ai_former_order" ) {
		ai::FormerOrderInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.turn = ReadInt( input, 0, 100000 );
		req.base_context = ReadBool( input );
		req.land_option = ReadBool( input );
		req.base_flags = ReadU32( input, 255u );
		req.surplus = ReadInt( input, -128, 127 );
		req.fungus_food = ReadInt( input, 0, 32 );
		req.known_mask = ReadU32( input, 0xFFFFFFFFu );
		req.terrain = static_cast< ai::StrategyTerrain >( ReadInt( input, 0, 18 ) );
		req.bonus = static_cast< ai::StrategyBonus >( ReadInt( input, 0, 3 ) );
		const int sea_count = ReadInt( input, 0, 16 );
		req.nearby_sea.reserve( static_cast< size_t >( sea_count ) );
		for ( int i = 0; i < sea_count; ++i ) {
			req.nearby_sea.push_back( static_cast< ai::StrategyTerrain >( ReadInt( input, 0, 18 ) ) );
		}
		out << "{\"order\":" << ai::EvaluateFormerOrder( req ) << '}';
		return out.str();
	}

	if ( op == "ai_fleet_upgrade" ) {
		ai::FleetUpgradeInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.credits = ReadInt( input, 0, 1000000 );
		req.human_credits = ReadInt( input, 0, 1000000 );
		req.human_rank = ReadInt( input, 0, 7 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.tech = ReadInt( input, 0, 1 );
		req.power = ReadInt( input, 0, 1 );
		req.count = ReadInt( input, 0, 64 );
		req.morale = ReadInt( input, 0, 6 );
		req.rows = ReadInt( input, 0, 64 );
		req.prototyped = ReadBool( input );
		req.defender = ReadBool( input );
		req.source_trained = ReadBool( input );
		req.target_trained = ReadBool( input );
		req.nano_factory = ReadBool( input );
		req.source_predefined = ReadBool( input );
		const auto res = ai::EvaluateFleetUpgrade( req );
		out << "{\"accepted\":" << ( res.accepted ? "true" : "false" )
			<< ",\"credits\":";
		WriteIntArray( out, res.credits );
		out << ",\"design_flags\":";
		WriteIntArray( out, res.design_flags );
		out << ",\"queues\":[";
		WriteIntArray( out, res.queues[ 0 ] );
		out << ',';
		WriteIntArray( out, res.queues[ 1 ] );
		out << "],\"unit_counts\":[";
		WriteIntArray( out, res.unit_counts[ 0 ] );
		out << ',';
		WriteIntArray( out, res.unit_counts[ 1 ] );
		out << "],\"vehicles\":[";
		for ( size_t i = 0; i < res.vehicles.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"design\":" << res.vehicles[ i ].design
				<< ",\"morale\":" << res.vehicles[ i ].morale
				<< ",\"owner\":" << res.vehicles[ i ].owner << '}';
		}
		out << "]}";
		return out.str();
	}

	throw std::invalid_argument( "Unknown candidate operation" );
}

}// namespace

int main() {
	try {
		std::string line;
		while ( std::getline( std::cin, line ) ) {
			std::istringstream input( line );
			const auto result = Evaluate( input );
			std::string extra;
			if ( input >> extra ) {
				throw std::invalid_argument( "Trailing candidate input" );
			}
			std::cout << result << '\n';
		}
		if ( !std::cin.eof() ) {
			throw std::invalid_argument( "Cannot read candidate input" );
		}
	}
	catch ( const std::exception& error ) {
		std::cerr << error.what() << '\n';
		return 1;
	}
	return 0;
}
