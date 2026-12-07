#pragma once

#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <vector>

#include "game/backend/ecology/NativeCaptureRules.h"
#include "game/backend/event/GameRulesAndEvents.h"
#include "game/backend/technology/ResearchCost.h"

namespace game::backend::technology {

inline constexpr uint32_t kTechFlagSecretsFirst = 0x0001u;
inline constexpr uint32_t kTechFlagCommerce = 0x0004u;
inline constexpr uint32_t kTechFlagFungusNutrients = 0x0040u;
inline constexpr uint32_t kTechFlagFungusMinerals = 0x0080u;
inline constexpr uint32_t kTechFlagFungusEnergy = 0x0100u;
inline constexpr uint32_t kPlayerFlagSecretsBonus = 0x0040u;

struct TechGrantInput {
	int faction = 1;
	int tech = 0;
	uint32_t owners = 0;
	uint32_t flags = 0;
	int source = 0;
	int project_owner = 0;
	int share_owner = 0;
	int share_threshold = 0;
	int turn = 20;
	bool researching = true;
};

struct TechGrantResult {
	uint32_t owner_mask = 0;
	std::array< int, 7 > sources{};
	std::array< int, 7 > targets{};
	std::array< int, 7 > achieved_counts{};
	std::array< int, 7 > rankings{};
	std::array< int, 7 > transcendent_counts{};
	std::array< uint32_t, 7 > player_flags{};
	std::array< int, 7 > commerce{};
	std::array< std::array< int, 3 >, 7 > fungus{};
};

inline void ApplyTechGrantRecursive(
	int faction,
	int source,
	const TechGrantInput& cfg,
	TechGrantResult& out ) {
	if ( faction < 1 || faction > 7 ) {
		return;
	}
	const size_t idx = static_cast< size_t >( faction - 1 );
	const uint32_t fbit = 1u << faction;
	const bool was_empty = ( out.owner_mask == 0 );

	out.owner_mask |= fbit;
	out.achieved_counts[ idx ] += 1;
	out.sources[ idx ] = ( source > 0 ) ? source : 0;
	if ( out.targets[ idx ] == cfg.tech ) {
		out.targets[ idx ] = -1;
	}

	if ( cfg.turn == 0 ) {
		return;
	}

	out.rankings[ idx ] += 2;
	if ( ( cfg.flags & kTechFlagSecretsFirst ) != 0 && was_empty ) {
		out.player_flags[ idx ] |= kPlayerFlagSecretsBonus;
	}

	if ( cfg.tech == 88 ) {
		out.transcendent_counts[ idx ] += 1;
	}
	else {
		if ( ( cfg.flags & kTechFlagCommerce ) != 0 ) {
			out.commerce[ idx ] += 1;
		}
		if ( ( cfg.flags & kTechFlagFungusNutrients ) != 0 ) {
			out.fungus[ idx ][ 0 ] += 1;
		}
		if ( ( cfg.flags & kTechFlagFungusMinerals ) != 0 ) {
			out.fungus[ idx ][ 1 ] += 1;
		}
		if ( ( cfg.flags & kTechFlagFungusEnergy ) != 0 ) {
			out.fungus[ idx ][ 2 ] += 1;
		}
	}

	auto owner_count = [ & ]() -> int {
		return std::popcount( out.owner_mask & 0xFEu );
	};

	if ( cfg.project_owner >= 1 && cfg.project_owner <= 7 && ( out.owner_mask & ( 1u << cfg.project_owner ) ) == 0 && owner_count() >= 3 ) {
		ApplyTechGrantRecursive( cfg.project_owner, 0, cfg, out );
	}
	if ( cfg.share_owner >= 1 && cfg.share_owner <= 7 && cfg.share_threshold > 0 && ( out.owner_mask & ( 1u << cfg.share_owner ) ) == 0 && owner_count() >= cfg.share_threshold ) {
		ApplyTechGrantRecursive( cfg.share_owner, 0, cfg, out );
	}
}

inline TechGrantResult EvaluateTechGrant( const TechGrantInput& input ) {
	TechGrantResult result;
	result.owner_mask = input.owners;
	result.sources.fill( 255 );
	const int initial_target = input.researching ? input.tech : ( ( input.tech + 1 ) % 89 );
	result.targets.fill( initial_target );

	ApplyTechGrantRecursive( input.faction, input.source, input, result );
	return result;
}

struct TechResearchInput {
	int faction = 1;
	int starting_labs = 0;
	int cost = 20;
	int credit = 0;
	bool secrets = false;
	uint32_t owners = 0;
	bool defer = false;
};

struct TechResearchResult {
	std::array< uint32_t, 2 > owner_masks{ 0, 0 };
	int target = 48;
	int cost = 20;
	int labs = 0;
	uint32_t player_flags = 0;
	int achieved_count = 0;
	int saved_advances = 0;
};

inline TechResearchResult EvaluateTechResearch( const TechResearchInput& input ) {
	TechResearchResult result;
	result.owner_masks[ 0 ] = input.owners;
	result.owner_masks[ 1 ] = 0;
	result.target = 48;
	result.cost = input.cost;
	result.labs = input.starting_labs;

	if ( input.credit <= 0 ) {
		return result;
	}

	result.labs += input.credit;
	if ( result.labs >= result.cost ) {
		const int refreshed_cost = static_cast< int >(
			HumanResearchCost( 0, 0, 0, 3, 20, 56, 100, 100, false ) );
		if ( input.defer ) {
			result.saved_advances += 1;
			result.labs = 0;
			result.cost = refreshed_cost;
		}
		else {
			const uint32_t fbit = ( input.faction >= 1 && input.faction <= 7 )
				? ( 1u << input.faction )
				: 0u;
			const bool was_empty = ( result.owner_masks[ 0 ] == 0 );
			result.owner_masks[ 0 ] |= fbit;
			result.achieved_count += 1;
			result.target = -1;
			if ( input.secrets && was_empty ) {
				result.owner_masks[ 1 ] |= fbit;
				result.achieved_count += 1;
			}
			result.labs = 0;
			result.cost = refreshed_cost;
		}
	}
	return result;
}

struct TechPickInput {
	int faction = 3;
	uint32_t known = 0;
	uint32_t priorities = 0;
	int rotation = 0;
	bool human = false;
	uint32_t seed = 0;
};

struct TechPickResult {
	std::array< std::array< int, 4 >, 4 > weights{};
	int selected = -1;
	uint32_t crt_rng = 0;
	uint32_t game_rng = 0;
};

inline TechPickResult EvaluateBlindTechPick( const TechPickInput& input ) {
	TechPickResult result;
	result.crt_rng = input.seed;
	result.game_rng = input.seed;

	const int rot = ( ( input.rotation % 4 ) + 4 ) % 4;
	for ( int i = 0; i < 4; ++i ) {
		result.weights[ static_cast< size_t >( i ) ] = { 1, 1, 1, 1 };
		result.weights[ static_cast< size_t >( i ) ][ static_cast< size_t >( ( i + rot ) % 4 ) ] = 8;
	}

	int best_id = -1;
	int best_val = -1;
	for ( int i = 0; i < 4; ++i ) {
		if ( ( input.known & ( 1u << i ) ) != 0 ) {
			continue;
		}
		const auto& w = result.weights[ static_cast< size_t >( i ) ];
		int weighted_sum = 0;
		for ( int j = 0; j < 4; ++j ) {
			const int mult = ( ( input.priorities & ( 1u << j ) ) != 0 ) ? 5 : 1;
			weighted_sum += w[ static_cast< size_t >( j ) ] * mult;
		}
		const int score = weighted_sum << 7;
		int val = 0;
		if ( input.human ) {
			val = game::backend::event::StepGameLcgRand( result.game_rng, score );
		}
		else {
			const int draw = game::backend::ecology::StepMsvcCrtRand( result.crt_rng );
			val = ( score > 0 ) ? ( draw % score ) : 0;
		}
		if ( val > best_val ) {
			best_val = val;
			best_id = ( i + 1 ) * 10;
		}
	}

	result.selected = best_id;
	return result;
}

struct TechSetupInput {
	int faction = 1;
	int turn = 0;
	bool expansion = false;
	bool alien = false;
	bool configured_bonus = false;
	uint32_t initial_owners = 0;
};

struct TechSetupResult {
	std::array< uint32_t, 3 > owner_masks{ 0, 0, 0 };
	int achieved_count = 0;
	bool reached_grant_block_end = false;
};

inline TechSetupResult EvaluateStartingTechSetup( const TechSetupInput& input ) {
	TechSetupResult result;
	result.owner_masks.fill( input.initial_owners );
	if ( input.turn != 0 ) {
		result.reached_grant_block_end = false;
		return result;
	}
	result.reached_grant_block_end = true;
	const uint32_t fbit = ( input.faction >= 1 && input.faction <= 7 ) ? ( 1u << input.faction ) : 0u;
	if ( input.configured_bonus ) {
		result.owner_masks[ 0 ] |= fbit;
		result.achieved_count += 1;
	}
	if ( input.expansion && input.alien ) {
		result.owner_masks[ 1 ] |= fbit;
		result.owner_masks[ 2 ] |= fbit;
		result.achieved_count += 2;
	}
	return result;
}

}// namespace game::backend::technology
