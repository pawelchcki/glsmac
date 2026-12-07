#pragma once

#include "game/backend/espionage/MindControlPricing.h"
#include "game/backend/map/tile/Geometry.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <span>
#include <vector>

namespace game::backend::event {

inline constexpr uint32_t kGameStateDoneFlag = 0x1u;
inline constexpr uint32_t kGameStateEconomicWinFlags = 0x400001u;
inline constexpr uint32_t kFactionFlagEconomicWinner = 0x40000u;
inline constexpr uint32_t kBaseEventTimedFlagsMask = 0x7E00u;
inline constexpr uint32_t kBaseEventActiveBlockFlag = 0x200u;

inline int StepGameLcgRand( uint32_t& seed, const int modulus ) {
	seed = seed * 1664525u + 1013904223u;
	if ( modulus <= 0 ) {
		return 0;
	}
	return static_cast< int >( ( ( seed & 0xFFFFu ) * static_cast< uint32_t >( modulus ) ) >> 16 );
}

struct CalendarInput {
	int difficulty = 0;
	int start = 2100;
	int early_end = 2500;
	int late_end = 2400;
	int turn = 0;
};

struct CalendarResult {
	int start_year = 2100;
	int retirement_year = 2500;
	int mission_year = 2100;
	int victory_goal = 9999;
	int sudden_death_goal = 9999;
	int objective_points = 0;
	int victory_bonus = 0;
};

inline CalendarResult EvaluateCalendar( const CalendarInput& input ) {
	return CalendarResult{
		.start_year = input.start,
		.retirement_year = ( input.difficulty >= 3 ) ? input.late_end : input.early_end,
		.mission_year = input.start + input.turn,
		.victory_goal = 9999,
		.sudden_death_goal = 9999,
		.objective_points = 0,
		.victory_bonus = 0,
	};
}

struct RatingInput {
	int faction = 1;
	int difficulty = 0;
	int points = 0;
	bool intense_rivalry = false;
	bool blind_research = false;
	bool iron_man = false;
	bool tech_stagnation = false;
	bool spoils_of_war = false;
};

inline int EvaluateScoreRating( const int points, const int difficulty, const bool intense_rivalry ) {
	static constexpr std::array< int, 6 > kDifficultyMultipliers = { 6, 7, 8, 10, 12, 15 };
	const int mult = kDifficultyMultipliers[ static_cast< size_t >( std::clamp( difficulty, 0, 5 ) ) ]
		+ ( intense_rivalry ? 1 : 0 );
	return static_cast< int >( ( static_cast< int64_t >( points ) * mult ) / 160 );
}

struct ScoreRulesInput {
	int faction = 1;
	int difficulty = 0;
	int points = 0;
	int native_life = 1;
	bool intense_rivalry = false;
	bool blind_research = false;
	bool iron_man = false;
	bool tech_stagnation = false;
	bool spoils_of_war = false;
	bool scenario = false;
	bool cheated = false;
};

struct ScoreRulesResult {
	std::array< int, 9 > components = {};
	int total = 0;
	int faction_score = 0;
	int rating = 0;
};

inline ScoreRulesResult EvaluateScoreRules( const ScoreRulesInput& input ) {
	ScoreRulesResult result;
	result.components[ 0 ] = input.points;
	if ( !input.scenario ) {
		if ( input.native_life == 0 ) {
			result.components[ 5 ] = -( input.points / 4 );
		}
		else if ( input.native_life == 2 ) {
			result.components[ 5 ] = input.points / 4;
		}
	}
	int total = 0;
	for ( const int c : result.components ) {
		total += c;
	}
	result.total = total;
	result.faction_score = ( input.iron_man && !input.cheated ) ? ( total * 2 ) : total;
	result.rating = EvaluateScoreRating( result.faction_score, input.difficulty, input.intense_rivalry );
	return result;
}

enum class MarketRelation : int {
	None = 0,
	Pact = 1,
	Surrender = 2,
	Both = 3,
};

struct MarketBaseEntry {
	int owner = 1;
	int population = 1;
	bool hq = false;
};

struct WholeMarketQuoteInput {
	int buyer = 1;
	bool flat = false;
	std::array< int, 7 > credits = {};
	std::array< MarketRelation, 7 > relations = {};
	std::span< const MarketBaseEntry > bases = {};
};

inline int EvaluateWholeMarketQuote( const WholeMarketQuoteInput& input ) {
	std::array< bool, 8 > has_hq = {};
	std::array< int, 8 > hq_x = {};
	std::array< int, 8 > hq_y = {};

	for ( size_t i = 0; i < input.bases.size(); ++i ) {
		const auto& b = input.bases[ i ];
		if ( b.hq && b.owner >= 1 && b.owner <= 7 ) {
			has_hq[ static_cast< size_t >( b.owner ) ] = true;
			hq_x[ static_cast< size_t >( b.owner ) ] = static_cast< int >( 2 * ( ( 11 * i ) % 32 ) );
			hq_y[ static_cast< size_t >( b.owner ) ] = static_cast< int >( 2 * ( i % 4 ) );
		}
	}

	int64_t total = 0;
	for ( size_t i = 0; i < input.bases.size(); ++i ) {
		const auto& b = input.bases[ i ];
		if ( b.owner < 1 || b.owner > 7 || b.owner == input.buyer ) {
			continue;
		}
		const size_t oidx = static_cast< size_t >( b.owner - 1 );
		if ( input.relations[ oidx ] == MarketRelation::Both ) {
			continue;
		}

		espionage::MindControlPricingInput pricing;
		pricing.map_width = 64;
		pricing.flat_map = input.flat;
		pricing.base_x = static_cast< int >( 2 * ( ( 11 * i ) % 32 ) );
		pricing.base_y = static_cast< int >( 2 * ( i % 4 ) );
		if ( has_hq[ static_cast< size_t >( b.owner ) ] ) {
			pricing.hq_x = hq_x[ static_cast< size_t >( b.owner ) ];
			pricing.hq_y = hq_y[ static_cast< size_t >( b.owner ) ];
		}
		pricing.population = b.population;
		pricing.target_credits = input.credits[ oidx ];
		pricing.target_difficulty = 3;
		pricing.humans = espionage::HumanParticipation::Buyer;
		total += espionage::ComputeBaseMindControlPrice( pricing, {}, true );
	}

	return static_cast< int >( std::max< int64_t >( 1000, total ) );
}

enum class SupremeLeaderVote : int {
	Absent = 0,
	Yes = 1,
	No = 2,
};

struct SupremeLeaderBallotInput {
	uint32_t living = 0;
	uint32_t aliens = 0;
	std::array< int, 7 > weights = {};
	std::array< SupremeLeaderVote, 7 > ballots = {};
};

struct SupremeLeaderBallotResult {
	int total_weight = 0;
	int yes_weight = 0;
	int opposing_weight = 0;
	int resolution = -1;
};

inline SupremeLeaderBallotResult EvaluateSupremeLeaderBallot( const SupremeLeaderBallotInput& input ) {
	int total = 0;
	int yes = 0;
	int opposing = 0;
	for ( int slot = 1; slot <= 7; ++slot ) {
		const uint32_t bit = 1u << static_cast< unsigned >( slot );
		if ( ( input.living & bit ) == 0u || ( input.aliens & bit ) != 0u ) {
			continue;
		}
		const size_t idx = static_cast< size_t >( slot - 1 );
		const auto vote = input.ballots[ idx ];
		if ( vote == SupremeLeaderVote::Absent ) {
			continue;
		}
		const int weight = input.weights[ idx ];
		total += weight;
		if ( vote == SupremeLeaderVote::Yes ) {
			yes += weight;
		}
		else if ( vote == SupremeLeaderVote::No ) {
			opposing += weight;
		}
	}
	const bool passed = ( total > 0 ) && ( yes > opposing ) && ( yes >= ( total * 3 ) / 4 );
	return SupremeLeaderBallotResult{
		.total_weight = total,
		.yes_weight = yes,
		.opposing_weight = opposing,
		.resolution = passed ? 1 : -1,
	};
}

struct VictoryScanInput {
	uint32_t living = 0;
	int player = 1;
	uint32_t pacts = 0;
	bool cooperative = false;
	int turn = 0;
	int year = 2100;
	int end = 2400;
	std::array< int, 7 > market_turns = {};
	std::array< int, 7 > investments = {};
};

struct VictoryScanResult {
	int victory_type = 0;
	uint32_t game_state = 0;
	std::array< uint32_t, 7 > faction_flags = {};
};

inline VictoryScanResult EvaluateVictoryScan( const VictoryScanInput& input ) {
	VictoryScanResult result;
	for ( int slot = 1; slot <= 7; ++slot ) {
		const uint32_t bit = 1u << static_cast< unsigned >( slot );
		if ( ( input.living & bit ) == 0u ) {
			continue;
		}
		const size_t idx = static_cast< size_t >( slot - 1 );
		if ( input.market_turns[ idx ] > 0
			 && input.turn == input.market_turns[ idx ]
			 && input.investments[ idx ] > 0 ) {
			result.faction_flags[ idx ] |= kFactionFlagEconomicWinner;
			result.game_state |= kGameStateEconomicWinFlags;
			if ( slot == input.player ) {
				result.victory_type = 12;
				break;
			}
			if ( input.cooperative && ( input.pacts & bit ) != 0u ) {
				result.victory_type = 13;
			}
			else if ( result.victory_type == 0 ) {
				result.victory_type = 14;
			}
		}
	}

	if ( result.victory_type == 0 && input.year >= input.end ) {
		result.victory_type = 8;
		result.game_state |= kGameStateDoneFlag;
	}
	return result;
}

struct TranscendingBaseEntry {
	int owner = 1;
	int production = 0;
};

struct TranscendingInput {
	int voice_site = -1;
	std::span< const TranscendingBaseEntry > bases = {};
};

struct TranscendingResult {
	int ascending = 0;
	std::array< int, 7 > transcending = {};
};

inline TranscendingResult EvaluateTranscending( const TranscendingInput& input ) {
	TranscendingResult result;
	result.ascending = ( input.voice_site >= 0 ) ? 1 : 0;
	if ( result.ascending != 0 ) {
		for ( const auto& b : input.bases ) {
			if ( b.owner >= 1 && b.owner <= 7 && b.production == 102 ) {
				result.transcending[ static_cast< size_t >( b.owner - 1 ) ] = 1;
			}
		}
	}
	return result;
}

enum class EventClockCheckpoint : int {
	EarlyExit = 0,
	SunspotsEnded = 1,
	DustCloudEnded = 2,
	PerihelionBegan = 3,
	PerihelionEnded = 4,
};

struct BaseEventEntry {
	uint32_t flags = 0;
	int turns = 0;
};

struct EventClockInput {
	int start_year = 2100;
	int turn = 0;
	bool perihelion = false;
	int sunspots = 0;
	int dust_cloud = 0;
	int solar_flares = 0;
	std::span< const BaseEventEntry > base_events = {};
};

struct EventClockResult {
	EventClockCheckpoint checkpoint = EventClockCheckpoint::EarlyExit;
	bool perihelion = false;
	int sunspots = 0;
	int dust_cloud = 0;
	int solar_flares = 0;
	std::vector< BaseEventEntry > base_events = {};
};

inline EventClockResult EvaluateEventClock( const EventClockInput& input ) {
	EventClockResult result;
	result.perihelion = input.perihelion;
	result.sunspots = input.sunspots;
	result.dust_cloud = input.dust_cloud;
	result.solar_flares = input.solar_flares;
	result.base_events.assign( input.base_events.begin(), input.base_events.end() );

	if ( result.solar_flares == 1 ) {
		result.solar_flares = 2;
	}
	else if ( result.solar_flares >= 2 ) {
		result.solar_flares = 0;
	}

	if ( result.dust_cloud < 0 ) {
		result.dust_cloud = 0;
	}

	if ( result.sunspots > 0 ) {
		result.sunspots -= 1;
		if ( result.sunspots == 0 ) {
			result.checkpoint = EventClockCheckpoint::SunspotsEnded;
			return result;
		}
	}
	else if ( result.sunspots >= -1000 ) {
		result.sunspots -= 1;
	}

	if ( result.dust_cloud > 0 ) {
		result.dust_cloud -= 1;
		if ( result.dust_cloud == 0 ) {
			result.checkpoint = EventClockCheckpoint::DustCloudEnded;
			return result;
		}
	}

	for ( auto& b : result.base_events ) {
		if ( ( b.flags & kBaseEventTimedFlagsMask ) != 0u && b.turns >= 0 ) {
			b.turns -= 1;
			if ( b.turns == 0 ) {
				b.flags &= ~kBaseEventTimedFlagsMask;
			}
		}
	}

	const int year = input.start_year + input.turn;
	const int cycle = ( ( year % 80 ) + 80 ) % 80;
	if ( cycle == 30 && input.turn > 0 ) {
		result.perihelion = true;
		result.checkpoint = EventClockCheckpoint::PerihelionBegan;
		return result;
	}
	if ( cycle == 50 && result.perihelion ) {
		result.perihelion = false;
		result.checkpoint = EventClockCheckpoint::PerihelionEnded;
		return result;
	}

	result.checkpoint = EventClockCheckpoint::EarlyExit;
	return result;
}

enum class EventDrawCheckpoint : int {
	EarlyExit = 0,
	EventIndexDrawn = 1,
};

struct EventDrawInput {
	bool upkeep = false;
	bool bell_curve = false;
	int difficulty = 3;
	int turn = 0;
	uint32_t map_seed = 0;
	uint32_t seed = 0;
	int base_count = 0;
	int owners = 1;
	int population = 4;
	uint32_t flags = 0;
};

struct EventDrawResult {
	EventDrawCheckpoint checkpoint = EventDrawCheckpoint::EarlyExit;
	std::optional< int > base_draw = std::nullopt;
	std::optional< int > event_index = std::nullopt;
	uint32_t final_seed = 0;
};

inline EventDrawResult EvaluateEventDraw( const EventDrawInput& input ) {
	EventDrawResult result;
	result.final_seed = input.seed;

	if ( input.bell_curve || input.turn < 75 - 10 * input.difficulty ) {
		return result;
	}

	if ( input.upkeep ) {
		result.final_seed = input.map_seed + static_cast< uint32_t >( 13 * input.turn );
	}

	const int pool = std::max( 100, input.base_count );
	const int base_draw = StepGameLcgRand( result.final_seed, pool );
	result.base_draw = base_draw;
	if ( base_draw >= input.base_count ) {
		return result;
	}

	const int owners = std::max( 1, input.owners );
	const int owner_slot = ( base_draw % owners ) + 1;
	int owner_bases = 0;
	for ( int idx = 0; idx < input.base_count; ++idx ) {
		if ( ( idx % owners ) + 1 == owner_slot ) {
			++owner_bases;
		}
	}

	if ( owner_bases <= 1 || input.population < 4 || ( input.flags & kBaseEventActiveBlockFlag ) != 0u ) {
		return result;
	}

	result.event_index = StepGameLcgRand( result.final_seed, 22 );
	result.checkpoint = EventDrawCheckpoint::EventIndexDrawn;
	return result;
}

}// namespace game::backend::event
