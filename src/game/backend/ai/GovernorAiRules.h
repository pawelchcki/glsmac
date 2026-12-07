#pragma once

#include "game/backend/ai/ColonyFormerUpgradeAiRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

namespace game::backend::ai {

// ============================================================================
// 1. Specialist selection (`ai.strategy_best_specialist.v1`)
// ============================================================================

struct SpecialistRow {
	int prerequisite = -2;// -2 disabled, -1 always available, 0..6 tech bit
	int economy = 0;
	int psych = 0;
	int labs = 0;
};

struct BestSpecialistInput {
	int faction = 1;
	int population = 1;
	int minimum_size = 5;
	uint32_t known_mask = 0;
	std::array< SpecialistRow, 7 > specialists = {};
};

[[nodiscard]] inline int EvaluateBestSpecialist( const BestSpecialistInput& input ) noexcept {
	int best_slot = 0;
	int best_score = -999;
	for ( int i = 0; i < 7; ++i ) {
		const auto& row = input.specialists[ static_cast< size_t >( i ) ];
		if ( row.prerequisite == -2 ) {
			continue;
		}
		if ( row.prerequisite >= 0 && ( row.prerequisite >= 32 || ( ( input.known_mask >> row.prerequisite ) & 1u ) == 0u ) ) {
			continue;
		}
		int score = row.psych * 3;
		if ( input.population >= input.minimum_size ) {
			score += row.economy + row.labs;
		}
		if ( score > best_score ) {
			best_score = score;
			best_slot = i;
		}
	}
	return best_slot;
}

// ============================================================================
// 2. Governor worker assignment & base yield (`ai.strategy_base_yield.v1`)
// ============================================================================

enum class GovernorYieldMode : uint8_t {
	Computer = 0,
	Explore = 1,
	Discover = 2,
	Build = 3,
	Conquer = 4,
	All = 5,
};

struct BaseYieldInput {
	int faction = 1;
	int population = 1;
	int doctors = 0;
	GovernorYieldMode mode = GovernorYieldMode::Computer;
	StrategyTerrain background = StrategyTerrain::Arid;
	std::array< StrategyTerrain, 4 > tiles = {
		StrategyTerrain::Farm,
		StrategyTerrain::Mine,
		StrategyTerrain::Solar,
		StrategyTerrain::Forest,
	};
	int food_per_citizen = 2;
	int support = 0;
	std::array< int, 3 > satellites = { 0, 0, 0 };
	bool project = false;
	int base_x = 12;
	int base_y = 8;
};

struct BaseYieldResult {
	int worked_mask = 1;
	std::vector< std::array< int, 2 > > worked_tiles;
	int specialist_count = 0;
	std::vector< int > specialist_slots;
	int specialist_adjust = 0;
	std::array< int, 3 > intake = { 2, 1, 1 };
	int eco_damage = 0;
	int state_flags = 0;
};

namespace detail {

struct TileYieldInfo {
	int nut = 0;
	int min = 0;
	int ene = 0;
	int eco_base = 0;
	int eco_work = 0;
};

[[nodiscard]] constexpr TileYieldInfo GetStrategyTileYield( const StrategyTerrain t ) noexcept {
	switch ( t ) {
		case StrategyTerrain::Arid:
			return { 0, 0, 0, 0, 0 };
		case StrategyTerrain::Moist:
			return { 1, 0, 0, 0, 0 };
		case StrategyTerrain::Rainy:
			return { 2, 0, 0, 0, 0 };
		case StrategyTerrain::Rolling:
			return { 1, 1, 0, 0, 0 };
		case StrategyTerrain::Rocky:
			return { 0, 1, 0, 0, 0 };
		case StrategyTerrain::River:
			return { 1, 0, 1, 0, 0 };
		case StrategyTerrain::Farm:
			return { 3, 0, 0, 1, 1 };
		case StrategyTerrain::Mine:
			return { 0, 4, 0, 2, 2 };
		case StrategyTerrain::Solar:
			return { 1, 1, 3, 1, 1 };
		case StrategyTerrain::Forest:
			return { 1, 2, 1, -1, 0 };
		case StrategyTerrain::Monolith:
			return { 2, 2, 2, 0, 0 };
		case StrategyTerrain::Borehole:
			return { 0, 6, 6, 9, 1 };
		case StrategyTerrain::Fungus:
			return { 0, 0, 0, 0, 0 };
		case StrategyTerrain::SeaFungus:
			return { 0, 0, 0, 0, 0 };
		case StrategyTerrain::Ocean:
			return { 1, 0, 0, 0, 0 };
		case StrategyTerrain::Shelf:
			return { 1, 0, 0, 0, 0 };
		case StrategyTerrain::Kelp:
			return { 3, 0, 0, 1, 1 };
		case StrategyTerrain::Platform:
			return { 2, 1, 0, 2, 2 };
		case StrategyTerrain::Tidal:
			return { 3, 0, 3, 2, 2 };
	}
	return {};
}

struct GovernorPriorityWeights {
	int explore_wt = 0;
	int discover_wt = 0;
	int build_wt = 0;
	int conquer_wt = 0;
	int aggression = 0;
};

[[nodiscard]] constexpr GovernorPriorityWeights GetGovernorPriorityWeights( const GovernorYieldMode mode ) noexcept {
	switch ( mode ) {
		case GovernorYieldMode::Computer:
			return { 0, 0, 0, 0, 0 };
		case GovernorYieldMode::Explore:
			return { 1, 0, 0, 0, 0 };
		case GovernorYieldMode::Discover:
			return { 0, 2, 0, 0, -2 };
		case GovernorYieldMode::Build:
			return { 0, 0, 2, 0, 0 };
		case GovernorYieldMode::Conquer:
			return { 0, 0, 0, 2, 2 };
		case GovernorYieldMode::All:
			return { 1, 2, 2, 2, 2 };
	}
	return {};
}

[[nodiscard]] constexpr int ScoreGovernorTile(
	const TileYieldInfo& tile,
	const int pop,
	const int fpc,
	const int req_food,
	const int rem,
	const int cur_nut,
	const int cur_min,
	const int cur_ene,
	const int support,
	const bool project,
	const GovernorPriorityWeights& w ) noexcept {
	int food_bonus = 0;
	if ( cur_nut + ( rem / fpc ) >= req_food ) {
		food_bonus = 0;
	}
	else if ( cur_nut + rem >= req_food ) {
		food_bonus = 2;
	}
	else {
		food_bonus = 8;
	}

	const int n = ( food_bonus != 0 && tile.nut >= 0 )
		? ( tile.nut + std::min( tile.nut, food_bonus ) )
		: tile.nut;

	int n2 = 2 * n;
	int m2 = 2 * tile.min;
	int e2 = 2 * tile.ene;

	if ( cur_nut <= req_food + pop && n2 == 0 ) {
		m2 /= 2;
		e2 /= 2;
	}
	if ( m2 == 0 && food_bonus == 0 ) {
		n2 /= 2;
	}

	const int nut_denom = std::clamp( 2 * ( cur_nut - ( pop / 3 ) - req_food + rem ) - 2, 1, 99 );
	const int score_n = ( ( w.explore_wt + 4 ) * n2 * 256 ) / nut_denom;

	const int project_term = project ? 2 : -w.discover_wt;
	const int min_weight = project_term + w.aggression + w.conquer_wt + w.build_wt + 6;
	const int min_denom = std::clamp( ( cur_min - support + 1 ) / 2, 1, 99 );
	const int score_m = ( min_weight * pop * m2 * 64 ) / min_denom;

	const int ene_weight = w.build_wt + 2 * w.discover_wt + 1;
	const int ene_pop = std::clamp( pop - w.conquer_wt, 1, 99 );
	const int ene_denom = std::clamp( cur_ene, 1, 99 );
	const int score_e = ( ene_weight * ene_pop * e2 * 64 ) / ene_denom;

	return score_n + score_m + score_e;
}

}// namespace detail

[[nodiscard]] inline BaseYieldResult EvaluateBaseYield( const BaseYieldInput& input ) {
	std::array< StrategyTerrain, 21 > board{};
	board.fill( input.background );
	board[ 2 ] = input.tiles[ 0 ];
	board[ 4 ] = input.tiles[ 1 ];
	board[ 6 ] = input.tiles[ 2 ];
	board[ 8 ] = input.tiles[ 3 ];

	std::array< detail::TileYieldInfo, 21 > info{};
	for ( int i = 1; i < 21; ++i ) {
		info[ static_cast< size_t >( i ) ] = detail::GetStrategyTileYield( board[ static_cast< size_t >( i ) ] );
	}

	const int pop = input.population;
	const int fpc = std::max( 1, input.food_per_citizen );
	const int req_food = pop * fpc;
	const int specialist_count = input.doctors;
	constexpr int kSpecialistAdjust = 0;

	int cur_nut = std::min( ( input.satellites[ 0 ] + 1 ) / 2, pop );
	int cur_min = std::min( ( input.satellites[ 1 ] + 1 ) / 2, pop );
	int cur_ene = std::min( ( input.satellites[ 2 ] + 1 ) / 2, pop );
	int state_flags = 0;
	int remaining = pop + 1;
	int worked_mask = 0;

	auto apply_tile = [ & ]( const int idx, const int sign ) noexcept {
		if ( idx == 0 ) {
			cur_nut += sign * 2;
			cur_min += sign * 1;
			cur_ene += sign * 1;
			return;
		}
		const auto& ti = info[ static_cast< size_t >( idx ) ];
		cur_nut += sign * ti.nut;
		cur_min += sign * ti.min;
		cur_ene += sign * ti.ene;
		if ( IsStrategyWaterTerrain( board[ static_cast< size_t >( idx ) ] ) ) {
			state_flags |= 0x8000;
		}
	};

	// Pre-worked tile pass: only center tile 0 begins worked.
	worked_mask |= 1;
	apply_tile( 0, 1 );
	--remaining;

	const auto w = detail::GetGovernorPriorityWeights( input.mode );

	// Greedy worker assignment and single starvation-swap pass.
	while ( remaining > specialist_count + kSpecialistAdjust ) {
		int best_idx = 0;
		int best_score = 0;
		for ( int i = 1; i < 21; ++i ) {
			if ( ( worked_mask & ( 1 << i ) ) != 0 ) {
				continue;
			}
			const int score = detail::ScoreGovernorTile(
				info[ static_cast< size_t >( i ) ],
				pop,
				fpc,
				req_food,
				remaining,
				cur_nut,
				cur_min,
				cur_ene,
				input.support,
				input.project,
				w );
			if ( score > best_score ) {
				best_score = score;
				best_idx = i;
			}
		}
		if ( best_idx == 0 ) {
			break;
		}
		worked_mask |= ( 1 << best_idx );
		apply_tile( best_idx, 1 );
		--remaining;

		if ( remaining <= specialist_count + kSpecialistAdjust ) {
			if ( cur_nut < req_food ) {
				int swap_best_idx = 0;
				int swap_best_score = 0;
				int swap_worst_idx = 0;
				int swap_worst_score = 9999;
				for ( int i = 1; i < 21; ++i ) {
					const int score = detail::ScoreGovernorTile(
						info[ static_cast< size_t >( i ) ],
						pop,
						fpc,
						req_food,
						remaining,
						cur_nut,
						cur_min,
						cur_ene,
						input.support,
						input.project,
						w );
					if ( ( worked_mask & ( 1 << i ) ) == 0 ) {
						if ( score > swap_best_score ) {
							swap_best_score = score;
							swap_best_idx = i;
						}
					}
					else {
						if ( score < swap_worst_score ) {
							swap_worst_score = score;
							swap_worst_idx = i;
						}
					}
				}
				if ( swap_best_idx > 0 && swap_worst_idx > 0 && swap_best_score > swap_worst_score ) {
					worked_mask &= ~( 1 << swap_worst_idx );
					apply_tile( swap_worst_idx, -1 );
					worked_mask |= ( 1 << swap_best_idx );
					apply_tile( swap_best_idx, 1 );
					if ( cur_nut < ( pop + 1 ) * fpc ) {
						worked_mask &= ~( 1 << swap_best_idx );
						apply_tile( swap_best_idx, -1 );
						worked_mask |= ( 1 << swap_worst_idx );
						apply_tile( swap_worst_idx, 1 );
					}
				}
			}
			break;
		}
	}

	state_flags &= ~0x0100;

	BaseYieldResult res{};
	res.worked_mask = worked_mask;
	res.intake = { cur_nut, cur_min, cur_ene };
	res.state_flags = state_flags;
	int eco_damage = 0;
	for ( int i = 0; i < 21; ++i ) {
		const bool worked = ( worked_mask & ( 1 << i ) ) != 0;
		if ( worked ) {
			res.worked_tiles.push_back( {
				input.base_x + detail::kRadius49Offsets[ static_cast< size_t >( i ) ][ 0 ],
				input.base_y + detail::kRadius49Offsets[ static_cast< size_t >( i ) ][ 1 ],
			} );
		}
		if ( i >= 1 ) {
			eco_damage += info[ static_cast< size_t >( i ) ].eco_base;
			if ( worked ) {
				eco_damage += info[ static_cast< size_t >( i ) ].eco_work;
			}
		}
	}
	res.eco_damage = eco_damage;
	res.specialist_count = remaining;
	res.specialist_adjust = kSpecialistAdjust;

	BestSpecialistInput default_spec_input{};
	default_spec_input.faction = input.faction;
	default_spec_input.population = pop;
	default_spec_input.minimum_size = 5;
	default_spec_input.known_mask = 0;
	default_spec_input.specialists[ 0 ] = SpecialistRow{ -1, 0, 2, 0 };
	const int fill_slot = EvaluateBestSpecialist( default_spec_input );

	const int slot_count = std::min( std::max( 0, remaining ), 16 );
	res.specialist_slots.assign( static_cast< size_t >( slot_count ), 0 );
	for ( int i = std::max( 0, specialist_count ); i < slot_count; ++i ) {
		res.specialist_slots[ static_cast< size_t >( i ) ] = fill_slot;
	}
	return res;
}

}// namespace game::backend::ai
