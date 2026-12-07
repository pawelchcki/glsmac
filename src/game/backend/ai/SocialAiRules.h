#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

namespace game::backend::ai {

// ============================================================================
// Social engineering recommendations & policy scores
// (`ai.social_policy_recommendation.v1`)
// ============================================================================

enum class SocialRelation : uint8_t {
	None = 0,
	Truce = 1,
	Treaty = 2,
	Pact = 3,
	Vendetta = 4,
};

struct SocialPolicyInput {
	int slot = 3;
	std::array< int, 4 > priorities = { 0, 0, 0, 0 };// Growth, Tech, Wealth, Power
	int fight = 0;                                   // -1, 0, +1
	int focus_rating = 0;                            // 0 = ordinary, 1..10 = rating-focused
	int agenda = 0;                                  // 0 = absent, 1..12
	int opposition = 0;                              // 0 = absent, 1..12
	std::array< int, 4 > current = { 0, 0, 0, 0 };
	uint32_t known_tech_mask = 0; // 12-bit mask
	std::vector< int > population;// 1..3 base sizes
	SocialRelation relation = SocialRelation::Truce;
	int rival_mind_control_total = 0;
};

struct SocialScoreEntry {
	int combo = 0;
	int score = 0;
};

struct SocialPolicyResult {
	std::array< int, 4 > recommended = { 0, 0, 0, 0 };
	std::vector< SocialScoreEntry > scores;
};

namespace detail {

// Ratings order:
// 0: Economy, 1: Efficiency, 2: Support, 3: Talent, 4: Morale,
// 5: Police, 6: Growth, 7: Planet, 8: Probe, 9: Industry, 10: Research
inline std::array< int, 11 > SocialRatingsForCombo( int combo ) {
	std::array< int, 11 > r = {};
	const int pol_m = combo & 3;
	const int eco_m = ( combo >> 2 ) & 3;
	const int val_m = ( combo >> 4 ) & 3;
	const int fut_m = ( combo >> 6 ) & 3;

	// Politics
	if ( pol_m == 1 ) {
		r[ 2 ] += 2;
		r[ 5 ] += 1;
	}
	else if ( pol_m == 2 ) {
		r[ 6 ] += 3;
		r[ 2 ] -= 2;
	}
	else if ( pol_m == 3 ) {
		r[ 1 ] += 2;
		r[ 4 ] -= 1;
	}

	// Economics
	if ( eco_m == 1 ) {
		r[ 0 ] += 3;
		r[ 5 ] -= 2;
	}
	else if ( eco_m == 2 ) {
		r[ 9 ] += 2;
		r[ 1 ] -= 2;
	}
	else if ( eco_m == 3 ) {
		r[ 7 ] += 3;
		r[ 6 ] -= 1;
	}

	// Values
	if ( val_m == 1 ) {
		r[ 10 ] += 4;
		r[ 8 ] -= 2;
	}
	else if ( val_m == 2 ) {
		r[ 9 ] += 2;
		r[ 0 ] += 1;
	}
	else if ( val_m == 3 ) {
		r[ 4 ] += 3;
		r[ 2 ] += 1;
	}

	// Future Society
	if ( fut_m == 1 ) {
		r[ 5 ] += 3;
		r[ 9 ] -= 1;
	}
	else if ( fut_m == 2 ) {
		r[ 1 ] += 2;
		r[ 8 ] += 2;
	}
	else if ( fut_m == 3 ) {
		r[ 3 ] += 3;
		r[ 6 ] += 1;
	}
	return r;
}

inline int SocialSupportCost( int sup ) {
	switch ( sup ) {
		case -2:
			return 8;
		case -1:
			return 5;
		case 0:
			return 4;
		case 1:
			return 2;
		case 2:
			return 1;
		case 3:
			return 0;
		default:
			return std::max( 0, 4 - sup );
	}
}

inline int SocialEfficLoss( int eff ) {
	switch ( eff ) {
		case -2:
			return 13;
		case 0:
			return 8;
		case 2:
			return 4;
		case 4:
			return 2;
		default:
			return std::max( 0, 8 - 2 * eff );
	}
}

inline int SocialProbeWeight( SocialRelation rel, int mc, int nb, int T, int W ) {
	const int base_v = 1 + mc / 4;
	int mult = 0;
	switch ( rel ) {
		case SocialRelation::Pact:
			mult = 0;
			break;
		case SocialRelation::Vendetta:
			mult = base_v;
			break;
		case SocialRelation::Truce:
			mult = base_v / 2;
			break;
		case SocialRelation::None:
		case SocialRelation::Treaty:
			mult = base_v / 4;
			break;
	}
	return mult * ( nb + 1 ) * ( 1 + ( ( T != 0 || W != 0 ) ? 1 : 0 ) );
}

inline int SocialGrowthScore( const std::vector< int >& pop, int G, int T, int W, int gro ) {
	if ( gro == 0 ) {
		return 0;
	}
	int room_total = 3;
	for ( int p : pop ) {
		room_total += std::min( 5, 7 - p );
	}
	const int inner = ( room_total * gro * 2 * ( 2 + 2 * G - W ) ) / 10;
	return ( inner * ( ( G != 0 || W != 0 ) ? 2 : 1 ) ) / ( 1 + T );
}

}// namespace detail

inline SocialPolicyResult EvaluateSocialPolicyRecommendation( const SocialPolicyInput& input ) {
	SocialPolicyResult result;
	const int G = input.priorities[ 0 ] ? 1 : 0;
	const int T = input.priorities[ 1 ] ? 1 : 0;
	const int W = input.priorities[ 2 ] ? 1 : 0;
	const int P = input.priorities[ 3 ] ? 1 : 0;
	const int nb = static_cast< int >( input.population.size() );
	int tot_pop = 0;
	for ( int p : input.population ) {
		tot_pop += p;
	}

	const int fr = input.focus_rating;
	const int ef = ( fr != 0 ) ? input.fight : ( P ? 1 : ( W ? -1 : 0 ) );

	const int opp_cat = ( input.opposition > 0 ) ? ( input.opposition - 1 ) / 3 : -1;
	const int opp_mod = ( input.opposition > 0 ) ? ( input.opposition - 1 ) % 3 + 1 : -1;
	const int ag_cat = ( input.agenda > 0 ) ? ( input.agenda - 1 ) / 3 : -1;
	const int ag_mod = ( input.agenda > 0 ) ? ( input.agenda - 1 ) % 3 + 1 : -1;

	const int gp = ( G != 0 || P != 0 ) ? 1 : 0;
	const int w_sup = ( 2 * ( 1 + G ) * ( 1 + 2 * P ) ) / ( 1 + T );
	const int base_slope = ( ef < 0 ) ? 2 : ( ef > 0 ? 6 : 3 );
	const int slope_nb = base_slope * ( 1 + gp );
	const int intercept = -( 24 * ( 1 + G ) ) / ( 1 + W ) + ( 1 - W ) / ( 1 + T ) - ( 2 * W ) / ( 1 + gp );
	const int pw = detail::SocialProbeWeight( input.relation, input.rival_mind_control_total, nb, T, W );

	int best_score = -2147483647 - 1;
	int best_combo = 0;

	for ( int cb = 0; cb < 256; ++cb ) {
		bool allowed = true;
		for ( int cat = 0; cat < 4; ++cat ) {
			const int m = ( cb >> ( 2 * cat ) ) & 3;
			if ( m != 0 && ( ( input.known_tech_mask >> ( 3 * cat + m - 1 ) ) & 1U ) == 0U ) {
				allowed = false;
				break;
			}
			if ( cat == opp_cat && m == opp_mod ) {
				allowed = false;
				break;
			}
			if ( cat == ag_cat && m != 0 && m != ag_mod ) {
				allowed = false;
				break;
			}
		}
		if ( !allowed ) {
			continue;
		}

		const auto r = detail::SocialRatingsForCombo( cb );
		const int eco = r[ 0 ];
		const int eff = r[ 1 ];
		const int sup = r[ 2 ];
		const int tal = r[ 3 ];
		const int mor = r[ 4 ];
		const int pol = r[ 5 ];
		const int gro = r[ 6 ];
		const int pla = r[ 7 ];
		const int pro = r[ 8 ];
		const int ind = r[ 9 ];
		const int res = r[ 10 ];

		int score = intercept;

		// Support (4 regional combat units incur extra upkeep at negative Support)
		int sup_cost = detail::SocialSupportCost( sup );
		if ( sup < 0 && eco >= 3 ) {
			sup_cost /= 2;
		}
		if ( sup < 0 ) {
			sup_cost += 4;
		}
		score += -sup_cost * w_sup;

		// Efficiency (Economy == 1 offsets 1 efficiency loss at 3+ bases)
		const int eff_loss = detail::SocialEfficLoss( eff ) - ( eco == 1 ? ( nb / 3 ) : 0 );
		score += ( -eff_loss * ( 1 + 2 * T ) ) / ( 1 + gp );

		// Police (including Pol=0 base) + Pol<0 * Tal>0 psych interaction
		if ( pol >= 0 ) {
			score += slope_nb * nb + ( pol * nb * ( 1 + gp ) ) / ( 1 + W );
		}
		else {
			score += ( ( 2 + pol ) * slope_nb * nb ) / 2 + ( pol * ( nb - 1 ) * ( 1 + gp ) ) / ( 1 + W );
			if ( tal > 0 ) {
				score += ( pol * ( 1 + gp ) ) / ( 1 + W );
			}
		}

		// Industry
		int ind_v = ( tot_pop * ind * ( 9 + 2 * W ) ) / 10;
		ind_v = ( ind_v * ( 2 + W ) * ( 1 + P ) ) / 2;
		if ( T != 0 ) {
			ind_v /= 2;
		}
		if ( ef < 0 && W == 0 ) {
			ind_v /= 2;
		}
		score += ind_v;

		// Research
		score += ( res * ( 1 + T ) ) / ( 1 + P );

		// Morale
		if ( mor != 0 ) {
			const int eff_mor = 2 * mor - ( mor >= 2 ? 1 : 0 );
			int mv = ( 5 * nb * ( 2 + ef ) * eff_mor ) / 8;
			if ( P != 0 ) {
				mv *= 3;
			}
			if ( G != 0 || W != 0 ) {
				mv /= 2;
			}
			score += mv;
		}

		// Probe
		if ( pro != 0 ) {
			score += ( pro / 2 ) * pw;
		}

		// Planet
		score += ( 6 * pla * ( 1 + G ) ) / ( 1 + W );

		// Economy
		if ( eco >= 1 ) {
			const int eco_base = ( W != 0 || T != 0 ) ? 2 * ( 1 + W + 2 * T ) : 1;
			score += eco_base / ( 1 + gp );
		}

		// Growth
		score += detail::SocialGrowthScore( input.population, G, T, W, gro );

		// Agenda bonus
		if ( ag_cat >= 0 && ( ( cb >> ( 2 * ag_cat ) ) & 3 ) == ag_mod ) {
			score += nb;
		}

		// Focus rating
		if ( fr >= 1 && fr <= 10 ) {
			score += 1000 * r[ fr ];
		}

		// Upheaval penalty
		int changes = 0;
		for ( int cat = 0; cat < 4; ++cat ) {
			if ( ( ( cb >> ( 2 * cat ) ) & 3 ) != input.current[ cat ] ) {
				++changes;
			}
		}
		if ( changes > 0 ) {
			const int c1 = changes + 1;
			score -= c1 * c1 * c1;
		}

		result.scores.push_back( SocialScoreEntry{ cb, score } );
		if ( score >= best_score ) {
			best_score = score;
			best_combo = cb;
		}
	}

	result.recommended = {
		best_combo & 3,
		( best_combo >> 2 ) & 3,
		( best_combo >> 4 ) & 3,
		( best_combo >> 6 ) & 3,
	};
	return result;
}

}// namespace game::backend::ai
