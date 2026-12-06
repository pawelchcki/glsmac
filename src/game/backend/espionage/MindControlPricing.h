#pragma once

#include "game/backend/map/tile/Geometry.h"

#include <algorithm>
#include <cstdint>
#include <optional>
#include <span>

namespace game {
namespace backend {
namespace espionage {

enum class BaseMoodState : int {
	Normal = 0,
	Riots = 1,
	GoldenAge = 2,
};

enum class BuyerRelation : int {
	None = 0,
	Treaty = 1,
	Pact = 2,
	PactAndTreaty = 3,
};

enum class TargetGrievance : int {
	None = 0,
	Revenge = 1,
	Atrocity = 2,
	Both = 3,
};

enum class HumanParticipation : int {
	Neither = 0,
	Buyer = 1,
	Target = 2,
	Both = 3,
};

enum class GarrisonPlan : int {
	Offense = 0,
	Combat = 1,
	Defense = 2,
};

struct GarrisonUnit {
	GarrisonPlan plan = GarrisonPlan::Combat;
	bool encrypted = false;
};

struct MindControlPricingInput {
	int map_width = 64;
	bool flat_map = false;
	std::optional< int > hq_x;
	std::optional< int > hq_y;
	int base_x = 0;
	int base_y = 0;

	int population = 1;
	bool has_genejack = false;
	bool has_creche = false;
	bool has_punishment = false;
	bool stapled = false;
	bool former_buyer = false;

	BaseMoodState state = BaseMoodState::Normal;
	BuyerRelation relations = BuyerRelation::None;
	TargetGrievance grievance = TargetGrievance::None;
	HumanParticipation humans = HumanParticipation::Buyer;
	int target_difficulty = 0;

	int target_credits = 0;
	int target_market_cost = 0;
	int buyer_mind_control_total = 0;
	int buyer_commerce_bonus = 0;
	int target_commerce_bonus = 0;
};

struct MindControlQuote {
	int mind_control = 0;
	int corner_market = 0;
};

// Computes either the direct base mind-control price (corner_market == false)
// or the base's contribution to cornering the global energy market
// (corner_market == true). Returns -1 for direct mind control of a Headquarters.
inline int ComputeBaseMindControlPrice(
	const MindControlPricingInput& input,
	std::span< const GarrisonUnit > garrison,
	bool corner_market ) {
	const bool has_hq = input.hq_x.has_value() && input.hq_y.has_value();
	const bool is_hq_base = has_hq && *input.hq_x == input.base_x && *input.hq_y == input.base_y;
	if ( is_hq_base && !corner_market ) {
		return -1;
	}

	int dist = 12;
	if ( has_hq ) {
		const int raw = map::tile::GetVectorDistance(
			input.base_x, input.base_y, *input.hq_x, *input.hq_y, input.map_width, input.flat_map );
		dist = std::max( 1, raw );
	}

	if ( input.has_genejack ) {
		dist *= 2;
	}
	if ( input.has_creche ) {
		dist /= 2;
	}
	if ( input.has_punishment ) {
		dist /= 2;
	}
	if ( input.stapled ) {
		dist /= 2;
	}

	const int64_t unit_cost = static_cast< int64_t >( 1200 + input.target_credits + input.target_market_cost )
		/ ( dist + 4 );

	int64_t non_defense_units = 0;
	int64_t encrypted_units = 0;
	for ( const auto& unit : garrison ) {
		if ( unit.plan != GarrisonPlan::Defense ) {
			++non_defense_units;
		}
		if ( unit.encrypted ) {
			++encrypted_units;
		}
	}

	const int64_t multiplier = static_cast< int64_t >( input.population )
		+ static_cast< int64_t >( input.buyer_mind_control_total / 4 )
		+ non_defense_units * ( 1 + encrypted_units );

	int64_t cost = unit_cost * multiplier;

	const bool has_pact = input.relations == BuyerRelation::Pact
		|| input.relations == BuyerRelation::PactAndTreaty;
	const bool has_treaty = input.relations == BuyerRelation::Treaty
		|| input.relations == BuyerRelation::PactAndTreaty;

	if ( corner_market ) {
		if ( has_pact ) {
			cost /= 2;
		}
		if ( has_treaty ) {
			cost /= 2;
		}
		const int64_t target_factor = static_cast< int64_t >( input.target_commerce_bonus )
				* input.target_commerce_bonus
			+ 1;
		const int64_t buyer_factor = static_cast< int64_t >( input.buyer_commerce_bonus )
				* input.buyer_commerce_bonus
			+ 1;
		cost = ( cost * target_factor ) / buyer_factor;
	}
	else {
		if ( has_pact ) {
			cost *= 2;
		}
	}

	if ( input.former_buyer ) {
		cost /= 2;
	}

	if ( input.state == BaseMoodState::Riots ) {
		cost /= 2;
	}
	else if ( input.state == BaseMoodState::GoldenAge ) {
		cost *= 2;
	}

	if ( input.grievance == TargetGrievance::Atrocity || input.grievance == TargetGrievance::Both ) {
		cost *= 2;
	}
	else if ( input.grievance == TargetGrievance::Revenge ) {
		cost = ( cost * 3 ) / 2;
	}

	if ( input.humans == HumanParticipation::Target && input.target_difficulty > 3 ) {
		cost = ( cost * 3 ) / input.target_difficulty;
	}

	return static_cast< int >( cost );
}

inline MindControlQuote QuoteBaseMindControl(
	const MindControlPricingInput& input,
	std::span< const GarrisonUnit > garrison ) {
	return {
		ComputeBaseMindControlPrice( input, garrison, false ),
		ComputeBaseMindControlPrice( input, garrison, true ),
	};
}

}
}
}// namespace game::backend::espionage
