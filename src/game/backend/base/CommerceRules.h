#pragma once

#include <algorithm>
#include <array>
#include <span>
#include <vector>

namespace game::backend::base {

enum class DiplomaticStatus : int {
	None = 0,
	Truce = 1,
	Treaty = 2,
	Pact = 3,
	PactBitOnly = 4,
	Vendetta = 5,
};

struct CommerceBaseEntry {
	int owner = 1;
	int gross_energy = 0;
};

struct CommerceFactionState {
	int slot = 1;
	int rule_commerce = 0;
	int pending_economy = 0;
	int owned_commerce_techs = 0;
	int sanction_turns = 0;
	bool alien = false;
};

struct CommerceRelationEntry {
	int peer = 1;
	DiplomaticStatus forward = DiplomaticStatus::None;
	DiplomaticStatus reverse = DiplomaticStatus::None;
	bool atrocity_victim = false;
};

struct RankedCommerceInput {
	std::span< const CommerceBaseEntry > bases = {};
	int current_base = 0;
	int convoy_energy = 0;
	int commerce_tech_count = 0;
	std::span< const CommerceFactionState > factions = {};
	std::span< const CommerceRelationEntry > relations = {};
	int governor = -1;
	int trade_passes = 0;
	int trade_repeals = 0;
	int empath_guild_base = -1;
	int planetary_energy_grid_base = -1;
};

struct CommercePartnerLookup {
	int faction = 0;
	int base = -1;
};

struct RankedCommerceResult {
	std::array< int, 7 > effective_commerce = {};
	int current_rank = 0;
	std::vector< CommercePartnerLookup > partner_lookups = {};
	std::array< int, 7 > import_energy = {};
	std::array< int, 7 > export_energy = {};
	int energy_intake_after_trade = 0;
};

inline int ComputeEffectiveCommerceRating( const CommerceFactionState& faction ) {
	int bonus = faction.rule_commerce + faction.owned_commerce_techs;
	if ( faction.pending_economy >= 5 ) {
		bonus += 3;
	}
	else if ( faction.pending_economy >= 4 ) {
		bonus += 2;
	}
	else if ( faction.pending_economy >= 3 ) {
		bonus += 1;
	}
	return bonus;
}

inline bool HasCommerceTreatyBit( const DiplomaticStatus status ) {
	return status == DiplomaticStatus::Treaty || status == DiplomaticStatus::Pact;
}

inline bool HasCommercePactBit( const DiplomaticStatus status ) {
	return status == DiplomaticStatus::Pact || status == DiplomaticStatus::PactBitOnly;
}

inline std::vector< int > RankFactionBasesDescending(
	const std::span< const CommerceBaseEntry > bases,
	const int faction_slot ) {
	std::vector< int > slots;
	for ( size_t i = 0; i < bases.size(); ++i ) {
		if ( bases[ i ].owner == faction_slot ) {
			slots.push_back( static_cast< int >( i ) );
		}
	}
	std::sort( slots.begin(), slots.end(), [ &bases ]( const int lhs, const int rhs ) {
		if ( bases[ static_cast< size_t >( lhs ) ].gross_energy
			 != bases[ static_cast< size_t >( rhs ) ].gross_energy ) {
			return bases[ static_cast< size_t >( lhs ) ].gross_energy
				> bases[ static_cast< size_t >( rhs ) ].gross_energy;
		}
		return lhs > rhs;
	} );
	return slots;
}

inline RankedCommerceResult EvaluateRankedCommerce( const RankedCommerceInput& input ) {
	RankedCommerceResult result;

	std::array< const CommerceFactionState*, 8 > faction_by_slot = {};
	for ( const auto& faction : input.factions ) {
		if ( faction.slot >= 1 && faction.slot <= 7 ) {
			faction_by_slot[ static_cast< size_t >( faction.slot ) ] = &faction;
			result.effective_commerce[ static_cast< size_t >( faction.slot - 1 ) ] =
				ComputeEffectiveCommerceRating( faction );
		}
	}

	std::array< const CommerceRelationEntry*, 8 > relation_by_peer = {};
	for ( const auto& rel : input.relations ) {
		if ( rel.peer >= 1 && rel.peer <= 7 ) {
			relation_by_peer[ static_cast< size_t >( rel.peer ) ] = &rel;
		}
	}

	const auto& active_base = input.bases[ static_cast< size_t >( input.current_base ) ];
	const int owner = active_base.owner;
	const auto owner_ranked = RankFactionBasesDescending( input.bases, owner );
	for ( size_t idx = 0; idx < owner_ranked.size(); ++idx ) {
		if ( owner_ranked[ idx ] == input.current_base ) {
			result.current_rank = static_cast< int >( idx );
			break;
		}
	}

	result.energy_intake_after_trade = active_base.gross_energy + input.convoy_energy;
	const bool global_trade_pact = input.trade_passes > input.trade_repeals;
	const int divisor = input.commerce_tech_count + 1;
	const CommerceFactionState* owner_faction = faction_by_slot[ static_cast< size_t >( owner ) ];

	for ( int peer = 1; peer <= 7; ++peer ) {
		result.import_energy[ static_cast< size_t >( peer - 1 ) ] = 0;
		result.export_energy[ static_cast< size_t >( peer - 1 ) ] = 0;

		if ( peer == owner ) {
			continue;
		}
		const CommerceRelationEntry* rel = relation_by_peer[ static_cast< size_t >( peer ) ];
		if ( rel == nullptr ) {
			continue;
		}
		if ( !HasCommerceTreatyBit( rel->forward ) && !HasCommerceTreatyBit( rel->reverse ) ) {
			continue;
		}
		const auto peer_ranked = RankFactionBasesDescending( input.bases, peer );
		if ( peer_ranked.empty() ) {
			continue;
		}

		const int partner_base =
			static_cast< size_t >( result.current_rank ) < peer_ranked.size()
			? peer_ranked[ static_cast< size_t >( result.current_rank ) ]
			: -1;
		result.partner_lookups.push_back( CommercePartnerLookup{ peer, partner_base } );
		if ( partner_base < 0 ) {
			continue;
		}

		const CommerceFactionState* peer_faction = faction_by_slot[ static_cast< size_t >( peer ) ];
		if ( owner_faction == nullptr || peer_faction == nullptr ) {
			continue;
		}
		if ( owner_faction->alien || peer_faction->alien
			 || owner_faction->sanction_turns > 0 || peer_faction->sanction_turns > 0 ) {
			continue;
		}

		int raw = ( active_base.gross_energy
					+ input.bases[ static_cast< size_t >( partner_base ) ].gross_energy + 7 )
			/ 8;
		if ( global_trade_pact ) {
			raw *= 2;
		}

		const bool is_pact = HasCommercePactBit( rel->forward );
		int imp = ( raw * ( result.effective_commerce[ static_cast< size_t >( owner - 1 ) ] + 1 ) + divisor / 2 ) / divisor;
		int exp = ( raw * ( result.effective_commerce[ static_cast< size_t >( peer - 1 ) ] + 1 ) + divisor / 2 ) / divisor;
		if ( !is_pact ) {
			imp /= 2;
			exp /= 2;
		}
		if ( input.governor == owner ) {
			++imp;
		}
		if ( input.governor == peer ) {
			++exp;
		}

		result.import_energy[ static_cast< size_t >( peer - 1 ) ] = imp;
		result.export_energy[ static_cast< size_t >( peer - 1 ) ] = exp;
		result.energy_intake_after_trade += imp;
	}

	return result;
}

}// namespace game::backend::base
