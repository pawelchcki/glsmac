#include "game/backend/ai/DesignSelector.h"
#include "game/backend/ai/ScoreRules.h"
#include "game/backend/council/VoteRules.h"
#include "game/backend/diplomacy/AtrocityRules.h"
#include "game/backend/diplomacy/FrictionRules.h"
#include "game/backend/espionage/MindControlPricing.h"
#include "game/backend/espionage/ProbeMorale.h"
#include "game/backend/map/ZoneOfControl.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace ai = game::backend::ai;
namespace council = game::backend::council;
namespace diplomacy = game::backend::diplomacy;
namespace espionage = game::backend::espionage;
namespace map_rules = game::backend::map;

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

ai::KnownTechSet ReadKnownTechs( std::istringstream& input ) {
	const int count = ReadInt( input, 0, ai::kDesignTechCount );
	ai::KnownTechSet known = {};
	for ( int i = 0; i < count; ++i ) {
		const int tech_id = ReadInt( input, 0, ai::kDesignTechCount - 1 );
		known[ static_cast< size_t >( tech_id ) ] = true;
	}
	return known;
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

std::string Evaluate( std::istringstream& input ) {
	std::string op;
	if ( !( input >> op ) ) {
		throw std::invalid_argument( "Missing candidate operation" );
	}
	std::ostringstream out;

	if ( op == "mind_control_price" ) {
		espionage::MindControlPricingInput req;
		req.population = ReadInt( input, 1, 127 );
		req.has_genejack = ReadBool( input );
		req.has_creche = ReadBool( input );
		req.has_punishment = ReadBool( input );
		req.stapled = ReadBool( input );
		req.former_buyer = ReadBool( input );
		req.state = static_cast< espionage::BaseMoodState >( ReadInt( input, 0, 2 ) );
		req.relations = static_cast< espionage::BuyerRelation >( ReadInt( input, 0, 3 ) );
		req.grievance = static_cast< espionage::TargetGrievance >( ReadInt( input, 0, 3 ) );
		req.humans = static_cast< espionage::HumanParticipation >( ReadInt( input, 0, 3 ) );
		req.target_difficulty = ReadInt( input, 0, 5 );
		req.target_credits = ReadInt( input, 0, 1000000 );
		req.target_market_cost = ReadInt( input, 0, 1000000 );
		req.buyer_mind_control_total = ReadInt( input, 0, 1000000 );
		req.buyer_commerce_bonus = ReadInt( input, 0, 100 );
		req.target_commerce_bonus = ReadInt( input, 0, 100 );
		req.flat_map = ReadBool( input );
		const bool has_hq = ReadBool( input );
		if ( has_hq ) {
			req.hq_x = ReadInt( input, 0, 63 );
			req.hq_y = ReadInt( input, 0, 31 );
		}
		const int garrison_count = ReadInt( input, 0, 64 );
		std::vector< espionage::GarrisonUnit > garrison;
		garrison.reserve( static_cast< size_t >( garrison_count ) );
		for ( int i = 0; i < garrison_count; ++i ) {
			espionage::GarrisonUnit unit;
			unit.plan = static_cast< espionage::GarrisonPlan >( ReadInt( input, 0, 2 ) );
			unit.encrypted = ReadBool( input );
			garrison.push_back( unit );
		}
		const auto quote = espionage::QuoteBaseMindControl( req, garrison );
		out << "{\"corner_market\":" << quote.corner_market
			<< ",\"mind_control\":" << quote.mind_control << '}';
		return out.str();
	}

	if ( op == "council_votes" ) {
		council::CouncilWorldInput world;
		const int base_count = ReadInt( input, 0, 64 );
		world.bases.reserve( static_cast< size_t >( base_count ) );
		for ( int i = 0; i < base_count; ++i ) {
			const int owner = ReadInt( input, 1, 7 );
			const int pop = ReadInt( input, 1, 127 );
			world.bases.push_back( { owner, pop } );
		}
		world.empath_guild_base = ReadInt( input, -1, base_count - 1 );
		world.clinical_immortality_base = ReadInt( input, -1, base_count - 1 );
		world.expansion = ReadBool( input );
		const uint32_t alien_mask = ReadU32( input, 255u );
		const uint32_t living_mask = ReadU32( input, 255u );
		for ( int f = 1; f <= 7; ++f ) {
			world.is_alien[ static_cast< size_t >( f ) ] = ( alien_mask & ( 1u << f ) ) != 0u;
			world.is_living[ static_cast< size_t >( f ) ] = ( living_mask & ( 1u << f ) ) != 0u;
		}
		const int rule_count = ReadInt( input, 0, 7 );
		for ( int i = 0; i < rule_count; ++i ) {
			const int faction = ReadInt( input, 1, 7 );
			const int mult_count = ReadInt( input, 0, 16 );
			auto& mults = world.vote_multipliers[ static_cast< size_t >( faction ) ];
			mults.reserve( static_cast< size_t >( mult_count ) );
			for ( int j = 0; j < mult_count; ++j ) {
				mults.push_back( ReadInt( input, -1, 16 ) );
			}
		}
		const auto standings = council::EvaluateCouncilStandings( world );
		out << "{\"factions\":[";
		for ( size_t i = 0; i < standings.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"eligible\":" << ( standings[ i ].eligible ? "true" : "false" )
				<< ",\"faction\":" << standings[ i ].faction
				<< ",\"votes\":" << standings[ i ].votes << '}';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "friction_mood_patience" ) {
		diplomacy::FrictionSequenceInput req;
		req.owner = ReadInt( input, 1, 7 );
		req.partner = ReadInt( input, 1, 7 );
		req.cache_owner = ReadInt( input, -1, 7 );
		req.cache_partner = ReadInt( input, -1, 7 );
		req.friction = ReadInt( input, 0, 20 );
		req.cached = ReadInt( input, -1000, 1000 );
		req.status = ReadU32( input );
		req.reverse_status = ReadU32( input );
		const int delta_count = ReadInt( input, 1, 32 );
		std::vector< int > deltas;
		deltas.reserve( static_cast< size_t >( delta_count ) );
		for ( int i = 0; i < delta_count; ++i ) {
			deltas.push_back( ReadInt( input, -1000, 1000 ) );
		}
		const auto checkpoints = diplomacy::EvaluateFrictionSequence( req, deltas );
		out << "{\"checkpoints\":[";
		for ( size_t i = 0; i < checkpoints.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			const auto& cp = checkpoints[ i ];
			out << "{\"cached\":" << cp.cached
				<< ",\"friction\":" << cp.friction
				<< ",\"mood\":" << cp.mood
				<< ",\"patience\":" << cp.patience
				<< ",\"reverse_patience\":" << cp.reverse_patience << '}';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "probe_morale_rates" ) {
		espionage::ProbeMoraleRatesInput req;
		req.actor = ReadInt( input, 1, 7 );
		req.target = ReadInt( input, 1, 7 );
		req.unit_morale = ReadInt( input, 0, 6 );
		req.actor_probe = ReadInt( input, -16, 16 );
		req.target_probe = ReadInt( input, -16, 16 );
		req.telepathic_matrix = static_cast< espionage::TelepathicMatrixHost >( ReadInt( input, 0, 2 ) );
		req.target_base = static_cast< espionage::TargetBaseProfile >( ReadInt( input, 0, 2 ) );
		req.algorithmic_enhancement = ReadBool( input );
		req.hunter_seeker = ReadBool( input );
		req.risk = ReadInt( input, -1, 10 );
		const int tech_count = ReadInt( input, 0, 89 );
		std::vector< espionage::ProbeTechEntry > techs;
		techs.reserve( static_cast< size_t >( tech_count ) );
		for ( int i = 0; i < tech_count; ++i ) {
			espionage::ProbeTechEntry entry;
			entry.id = ReadInt( input, 0, 88 );
			entry.improves_probe = ReadBool( input );
			entry.owners = static_cast< uint8_t >( ReadU32( input, 255u ) );
			entry.prerequisites[ 0 ] = ReadInt( input, -2, 88 );
			entry.prerequisites[ 1 ] = ReadInt( input, -2, 88 );
			techs.push_back( entry );
		}
		const auto res = espionage::ComputeProbeMoraleAndRates( req, techs );
		out << "{\"effective_morale\":" << res.effective_morale
			<< ",\"parse_gender\":" << res.parse_gender
			<< ",\"parse_plurality\":" << res.parse_plurality
			<< ",\"rate_return\":" << res.rate_return
			<< ",\"rate_text\":\"" << res.rate_text << "\"}";
		return out.str();
	}

	if ( op == "two_party_atrocity" ) {
		diplomacy::TwoPartyAtrocityInput req;
		req.actor = ReadInt( input, 1, 7 );
		req.victim = ReadInt( input, 1, 7 );
		req.actor_human = ReadBool( input );
		req.event = static_cast< diplomacy::AtrocityEventKind >( ReadInt( input, 0, 1 ) );
		req.skip_initial_check = ReadBool( input );
		req.skip_species_check = ReadBool( input );
		req.repeals = ReadInt( input, 0, 100 );
		req.reinstatements = ReadInt( input, 0, 100 );
		req.sunspots = ReadInt( input, 0, 100 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.actor_status = ReadU32( input );
		req.victim_status = ReadU32( input );
		req.victim_agenda = ReadU32( input );
		req.atrocities = ReadInt( input, 0, 1000 );
		req.major_atrocities = ReadInt( input, 0, 1000 );
		req.blemishes = ReadInt( input, 0, 1000 );
		req.gifts = ReadInt( input, 0, 1000 );
		req.sanctions = ReadInt( input, 0, 100000 );
		const auto res = diplomacy::EvaluateTwoPartyAtrocity( req );
		out << "{\"atrocities\":" << res.atrocities
			<< ",\"blemishes\":" << res.blemishes
			<< ",\"major_atrocities\":" << res.major_atrocities
			<< ",\"notice_turns_slot\":" << res.notice_turns_slot
			<< ",\"reputation\":" << res.reputation
			<< ",\"sanctions\":" << res.sanctions
			<< ",\"victim_agenda\":" << res.victim_agenda
			<< ",\"victim_player_flags\":" << res.victim_player_flags
			<< ",\"victim_status\":" << res.victim_status << '}';
		return out.str();
	}

	if ( op == "design_weapon" ) {
		ReadInt( input, 1, 7 );// faction slot
		const int budget = ReadInt( input, -255, 255 );
		const bool restrict_modes = ReadBool( input );
		const auto known = ReadKnownTechs( input );
		const int count = ReadInt( input, 0, ai::kDesignWeaponSlots );
		std::vector< ai::WeaponComponent > comps;
		comps.reserve( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			ai::WeaponComponent c;
			c.slot = ReadInt( input, 0, ai::kDesignWeaponSlots - 1 );
			c.tech = ReadInt( input, -2, 88 );
			c.offense = ReadInt( input, -128, 127 );
			c.mode = ReadInt( input, 0, 255 );
			c.cost = ReadInt( input, 0, 255 );
			c.present = true;
			comps.push_back( c );
		}
		out << "{\"slot\":" << ai::SelectWeaponForBudget( comps, known, budget, restrict_modes ) << '}';
		return out.str();
	}

	if ( op == "design_armor" ) {
		ReadInt( input, 1, 7 );// faction slot
		const int budget = ReadInt( input, 0, 255 );
		const bool expansion = ReadBool( input );
		const auto known = ReadKnownTechs( input );
		const int count = ReadInt( input, 0, ai::kDesignArmorSlots );
		std::vector< ai::ArmorComponent > comps;
		comps.reserve( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			ai::ArmorComponent c;
			c.slot = ReadInt( input, 0, ai::kDesignArmorSlots - 1 );
			c.tech = ReadInt( input, -2, 88 );
			c.defense = ReadInt( input, -128, 127 );
			c.cost = ReadInt( input, 0, 255 );
			c.present = true;
			comps.push_back( c );
		}
		out << "{\"slot\":" << ai::SelectArmorForBudget( comps, known, budget, expansion ) << '}';
		return out.str();
	}

	if ( op == "design_chassis" ) {
		ReadInt( input, 1, 7 );// faction slot
		const int triad = ReadInt( input, -1, 2 );
		const int speed_request = ReadInt( input, -128, 255 );
		const auto known = ReadKnownTechs( input );
		const int count = ReadInt( input, 0, ai::kDesignChassisSlots );
		std::vector< ai::ChassisComponent > comps;
		comps.reserve( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			ai::ChassisComponent c;
			c.slot = ReadInt( input, 0, ai::kDesignChassisSlots - 1 );
			c.tech = ReadInt( input, -2, 88 );
			c.triad = ReadInt( input, 0, 2 );
			c.speed = ReadInt( input, 0, 255 );
			c.range = ReadInt( input, 0, 255 );
			c.missile = ReadBool( input );
			c.present = true;
			comps.push_back( c );
		}
		out << "{\"slot\":" << ai::PickDesignChassis( comps, known, triad, speed_request ) << '}';
		return out.str();
	}

	if ( op == "design_reactor" ) {
		ReadInt( input, 1, 7 );// faction slot
		const auto known = ReadKnownTechs( input );
		const int count = ReadInt( input, 0, ai::kDesignReactorSlots );
		std::vector< ai::ReactorComponent > comps;
		comps.reserve( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			ai::ReactorComponent c;
			c.slot = ReadInt( input, 0, ai::kDesignReactorSlots - 1 );
			c.tech = ReadInt( input, -2, 88 );
			c.present = true;
			comps.push_back( c );
		}
		out << "{\"reactor_level\":" << ai::SelectBestReactorLevel( comps, known ) << '}';
		return out.str();
	}

	if ( op == "faction_score" ) {
		ai::FactionScoreInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.faction_difficulty = ReadInt( input, 0, 5 );
		req.home_pop = ReadInt( input, 0, 10000 );
		req.rival_pop = ReadInt( input, 0, 10000 );
		req.commerce = ReadInt( input, 0, 100000 );
		req.sanctions = ReadBool( input );
		req.owned_prefix = ReadInt( input, 0, 89 );
		req.thoughts = ReadInt( input, 0, 10000 );
		req.projects = ReadInt( input, 0, 32 );
		req.ascent = static_cast< ai::AscentLocation >( ReadInt( input, 0, 2 ) );
		req.credits = ReadInt( input, 0, 1000000 );
		req.marked = ReadBool( input );
		req.objective = static_cast< ai::ScenarioObjectiveKind >( ReadInt( input, 0, 3 ) );
		req.objective_weight = ReadInt( input, 0, 1000 );
		req.threshold = ReadInt( input, 0, 100000 );
		req.relations = static_cast< ai::ScoreRelation >( ReadInt( input, 0, 2 ) );
		req.cooperative = ReadBool( input );
		req.conquest = ReadBool( input );
		req.ironman = ReadBool( input );
		req.scenario = ReadBool( input );
		req.cheated = ReadBool( input );
		req.turn = ReadInt( input, 0, 100000 );
		req.player_flags = ReadU32( input );
		req.native_life = ReadInt( input, 0, 2 );
		const auto res = ai::ComputeFactionScore( req );
		out << "{\"bonus_pool\":" << res.bonus_pool
			<< ",\"bonus_population_slots\":";
		WriteIntArray( out, res.bonus_population_slots );
		out << ",\"components\":{"
			<< "\"commerce\":" << res.components.commerce
			<< ",\"native_life\":" << res.components.native_life
			<< ",\"objectives_or_ascent\":" << res.components.objectives_or_ascent
			<< ",\"population\":" << res.components.population
			<< ",\"projects\":" << res.components.projects
			<< ",\"reserved\":" << res.components.reserved
			<< ",\"technology\":" << res.components.technology
			<< ",\"transcendent_thought\":" << res.components.transcendent_thought
			<< ",\"victory\":" << res.components.victory
			<< "},\"selected_base\":" << res.selected_base
			<< ",\"stored_score\":" << res.stored_score
			<< ",\"total\":" << res.total << '}';
		return out.str();
	}

	if ( op == "faction_rankings" ) {
		ai::FactionRankingsInput req;
		req.alive = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.human = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.tech_owners = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.objective_only = ReadBool( input );
		req.sort = ReadBool( input );
		req.offense = ReadInt( input, -128, 127 );
		req.turn = ReadInt( input, 0, 100000 );
		for ( size_t i = 0; i < 7; ++i ) {
			req.population[ i ] = ReadInt( input, 0, 100000 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.unit_counts[ i ] = ReadInt( input, 0, 100000 );
		}
		const auto res = ai::ComputeFactionRankings( req );
		out << "{\"factions_by_rank\":";
		WriteIntArray( out, res.factions_by_rank );
		out << ",\"first_human\":" << res.first_human
			<< ",\"game_state\":" << res.game_state
			<< ",\"history_slots\":";
		WriteIntArray( out, res.history_slots );
		out << ",\"last_human\":" << res.last_human
			<< ",\"might_slots\":";
		WriteIntArray( out, res.might_slots );
		out << ",\"rank_by_faction\":";
		WriteIntArray( out, res.rank_by_faction );
		out << '}';
		return out.str();
	}

	if ( op == "zone_of_control" ) {
		map_rules::ZocQueryInput req;
		req.x = ReadInt( input, 0, 11 );
		req.y = ReadInt( input, 0, 7 );
		req.altitude = ReadInt( input, 0, 7 );
		const int base_owner = ReadInt( input, -1, 7 );
		if ( base_owner >= 0 ) {
			req.base_owner = base_owner;
		}
		req.flat = ReadBool( input );
		req.multiplayer = ReadBool( input );
		req.observer = ReadInt( input, 0, 7 );
		for ( size_t i = 0; i < 8; ++i ) {
			req.relations[ i ] = static_cast< map_rules::ZocRelation >( ReadInt( input, 0, 3 ) );
		}
		const int occ_count = ReadInt( input, 0, 16 );
		std::vector< map_rules::ZocOccupant > occupants;
		occupants.reserve( static_cast< size_t >( occ_count ) );
		for ( int i = 0; i < occ_count; ++i ) {
			map_rules::ZocOccupant occ;
			occ.x = ReadInt( input, 0, 11 );
			occ.y = ReadInt( input, 0, 7 );
			occ.altitude = ReadInt( input, 0, 7 );
			occ.owner = ReadInt( input, 0, 7 );
			occ.has_base = ReadBool( input );
			const int stack_count = ReadInt( input, 0, 16 );
			occ.stack.reserve( static_cast< size_t >( stack_count ) );
			for ( int j = 0; j < stack_count; ++j ) {
				map_rules::ZocVehicle veh;
				veh.invisible = ReadBool( input );
				veh.visible_to = static_cast< uint8_t >( ReadU32( input, 255u ) );
				occ.stack.push_back( veh );
			}
			occupants.push_back( std::move( occ ) );
		}
		const auto res = map_rules::EvaluateZoneOfControl( req, occupants );
		out << "{\"zoc_any\":" << res.zoc_any
			<< ",\"zoc_move\":" << res.zoc_move
			<< ",\"zoc_sea\":" << res.zoc_sea
			<< ",\"zoc_veh\":" << res.zoc_veh << '}';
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
