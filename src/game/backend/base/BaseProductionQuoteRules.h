#pragma once

#include "game/backend/unit/PrototypeCost.h"

namespace game::backend::base {

struct BaseProductionQuoteInput {
	int unit_id = 0;
	int base_id = 0;
	int stored_rows = 0;
	int plan = 0;
	int offense = 1;
	bool brood_pit = false;
	// Custom faction design fields (unit_id >= 64).
	bool prototyped = false;
	bool free_prototypes = false;
	bool skunkworks = false;
	int difficulty = 0;
	int triad = 0;
	int reactor = 1;
	int component_cost = 1;
	int surcharge_percent = 50;
};

struct BaseProductionQuoteResult {
	int production_rows = 0;
	bool has_prototype_surcharge = false;
};

inline BaseProductionQuoteResult EvaluateBaseProductionQuote(
	const BaseProductionQuoteInput& input ) {
	constexpr int kPredefinedSlotLimit = 64;
	constexpr int kSporeLauncherUnitId = 15;
	constexpr int kColonyPlan = 8;

	int rows = input.stored_rows;

	if ( input.unit_id < kPredefinedSlotLimit
		 && input.brood_pit
		 && ( input.offense < 0 || input.unit_id == kSporeLauncherUnitId ) ) {
		rows = ( rows * 3 ) / 4;
	}

	if ( input.plan == kColonyPlan && rows < 1 ) {
		rows = 1;
	}

	bool has_surcharge = false;
	if ( input.unit_id >= kPredefinedSlotLimit
		 && !input.prototyped
		 && !input.free_prototypes
		 && !input.skunkworks
		 && input.difficulty >= 2 ) {
		const int base_cost = unit::PrototypeBaseCost(
			2,
			input.triad,
			false,
			input.offense,
			0,
			input.component_cost,
			2,
			input.reactor );
		const int extra = ( base_cost * input.surcharge_percent + 50 ) / 100;
		if ( extra > 0 ) {
			rows += extra;
			has_surcharge = true;
		}
	}

	return BaseProductionQuoteResult{ rows, has_surcharge };
}

}// namespace game::backend::base
