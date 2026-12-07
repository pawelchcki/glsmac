#pragma once

#include <array>
#include <cstddef>
#include <span>
#include <vector>

namespace game {
namespace backend {
namespace council {

struct CouncilBase {
	int owner = 0;
	int population = 0;
};

struct CouncilWorldInput {
	std::vector< CouncilBase > bases;
	int empath_guild_base = -1;
	int clinical_immortality_base = -1;
	bool expansion = true;
	std::array< bool, 8 > is_alien = {};
	std::array< bool, 8 > is_living = {};
	std::array< std::vector< int >, 8 > vote_multipliers = {};
};

struct FactionVoteStanding {
	int faction = 0;
	int votes = 0;
	bool eligible = false;
};

inline int ComputeFactionCouncilVotes( const CouncilWorldInput& world, int faction ) {
	if ( faction < 1 || faction > 7 ) {
		return 0;
	}
	if ( world.expansion && world.is_alien[ static_cast< size_t >( faction ) ] ) {
		return 0;
	}

	int votes = 0;
	for ( const auto& base : world.bases ) {
		if ( base.owner == faction ) {
			votes += base.population;
		}
	}

	if ( world.empath_guild_base >= 0
		 && static_cast< size_t >( world.empath_guild_base ) < world.bases.size()
		 && world.bases[ static_cast< size_t >( world.empath_guild_base ) ].owner == faction ) {
		votes = ( votes * 3 ) / 2;
	}

	if ( world.clinical_immortality_base >= 0
		 && static_cast< size_t >( world.clinical_immortality_base ) < world.bases.size()
		 && world.bases[ static_cast< size_t >( world.clinical_immortality_base ) ].owner == faction ) {
		votes *= 2;
	}

	for ( const int multiplier : world.vote_multipliers[ static_cast< size_t >( faction ) ] ) {
		if ( multiplier >= 0 ) {
			votes *= multiplier;
		}
	}
	return votes;
}

inline std::array< FactionVoteStanding, 7 > EvaluateCouncilStandings( const CouncilWorldInput& world ) {
	std::array< int, 8 > votes = {};
	for ( int f = 1; f <= 7; ++f ) {
		votes[ static_cast< size_t >( f ) ] = ComputeFactionCouncilVotes( world, f );
	}

	std::array< FactionVoteStanding, 7 > result = {};
	for ( int f = 1; f <= 7; ++f ) {
		const size_t idx = static_cast< size_t >( f );
		bool eligible = false;
		if ( !( world.expansion && world.is_alien[ idx ] ) ) {
			int higher_rivals = 0;
			for ( int other = 1; other <= 7; ++other ) {
				if ( other == f ) {
					continue;
				}
				const size_t oidx = static_cast< size_t >( other );
				if ( !world.is_living[ oidx ] ) {
					continue;
				}
				if ( world.expansion && world.is_alien[ oidx ] ) {
					continue;
				}
				if ( votes[ oidx ] > votes[ idx ] ) {
					++higher_rivals;
				}
			}
			eligible = higher_rivals < 2;
		}
		result[ static_cast< size_t >( f - 1 ) ] = { f, votes[ idx ], eligible };
	}
	return result;
}

}
}
}// namespace game::backend::council
