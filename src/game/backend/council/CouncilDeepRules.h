#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "game/backend/council/VoteRules.h"

namespace game::backend::council {

enum class CouncilRelation : int {
	Neutral = 0,
	Treaty = 1,
	Pact = 2,
	Vendetta = 3,
	BloodTruce = 4,
	SurrenderedPact = 5,
};

inline std::array< bool, 8 > ComputeEligibleGovernorCandidates(
	const std::array< int, 7 >& populations,
	uint32_t alien_mask = 0 ) {
	CouncilWorldInput world;
	world.expansion = true;
	world.bases.reserve( 7 );
	for ( int slot = 1; slot <= 7; ++slot ) {
		world.is_living[ static_cast< size_t >( slot ) ] = true;
		world.is_alien[ static_cast< size_t >( slot ) ] = ( ( alien_mask & ( 1u << slot ) ) != 0 );
		world.bases.push_back( CouncilBase{
			.owner = slot,
			.population = populations[ static_cast< size_t >( slot - 1 ) ],
		} );
	}
	const auto standings = EvaluateCouncilStandings( world );
	std::array< bool, 8 > eligible{};
	for ( const auto& entry : standings ) {
		if ( entry.faction >= 1 && entry.faction <= 7 ) {
			eligible[ static_cast< size_t >( entry.faction ) ] = entry.eligible;
		}
	}
	return eligible;
}

struct CouncilAgendaInput {
	int caller = 1;
	int governor = -1;
	int proposal = 0;
	int turn = 100;
	int interval = 20;
	int last_call = -9999;
	int last_proposal = -9999;
	bool diplomatic_victory = true;
	bool game_done = false;
	bool override_gates = false;
	uint32_t alien_mask = 0;
	uint32_t known_mask = 0;
	std::array< int, 7 > populations{};
	std::array< int, 11 > passes{};
	std::array< int, 11 > prerequisites{};
};

struct CouncilAgendaResult {
	std::vector< int > listed;
	std::string selection_result;
};

inline CouncilAgendaResult EvaluateCouncilAgenda( const CouncilAgendaInput& input ) {
	CouncilAgendaResult result;
	const auto eligible = ComputeEligibleGovernorCandidates( input.populations, 0 );

	for ( int p = 0; p < 10; ++p ) {
		const int prereq = input.prerequisites[ static_cast< size_t >( p ) ];
		if ( prereq == -2 ) {
			continue;
		}
		if ( prereq >= 0 && prereq < 32 && ( input.known_mask & ( 1u << prereq ) ) == 0 ) {
			continue;
		}
		bool ok = true;
		switch ( p ) {
			case 1:
				ok = input.diplomatic_victory && !input.game_done && input.passes[ 1 ] == 0 && ( input.caller >= 1 && input.caller <= 7 && eligible[ static_cast< size_t >( input.caller ) ] );
				break;
			case 2:
				ok = ( input.passes[ 2 ] == 0 );
				break;
			case 3:
				ok = ( input.passes[ 3 ] <= input.passes[ 4 ] );
				break;
			case 4:
				ok = ( input.passes[ 3 ] != input.passes[ 4 ] );
				break;
			case 5:
				ok = ( input.passes[ 5 ] == 0 );
				break;
			case 6:
				ok = ( input.passes[ 5 ] > 0 );
				break;
			case 8:
				ok = ( input.passes[ 8 ] <= input.passes[ 9 ] );
				break;
			case 9:
				ok = ( input.passes[ 8 ] > input.passes[ 9 ] );
				break;
			default:
				break;
		}
		if ( ok ) {
			result.listed.push_back( p );
		}
	}

	if ( result.listed.empty() ) {
		result.selection_result = "empty_agenda";
		return result;
	}
	if ( std::find( result.listed.begin(), result.listed.end(), input.proposal ) == result.listed.end() ) {
		result.selection_result = "no_selection";
		return result;
	}
	if ( input.proposal == 1 && input.alien_mask != 0 ) {
		result.selection_result = "alien_objection";
		return result;
	}
	if ( !input.override_gates ) {
		const int caller_interval =
			( input.caller == input.governor ) ? ( input.interval / 2 ) : input.interval;
		if ( input.proposal != 0 && ( input.turn - input.last_call ) < caller_interval ) {
			result.selection_result = "caller_cooldown";
			return result;
		}
		if ( ( input.turn - input.last_proposal ) < 20 ) {
			result.selection_result = "proposal_cooldown";
			return result;
		}
	}

	result.selection_result = "may_proceed";
	return result;
}

struct CouncilVoteInput {
	int caller = 1;
	int governor = -1;
	int proposal = 0;
	int turn = 99;
	int fight = 0;
	std::array< int, 4 > priorities{};
	std::array< int, 7 > populations{};
	std::array< int, 7 > coast{};
	std::array< int, 7 > commerce{};
	std::array< int, 7 > commitments{};
	std::array< CouncilRelation, 7 > relations{};
	std::array< uint32_t, 2 > weapon_tech_owners{};
};

struct CouncilVoterOutcome {
	int slot = 1;
	int preference = 0;
	int ballot = -3;
};

struct CouncilVoteResult {
	std::array< CouncilVoterOutcome, 7 > voters{};
};

inline int EvaluateProposalPreference(
	const CouncilVoteInput& input,
	int slot,
	int proposal,
	int target_slot ) {
	const auto eligible = ComputeEligibleGovernorCandidates( input.populations, 0 );
	const CouncilRelation rel = input.relations[ static_cast< size_t >( slot - 1 ) ];
	const bool is_self = ( slot == target_slot );
	const int fgt = input.fight;
	const auto& pri = input.priorities;

	switch ( proposal ) {
		case 0: {
			if ( target_slot < 1 || target_slot > 7 || !eligible[ static_cast< size_t >( target_slot ) ] ) {
				return -9;
			}
			if ( is_self ) {
				return 7 - fgt;
			}
			const int target_pop = input.populations[ static_cast< size_t >( target_slot - 1 ) ];
			bool is_top = true;
			for ( int p : input.populations ) {
				if ( p > target_pop ) {
					is_top = false;
					break;
				}
			}
			if ( rel == CouncilRelation::Vendetta ) {
				int val = -1;
				if ( slot == input.governor ) {
					val -= 2;
				}
				return val;
			}
			int val = 0;
			if ( rel == CouncilRelation::Pact || rel == CouncilRelation::SurrenderedPact ) {
				val = 0;
			}
			else if ( rel == CouncilRelation::Treaty ) {
				val = is_top ? -1 : 0;
			}
			else {
				val = is_top ? -2 : -1;
			}
			if ( slot == input.governor ) {
				val -= 1;
			}
			return val;
		}
		case 1: {
			if ( target_slot < 1 || target_slot > 7 || !eligible[ static_cast< size_t >( target_slot ) ] ) {
				return -9;
			}
			if ( is_self ) {
				return 0;
			}
			if ( rel == CouncilRelation::SurrenderedPact ) {
				return 2;
			}
			if ( rel == CouncilRelation::Pact ) {
				return 0;
			}
			return -4;
		}
		case 2:
			return 2 + ( pri[ 3 ] != 0 ? 1 : 0 ) + ( fgt < 0 ? -1 : 0 );
		case 3: {
			const int my_comm = input.commerce[ static_cast< size_t >( slot - 1 ) ];
			int ahead = 0;
			for ( int c : input.commerce ) {
				if ( c > my_comm ) {
					++ahead;
				}
			}
			int val = -ahead;
			if ( !is_self ) {
				if ( rel == CouncilRelation::Pact || rel == CouncilRelation::SurrenderedPact ) {
					val += 2;
				}
				else if ( rel == CouncilRelation::Treaty ) {
					val += 1;
				}
			}
			val += pri[ 2 ] - pri[ 3 ] - ( fgt > 0 ? 1 : 0 );
			return val;
		}
		case 4:
			return -EvaluateProposalPreference( input, slot, 3, target_slot );
		case 5:
		case 6: {
			const int mp = input.populations[ static_cast< size_t >( slot - 1 ) ];
			const int mc = input.coast[ static_cast< size_t >( slot - 1 ) ];
			const int base = 3 - 2 * pri[ 0 ];
			if ( mc < 3 ) {
				return base;
			}
			int num = ( ( mc == 3 ) ? -4 : -8 ) * mp;
			if ( !is_self && rel == CouncilRelation::Vendetta ) {
				const int cc = input.coast[ static_cast< size_t >( target_slot - 1 ) ];
				const int cp = input.populations[ static_cast< size_t >( target_slot - 1 ) ];
				if ( cc < 3 ) {
					num -= 2 * cp;
				}
				else if ( cc == 4 ) {
					num += cp;
				}
			}
			return base + ( num / mp );
		}
		case 7: {
			const int mp = input.populations[ static_cast< size_t >( slot - 1 ) ];
			const int mc = input.coast[ static_cast< size_t >( slot - 1 ) ];
			const int base = -5 - 2 * pri[ 0 ];
			if ( mc < 3 ) {
				return base;
			}
			int num = -8 * mp;
			if ( !is_self && rel == CouncilRelation::Vendetta ) {
				const int cc = input.coast[ static_cast< size_t >( target_slot - 1 ) ];
				const int cp = input.populations[ static_cast< size_t >( target_slot - 1 ) ];
				num += ( cc < 3 ? 2 : 6 ) * cp;
			}
			return base + ( num / mp );
		}
		case 8: {
			if ( input.weapon_tech_owners[ 0 ] == 0 && input.weapon_tech_owners[ 1 ] == 0 ) {
				return 0;
			}
			const uint32_t sbit = 1u << slot;
			const bool has_both = ( ( input.weapon_tech_owners[ 0 ] & sbit ) != 0 ) && ( ( input.weapon_tech_owners[ 1 ] & sbit ) != 0 );
			if ( has_both ) {
				if ( fgt < 0 ) {
					return fgt * ( 1 + pri[ 0 ] + pri[ 1 ] );
				}
				return fgt * ( 1 + pri[ 3 ] );
			}
			if ( fgt < 0 ) {
				return -3 + fgt * ( 1 + pri[ 0 ] + pri[ 1 ] );
			}
			return -3;
		}
		case 9:
			return -EvaluateProposalPreference( input, slot, 8, target_slot );
		default:
			return 0;
	}
}

inline CouncilVoteResult EvaluateCouncilVotes( const CouncilVoteInput& input ) {
	CouncilVoteResult result;
	const auto eligible = ComputeEligibleGovernorCandidates( input.populations, 0 );

	for ( int slot = 1; slot <= 7; ++slot ) {
		const size_t idx = static_cast< size_t >( slot - 1 );
		const int pref = EvaluateProposalPreference( input, slot, input.proposal, input.caller );
		int ballot = -3;
		if ( input.commitments[ idx ] != 0 ) {
			ballot = input.commitments[ idx ];
		}
		else if ( input.proposal == 0 ) {
			int best_cand = -3;
			int best_score = 0;
			for ( int cand = 1; cand <= 7; ++cand ) {
				if ( !eligible[ static_cast< size_t >( cand ) ] ) {
					continue;
				}
				const int score = ( cand == input.caller )
					? pref
					: ( ( slot == cand ) ? ( 7 - input.fight ) : -2 );
				if ( score > best_score ) {
					best_score = score;
					best_cand = cand;
				}
			}
			ballot = best_cand;
		}
		else {
			int score = pref;
			if ( slot != input.caller ) {
				const CouncilRelation rel = input.relations[ idx ];
				if ( rel == CouncilRelation::Pact || rel == CouncilRelation::SurrenderedPact ) {
					score += 1;
				}
				else if ( rel == CouncilRelation::Vendetta ) {
					score -= 1;
				}
			}
			if ( score > 0 ) {
				ballot = -1;
			}
			else if ( score < 0 ) {
				ballot = -2;
			}
			else {
				ballot = -1 - ( ( input.turn + slot ) % 3 );
			}
		}
		result.voters[ idx ] = CouncilVoterOutcome{
			.slot = slot,
			.preference = pref,
			.ballot = ballot,
		};
	}
	return result;
}

struct CouncilVotePurchaseInput {
	int caller = 2;
	int seller = 7;
	int governor = -1;
	int proposal = 2;
	int requested_vote = -1;
	int turn = 100;
	int credits = 100;
	int fear = 0;
	int fight = 0;
	CouncilRelation relation = CouncilRelation::Neutral;
	std::array< int, 4 > finance{};
	std::array< int, 7 > populations{};
	std::vector< std::array< int, 4 > > offer_weights;
};

struct CouncilVotePurchaseResult {
	std::string decision;
	std::optional< int > energy_quote;
	std::optional< int > vote_requested_in_terms;
	std::vector< int > offered_techs;
};

inline CouncilVotePurchaseResult EvaluateCouncilVotePurchase(
	const CouncilVotePurchaseInput& input ) {
	CouncilVotePurchaseResult result;
	const auto eligible = ComputeEligibleGovernorCandidates( input.populations, 0 );

	if ( input.relation == CouncilRelation::Vendetta ) {
		result.decision = "hostile_relations";
		return result;
	}
	if ( input.proposal == 0 && input.requested_vote == input.seller && input.relation != CouncilRelation::SurrenderedPact ) {
		result.decision = "vote_for_seller";
		return result;
	}

	int resistance = 0;
	if ( input.relation != CouncilRelation::SurrenderedPact ) {
		if ( input.proposal == 0 ) {
			const bool req_eligible = input.requested_vote >= 1 && input.requested_vote <= 7 && eligible[ static_cast< size_t >( input.requested_vote ) ];
			const bool seller_eligible = input.seller >= 1 && input.seller <= 7 && eligible[ static_cast< size_t >( input.seller ) ];
			if ( !req_eligible || seller_eligible ) {
				result.decision = "refused";
				return result;
			}
			if ( input.governor == input.seller ) {
				resistance = 2;
			}
			else if ( input.requested_vote == input.caller ) {
				resistance = ( input.relation == CouncilRelation::Pact ) ? 0 : 2;
			}
			else {
				if ( input.governor == input.caller && input.relation == CouncilRelation::Pact ) {
					result.decision = "refused";
					return result;
				}
				resistance = 3;
			}
		}
		else if ( input.proposal == 1 ) {
			if ( input.requested_vote == -1 && input.relation != CouncilRelation::Pact ) {
				result.decision = "refused";
				return result;
			}
			resistance = 0;
		}
		else {
			int pref = 0;
			if ( input.proposal == 2 ) {
				pref = 2 + ( input.fight < 0 ? -1 : 0 );
			}
			else if ( input.proposal == 3 ) {
				pref = ( input.relation == CouncilRelation::Pact )
					? 2
					: ( ( input.relation == CouncilRelation::Treaty ) ? 1 : 0 );
			}
			else if ( input.proposal == 4 ) {
				pref = -( ( input.relation == CouncilRelation::Pact )
							  ? 2
							  : ( ( input.relation == CouncilRelation::Treaty ) ? 1 : 0 ) );
			}
			else if ( input.proposal == 5 || input.proposal == 6 ) {
				pref = -1;
			}
			else if ( input.proposal == 7 ) {
				pref = -13;
			}
			else {
				pref = 0;
			}
			resistance = std::max( 0, ( input.requested_vote == -2 ) ? pref : -pref );
		}
		if ( resistance >= 4 ) {
			result.decision = "refused";
			return result;
		}
	}

	const int buyer_net = input.finance[ 0 ] - input.finance[ 1 ];
	const int seller_net = input.finance[ 2 ] - input.finance[ 3 ];
	const int net_max = std::max( 1, std::max( buyer_net, seller_net ) );
	int base = ( net_max + 1 ) * 2 + ( input.credits / 5 );
	if ( input.fear > 0 ) {
		base /= 4;
	}

	int energy_quote = 0;
	if ( input.relation == CouncilRelation::SurrenderedPact ) {
		energy_quote = 15 * ( ( input.governor == input.seller ) ? 2 : 1 );
	}
	else {
		const int mult = ( 12 + 5 * resistance ) * ( ( input.governor == input.seller ) ? 2 : 1 );
		energy_quote = ( base * mult ) / 16;
	}

	const int turn_scale = ( input.turn + 7 ) / 8;
	const int tech_threshold = ( energy_quote * 3 ) / 4;
	std::vector< int > kept( 4, -1 );
	if ( !input.offer_weights.empty() ) {
		int acc = 0;
		std::vector< int > used;
		for ( size_t i = 0; i < input.offer_weights.size() && i < 4; ++i ) {
			const auto& w = input.offer_weights[ i ];
			const int wsum = w[ 0 ] + w[ 1 ] + w[ 2 ] + w[ 3 ];
			const int val = ( ( w[ 0 ] == 0 ) ? ( wsum / 2 ) : wsum ) * turn_scale;
			acc += val;
			used.push_back( 10 + static_cast< int >( i ) );
			if ( acc >= tech_threshold ) {
				break;
			}
		}
		if ( acc >= tech_threshold ) {
			for ( size_t i = 0; i < used.size() && i < 4; ++i ) {
				kept[ i ] = used[ i ];
			}
		}
	}

	result.decision = "terms";
	result.energy_quote = energy_quote;
	result.vote_requested_in_terms = input.requested_vote;
	result.offered_techs = std::move( kept );
	return result;
}

}// namespace game::backend::council
