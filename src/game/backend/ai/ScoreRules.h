#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>

namespace game {
namespace backend {
namespace ai {

enum class AscentLocation : int {
	None = 0,
	Home = 1,
	Rival = 2,
};

enum class ScoreRelation : int {
	None = 0,
	Pact = 1,
	Submitted = 2,
};

enum class ScenarioObjectiveKind : int {
	Marked = 0,
	Population = 1,
	Technology = 2,
	Credits = 3,
};

struct FactionScoreInput {
	int faction = 1;
	int faction_difficulty = 3;
	int home_pop = 0;
	int rival_pop = 0;
	int commerce = 0;
	bool sanctions = false;
	int owned_prefix = 0;
	int thoughts = 0;
	int projects = 0;
	AscentLocation ascent = AscentLocation::None;
	int credits = 0;
	bool marked = false;
	ScenarioObjectiveKind objective = ScenarioObjectiveKind::Marked;
	int objective_weight = 1;
	int threshold = 9999;
	ScoreRelation relations = ScoreRelation::None;
	bool cooperative = false;
	bool conquest = false;
	bool ironman = false;
	bool scenario = false;
	bool cheated = false;
	int turn = 0;
	uint32_t player_flags = 0u;
	int native_life = 1;
};

struct FactionScoreComponents {
	int population = 0;
	int projects = 0;
	int technology = 0;
	int transcendent_thought = 0;
	int commerce = 0;
	int objectives_or_ascent = 0;
	int victory = 0;
	int native_life = 0;
	int reserved = 0;
};

struct FactionScoreResult {
	FactionScoreComponents components = {};
	int total = 0;
	int stored_score = 0;
	int bonus_pool = 0;
	std::array< int, 8 > bonus_population_slots = {};
	int selected_base = 0;
};

inline FactionScoreResult ComputeFactionScore( const FactionScoreInput& input ) {
	FactionScoreResult result;
	const int faction = input.faction;
	const int rival = ( faction % 7 ) + 1;

	const bool allied_coop = input.cooperative
		&& ( input.relations == ScoreRelation::Pact || input.relations == ScoreRelation::Submitted );

	const auto objective_count = [ & ]() -> int {
		int count = input.marked ? 1 : 0;
		switch ( input.objective ) {
			case ScenarioObjectiveKind::Marked:
				break;
			case ScenarioObjectiveKind::Population:
				count += input.home_pop + ( allied_coop ? input.rival_pop : 0 );
				break;
			case ScenarioObjectiveKind::Technology:
				count += std::min( input.owned_prefix, 88 ) + input.thoughts;
				break;
			case ScenarioObjectiveKind::Credits:
				count += input.credits;
				break;
		}
		return count;
	};

	const int obj_count = objective_count();
	const int obj_weight = std::max( 1, input.objective_weight );

	if ( input.threshold < 9000 ) {
		result.components.objectives_or_ascent = obj_count * obj_weight;
		if ( obj_count >= input.threshold ) {
			result.components.victory = 375;
		}
	}
	else {
		int population = input.home_pop;
		if ( ( input.player_flags & ( 0x20000u | 0x40000u ) ) != 0u ) {
			if ( allied_coop ) {
				population += input.rival_pop;
			}
			else {
				population += input.rival_pop / 2;
			}
		}
		else if ( input.relations == ScoreRelation::Submitted ) {
			population += input.rival_pop;
		}
		else if ( input.relations == ScoreRelation::Pact && input.cooperative ) {
			population += input.rival_pop / 2;
		}
		result.components.population = population;

		const int total_projects = input.projects + ( input.ascent == AscentLocation::Home ? 1 : 0 );
		result.components.projects = 25 * total_projects;
		result.components.technology = std::min( input.owned_prefix, 88 );
		result.components.transcendent_thought = 10 * input.thoughts;
		// Commerce summation iterates factions 1..6 (slot 7 omitted).
		result.components.commerce = ( input.sanctions || rival == 7 ) ? 0 : input.commerce;
		result.components.objectives_or_ascent = obj_count * obj_weight;

		int victory = 0;
		if ( ( input.player_flags & 0x100000u ) != 0u ) {
			victory = std::max( 300, 2000 - 2 * input.turn );
		}
		else if ( ( input.player_flags & ( 0x20000u | 0x40000u ) ) != 0u ) {
			victory = std::max( 200, 1200 - 2 * input.turn );
		}
		if ( input.conquest && input.turn < 500 ) {
			const int time_bonus = 1000 - 2 * input.turn;
			const int actor_pop = input.home_pop
				+ ( input.relations == ScoreRelation::Submitted ? input.rival_pop : 0 );
			const int total_pop = input.home_pop + input.rival_pop;
			victory = total_pop > 0
				? static_cast< int >( static_cast< int64_t >( time_bonus ) * actor_pop / total_pop )
				: 0;
		}
		result.components.victory = victory;
	}

	if ( input.ascent != AscentLocation::None ) {
		const int owner = input.ascent == AscentLocation::Home ? faction : rival;
		const int other = owner == faction ? rival : faction;
		const int owner_pop = owner == faction ? input.home_pop : input.rival_pop;
		const int other_pop = owner == faction ? input.rival_pop : input.home_pop;

		result.bonus_pool = std::max( 300, 2000 - 2 * input.turn );
		result.bonus_population_slots[ static_cast< size_t >( owner ) ] = 2 * owner_pop;
		if ( input.relations == ScoreRelation::Pact || input.relations == ScoreRelation::Submitted ) {
			result.bonus_population_slots[ static_cast< size_t >( other ) ] = other_pop;
		}
		const int combined = result.bonus_population_slots[ static_cast< size_t >( owner ) ]
			+ result.bonus_population_slots[ static_cast< size_t >( other ) ];
		result.bonus_population_slots[ 0 ] = combined;
		if ( combined > 0 ) {
			result.components.objectives_or_ascent = static_cast< int >(
				static_cast< int64_t >( result.bonus_pool )
				* result.bonus_population_slots[ static_cast< size_t >( faction ) ]
				/ combined );
		}
	}

	if ( !input.scenario && input.native_life != 1 ) {
		const int subtotal = result.components.population
			+ result.components.projects
			+ result.components.technology
			+ result.components.transcendent_thought
			+ result.components.commerce
			+ result.components.objectives_or_ascent
			+ result.components.victory;
		const int adjustment = subtotal / 4;
		result.components.native_life = input.native_life == 2 ? adjustment : -adjustment;
	}

	result.total = result.components.population
		+ result.components.projects
		+ result.components.technology
		+ result.components.transcendent_thought
		+ result.components.commerce
		+ result.components.objectives_or_ascent
		+ result.components.victory
		+ result.components.native_life
		+ result.components.reserved;
	result.stored_score = ( input.ironman && !input.cheated ) ? result.total * 2 : result.total;
	result.selected_base = 0;
	return result;
}

struct FactionRankingsInput {
	uint8_t alive = 0;
	uint8_t human = 0;
	uint8_t tech_owners = 0;
	bool objective_only = false;
	bool sort = false;
	int offense = 1;
	int turn = 0;
	std::array< int, 7 > population = {};
	std::array< int, 7 > unit_counts = {};
};

struct FactionRankingsResult {
	std::array< int, 8 > might_slots = {};
	std::array< int, 8 > history_slots = { -3, -3, -3, -3, -3, -3, -3, -3 };
	std::array< int, 8 > factions_by_rank = { -2, -2, -2, -2, -2, -2, -2, -2 };
	std::array< int, 8 > rank_by_faction = { -2, -2, -2, -2, -2, -2, -2, -2 };
	int first_human = -2;
	int last_human = -2;
	int game_state = 0;
};

inline FactionRankingsResult ComputeFactionRankings( const FactionRankingsInput& input ) {
	FactionRankingsResult result;

	for ( int f = 1; f <= 7; ++f ) {
		const size_t idx = static_cast< size_t >( f );
		const uint8_t bit = static_cast< uint8_t >( 1u << f );
		int might = 0;
		if ( ( input.alive & bit ) != 0u ) {
			if ( input.objective_only ) {
				might = 10 * input.population[ idx - 1 ];
			}
			else {
				might = 4 * input.population[ idx - 1 ];
				if ( ( input.tech_owners & bit ) != 0u ) {
					might += 10;
				}
				const int count = input.unit_counts[ idx - 1 ];
				if ( count <= 250 ) {
					if ( input.offense > 0 ) {
						might += count * 5;
					}
					else if ( input.offense < 0 ) {
						might += ( count * 5 ) / 2;
					}
					else {
						might += ( count * 5 ) / 4;
					}
				}
			}
		}
		result.might_slots[ idx ] = might;
		if ( input.turn < 1000 ) {
			result.history_slots[ idx ] = static_cast< int >( static_cast< int16_t >( might ) );
		}
	}

	if ( input.sort ) {
		result.factions_by_rank.fill( 0 );
		result.rank_by_faction.fill( 0 );
		result.first_human = 0;
		result.last_human = 0;

		for ( int rank = 7; rank >= 1; --rank ) {
			int best_faction = 0;
			int best_might = -1;
			for ( int f = 1; f <= 7; ++f ) {
				const int m = result.might_slots[ static_cast< size_t >( f ) ];
				if ( m > best_might ) {
					best_might = m;
					best_faction = f;
				}
			}
			if ( best_faction != 0 ) {
				const size_t bidx = static_cast< size_t >( best_faction );
				const uint8_t bit = static_cast< uint8_t >( 1u << best_faction );
				result.might_slots[ bidx ] = -1;
				result.rank_by_faction[ bidx ] = rank;
				if ( ( input.alive & bit ) != 0u ) {
					result.factions_by_rank[ static_cast< size_t >( rank ) ] = best_faction;
					if ( ( input.human & bit ) != 0u ) {
						if ( result.first_human == 0 ) {
							result.first_human = best_faction;
						}
						result.last_human = best_faction;
					}
				}
			}
		}
	}

	return result;
}

}
}
}// namespace game::backend::ai
