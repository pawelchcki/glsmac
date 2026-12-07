#pragma once

#include <algorithm>
#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace game {
namespace backend {
namespace technology {

inline constexpr int kTechCount = 89;
inline constexpr int kRepeatableTechId = 88;
inline constexpr int kExpansionTechFirst = 78;
inline constexpr int kExpansionTechLast = 86;

// Special synthetic facility/category tech indices consulted by tech valuation.
inline constexpr int kExplorePriorityBoostTechId = 35;
inline constexpr int kBuildPriorityBoostTechId = 59;
inline constexpr int kDreamTwisterPrereqTechId = 32;
inline constexpr int kHabComplexPrereqTechId = 63;

inline constexpr uint32_t kTechFlagSecrets = 0x1u;
inline constexpr uint32_t kGameLcgMultiplier = 1664525u;
inline constexpr uint32_t kGameLcgIncrement = 1013904223u;

struct TechValuationInput {
	int faction = 1;
	int tech = 0;
	std::array< int, 4 > weights = {};   // Explore, Discover, Build, Conquer
	std::array< int, 4 > priorities = {};// 0 or 1 each
	bool human = false;
	bool blind = false;
	uint8_t owners = 0;
	uint8_t vendettas = 0;
	uint32_t tech_flags = 0;
	int turn = 1;
	int regional_bases = 0;
	int psi_rule = 0;
	int population_rule = 0;
};

struct TechValuationResult {
	std::array< int, 4 > components = {};
	int research_value = 0;
	int trade_value = 0;
};

struct TechChoiceEntry {
	int id = 0;
	std::array< int, 4 > weights = {};
	bool owned = false;
};

struct TechSelectionInput {
	int faction = 1;
	bool human = true;
	bool blind = false;
	bool expansion = true;
	std::array< int, 4 > priorities = {};
	int former_tech = -1;
	uint32_t seed = 0;
};

struct TechSelectionResult {
	int selected = -1;
	uint32_t final_seed = 0;
};

inline bool IsTechOwnedByFaction( const int tech_id, const uint8_t owners, const int faction ) {
	if ( faction < 1 || faction > 7 || tech_id < 0 || tech_id >= kRepeatableTechId ) {
		return false;
	}
	return ( owners & static_cast< uint8_t >( 1u << faction ) ) != 0u;
}

inline int ComputeTechValue( const TechValuationInput& input, const bool trade_mode ) {
	const int priority_multiplier = trade_mode ? 1 : ( input.blind ? 4 : 2 );
	std::array< int, 4 > weighted = {};
	int value = 0;
	for ( size_t i = 0; i < 4; ++i ) {
		weighted[ i ] = input.weights[ i ]
			* ( 1 + priority_multiplier * ( input.priorities[ i ] != 0 ? 1 : 0 ) );
		value += weighted[ i ];
	}

	const uint8_t self_bit = ( input.faction >= 1 && input.faction <= 7 )
		? static_cast< uint8_t >( 1u << input.faction )
		: uint8_t{ 0 };
	const bool owns_tech = IsTechOwnedByFaction( input.tech, input.owners, input.faction );
	const bool has_vendetta = ( static_cast< uint8_t >( input.vendettas & 0xFEu & ~self_bit ) ) != 0u;

	if ( input.regional_bases >= 4 ) {
		const bool peace_conquer_deemphasis = !has_vendetta && input.priorities[ 3 ] == 0;
		const bool expanded_explore_deemphasis = input.priorities[ 0 ] == 0
			&& weighted[ 0 ] > std::max( { weighted[ 1 ], weighted[ 2 ], weighted[ 3 ] } )
			&& input.weights[ 0 ] > input.weights[ 1 ] + input.weights[ 2 ] + input.weights[ 3 ];
		if ( peace_conquer_deemphasis || expanded_explore_deemphasis ) {
			value /= 2;
		}
	}

	if ( !trade_mode && !input.human && has_vendetta && input.regional_bases > 0 ) {
		value += input.weights[ 3 ];
	}

	if ( !trade_mode ) {
		if ( input.tech == kExplorePriorityBoostTechId && input.priorities[ 0 ] != 0 ) {
			value *= 2;
		}
		if ( input.tech == kBuildPriorityBoostTechId && input.priorities[ 2 ] != 0 ) {
			value *= 2;
		}
		if ( !owns_tech ) {
			if ( input.tech == kDreamTwisterPrereqTechId && input.psi_rule > 0 ) {
				value *= 2;
			}
			if ( input.tech == kHabComplexPrereqTechId && input.population_rule > 0 ) {
				value *= 2;
			}
			if ( input.tech == kRepeatableTechId && input.population_rule > 0 && input.turn > 250 ) {
				value = ( value * 3 ) / 2;
			}
		}
		if ( ( input.tech_flags & kTechFlagSecrets ) != 0u && ( input.owners & 0xFEu ) == 0u ) {
			value *= 6;
		}
	}

	if ( trade_mode && !input.human && !owns_tech ) {
		const int owner_count = std::popcount( static_cast< uint32_t >( input.owners & 0xFEu ) );
		if ( owner_count > 1 ) {
			value = std::max( 1, value - 2 * ( owner_count - 1 ) );
		}
	}

	return value;
}

inline TechValuationResult EvaluateTechValuation( const TechValuationInput& input ) {
	return {
		input.weights,
		ComputeTechValue( input, false ),
		ComputeTechValue( input, true ),
	};
}

inline uint32_t AdvanceTechSelectionRng( uint32_t& seed ) {
	seed = seed * kGameLcgMultiplier + kGameLcgIncrement;
	return seed;
}

inline TechSelectionResult SelectResearchTech(
	const TechSelectionInput& input,
	std::span< const TechChoiceEntry > choices ) {
	std::vector< TechChoiceEntry > ordered( choices.begin(), choices.end() );
	std::sort( ordered.begin(), ordered.end(), []( const TechChoiceEntry& a, const TechChoiceEntry& b ) {
		return a.id < b.id;
	} );

	uint32_t seed = input.seed;
	int best_id = -1;
	int best_score = -1;

	for ( const auto& choice : ordered ) {
		if ( choice.id < 0 || choice.id >= kTechCount ) {
			continue;
		}
		if ( !input.expansion && choice.id >= kExpansionTechFirst && choice.id <= kExpansionTechLast ) {
			continue;
		}
		if ( choice.id < kRepeatableTechId && choice.owned ) {
			continue;
		}

		TechValuationInput val_input;
		val_input.faction = input.faction;
		val_input.tech = choice.id;
		val_input.weights = choice.weights;
		val_input.priorities = input.priorities;
		val_input.human = input.human;
		val_input.blind = input.blind;

		int value = ComputeTechValue( val_input, false );
		if ( choice.id == input.former_tech ) {
			if ( input.blind && ( input.priorities[ 0 ] != 0 || input.priorities[ 2 ] != 0 ) ) {
				return { choice.id, seed };
			}
			value *= 4;
		}

		int score = value;
		if ( input.human ) {
			const uint32_t draw = AdvanceTechSelectionRng( seed );
			const uint64_t scaled = static_cast< uint64_t >( draw & 0xFFFFu )
				* static_cast< uint64_t >( std::max( 0, value ) );
			score = static_cast< int >( scaled >> 16 );
		}

		if ( score > best_score ) {
			best_score = score;
			best_id = choice.id;
		}
	}

	return { best_id, seed };
}

}
}
}// namespace game::backend::technology
