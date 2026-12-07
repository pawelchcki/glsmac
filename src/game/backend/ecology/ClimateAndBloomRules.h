#pragma once

#include "game/backend/ecology/NativeCaptureRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <optional>

namespace game::backend::ecology {

inline constexpr uint32_t kGameStateGameDone = 0x1u;
inline constexpr uint32_t kGameStateFinalScore = 0x8u;
inline constexpr uint32_t kGameStatePerihelion = 0x100000u;
inline constexpr uint32_t kScenarioRuleNoNativeLife = 0x200000u;
inline constexpr uint32_t kShorelineTransitionClearMask = 0x81EC885Cu;
inline constexpr int kMaxVehiclePoolCapacity = 2048;

struct BloomGateInput {
	int slot = 1;
	int pending_planet = 0;
	int eco_damage = 0;
	int accumulator = 0;
	int random_draw = 0;
	uint32_t game_state = 0;
	uint32_t scenario_rules = 0;
};

struct BloomGateResult {
	int accumulator = 0;
	int roll = 0;
	int threshold = 0;
	bool search_requested = false;
};

inline BloomGateResult EvaluateBloomGate( const BloomGateInput& input ) {
	const int eco = input.eco_damage;
	const int p = input.pending_planet;
	const int delta = ( p < 0 ) ? ( ( eco * 4 ) / ( 4 - p ) ) : ( eco * ( 1 + std::min( 3, p ) ) );
	const int accumulator = input.accumulator + delta;
	const int roll = input.random_draw % 100;
	const bool perihelion = ( input.game_state & kGameStatePerihelion ) != 0u;
	const int threshold = perihelion ? ( eco / 2 ) : eco;
	const bool game_ended_without_continue =
		( ( input.game_state & kGameStateGameDone ) != 0u )
		&& ( ( input.game_state & kGameStateFinalScore ) == 0u );
	const bool no_native_life = ( input.scenario_rules & kScenarioRuleNoNativeLife ) != 0u;
	const bool search_requested = !game_ended_without_continue && !no_native_life && ( roll < threshold );
	return BloomGateResult{
		.accumulator = accumulator,
		.roll = roll,
		.threshold = threshold,
		.search_requested = search_requested,
	};
}

struct WarmingEscalationInput {
	int slot = 1;
	uint32_t human_mask = 0;
	int difficulty = 3;
	int warming_level = 0;
	int numerator = 1;
	int denominator = 1;
	int sea_level = 0;
	int magnitude = 1;
	int clean_mineral_modifier = 0;
	int council_level = 0;
	int pending = 0;
	int progress = 0;
	int step = 0;
	int threshold = 20;
};

struct WarmingEscalationResult {
	int warming_level = 0;
	int council_level = 0;
	int pending = 0;
	int progress = 0;
	int step = 0;
	int threshold = 20;
	bool schedule_issued = false;
};

inline WarmingEscalationResult EvaluateWarmingEscalation( const WarmingEscalationInput& input ) {
	WarmingEscalationResult result{
		.warming_level = input.warming_level,
		.council_level = input.council_level,
		.pending = input.pending,
		.progress = input.progress,
		.step = input.step,
		.threshold = input.threshold,
		.schedule_issued = false,
	};

	const bool is_human = ( input.human_mask & ( 1u << static_cast< unsigned >( input.slot ) ) ) != 0u;
	if ( !is_human && input.difficulty < 4 ) {
		return result;
	}

	result.warming_level += 1;
	if ( input.numerator <= 0 || input.denominator <= 0 || input.magnitude <= 0 ) {
		return result;
	}

	const int effective_sea_level = std::max( 0, input.sea_level );
	const int required = 6 + ( effective_sea_level * 3 ) / input.magnitude;
	if ( ( result.warming_level * input.numerator ) / input.denominator >= required ) {
		result.warming_level = 0;
		const int delta_council = std::max( 1, input.clean_mineral_modifier / 6 - 1 );
		result.council_level += delta_council;
		result.pending += ( delta_council * input.magnitude ) / 3;
		result.progress = 0;
		result.step = std::abs( result.pending );
		result.threshold = 20;
		result.schedule_issued = true;
	}
	return result;
}

enum class CouncilClimateBranch : int {
	Shade = 0,
	Melt = 1,
};

struct CouncilClimateActionInput {
	int action = 5;
	int prior_count = 0;
	int previous_turn = 0;
	int turn = 0;
	int magnitude = 1;
	int council_level = 0;
	int pending = 0;
	int progress = 0;
	int step = 0;
	int threshold = 20;
};

struct CouncilClimateActionResult {
	CouncilClimateBranch branch = CouncilClimateBranch::Shade;
	int action_count = 0;
	int last_action_turn = 0;
	int council_level = 0;
	int pending = 0;
	int progress = 0;
	int step = 0;
	int threshold = 20;
};

inline CouncilClimateActionResult EvaluateCouncilClimateAction( const CouncilClimateActionInput& input ) {
	const bool is_shade = ( input.action == 5 || input.action == 6 );
	const int council_level = is_shade ? ( input.council_level - 3 ) : ( input.council_level + 3 );
	const int pending = is_shade ? ( input.pending - input.magnitude ) : ( input.pending + input.magnitude );
	return CouncilClimateActionResult{
		.branch = is_shade ? CouncilClimateBranch::Shade : CouncilClimateBranch::Melt,
		.action_count = input.prior_count + 1,
		.last_action_turn = input.turn,
		.council_level = council_level,
		.pending = pending,
		.progress = 0,
		.step = std::abs( pending ),
		.threshold = 20,
	};
}

struct ClimateScheduleInput {
	int pending = 0;
	int progress = 0;
	int sea_level = 0;
	int step = 0;
	int threshold = 20;
};

struct ClimateScheduleResult {
	int pending = 0;
	int progress = 0;
	int sea_level = 0;
	int step = 0;
	int threshold = 20;
	bool refresh_requested = false;
};

inline ClimateScheduleResult EvaluateClimateScheduleStep( const ClimateScheduleInput& input ) {
	ClimateScheduleResult result{
		.pending = input.pending,
		.progress = input.progress,
		.sea_level = input.sea_level,
		.step = input.step,
		.threshold = input.threshold,
		.refresh_requested = false,
	};
	if ( result.pending == 0 || result.threshold <= 0 ) {
		return result;
	}
	result.progress += result.step;
	if ( result.progress >= result.threshold ) {
		result.progress -= result.threshold;
		if ( result.pending > 0 ) {
			result.sea_level += 1;
			result.pending -= 1;
		}
		else {
			result.sea_level -= 1;
			result.pending += 1;
		}
		result.refresh_requested = true;
	}
	return result;
}

struct ShorelineMutationInput {
	int old_band = 3;
	int climate_low_bits = 0;
	int contour = 45;
	int sea_level = 0;
	uint32_t items = 0;
};

struct ShorelineMutationResult {
	int band = 3;
	int climate_low_bits = 0;
	int contour = 45;
	int rocky_flags = 128;
	int draw_state = 4;
	uint32_t items = 0;
	std::array< uint32_t, 7 > visible_items = { 4u, 8u, 16u, 32u, 64u, 128u, 256u };
};

inline int ContourToAltitudeBand( const int adjusted_contour ) {
	if ( adjusted_contour < 15 ) { return 0; }
	if ( adjusted_contour < 32 ) { return 1; }
	if ( adjusted_contour < 45 ) { return 2; }
	if ( adjusted_contour < 60 ) { return 3; }
	if ( adjusted_contour < 75 ) { return 4; }
	if ( adjusted_contour < 80 ) { return 5; }
	return 6;
}

inline ShorelineMutationResult EvaluateShorelineMutation( const ShorelineMutationInput& input ) {
	const int band = ContourToAltitudeBand( input.contour - input.sea_level );
	uint32_t items = input.items;
	std::array< uint32_t, 7 > visible = { 4u, 8u, 16u, 32u, 64u, 128u, 256u };
	if ( ( input.old_band >= 3 ) != ( band >= 3 ) ) {
		items &= ~kShorelineTransitionClearMask;
		visible.fill( items );
	}
	return ShorelineMutationResult{
		.band = band,
		.climate_low_bits = input.climate_low_bits,
		.contour = input.contour,
		.rocky_flags = 128,
		.draw_state = 4,
		.items = items,
		.visible_items = visible,
	};
}

enum class SpawnPoolResult : int {
	None = 0,
	Reserved = 1,
	Full = 2,
};

struct BloomSpawnRequest {
	int owner = 0;
	int prototype = 8;
	int x = 0;
	int y = 0;
};

struct BloomSpawnInput {
	int slot = 1;
	int x = 0;
	int y = 0;
	int region = 1;
	int region_bases = 0;
	int occupant_flags = 0;
	int occupant_slot = 0;
	int population = 1;
	int prior_spawns = 0;
	int clean_mineral_modifier = 0;
	bool expansion = true;
	int random_draw = 0;
	int vehicle_count = 0;
};

struct BloomSpawnResult {
	SpawnPoolResult pool_result = SpawnPoolResult::None;
	bool random_draw_used = false;
	std::optional< BloomSpawnRequest > requested = std::nullopt;
	int vehicle_count = 0;
};

inline BloomSpawnResult EvaluateBloomSpawn( const BloomSpawnInput& input ) {
	BloomSpawnResult result;
	result.vehicle_count = input.vehicle_count;

	const int spawn_limit = std::min( input.population, input.clean_mineral_modifier / 3 );
	const bool tile_available = ( input.occupant_flags == 0 ) || ( input.occupant_slot == 0 );
	if ( !tile_available || input.prior_spawns >= spawn_limit ) {
		return result;
	}

	int prototype = 8;
	if ( input.region_bases == 0 ) {
		prototype = 10;
	}
	else if ( input.region >= 64 ) {
		prototype = 9;
	}
	else {
		result.random_draw_used = true;
		prototype = ( input.expansion && ( input.random_draw % 5 ) == 0 ) ? 15 : 8;
	}

	result.requested = BloomSpawnRequest{
		.owner = 0,
		.prototype = prototype,
		.x = input.x,
		.y = input.y,
	};
	if ( result.vehicle_count < kMaxVehiclePoolCapacity ) {
		result.vehicle_count += 1;
		result.pool_result = SpawnPoolResult::Reserved;
	}
	else {
		result.pool_result = SpawnPoolResult::Full;
	}
	return result;
}

struct PlanetPearlsInput {
	int defeated_owner = 0;
	int killer_owner = 1;
	int recipient = 1;
	int prototype = 8;
	int turn = 0;
	int life_flags = 0;
	bool life_state_bit = false;
	int prior_tally = 0;
	int planet = 0;
	int credits = 0;
	bool apply_credit = true;
};

struct PlanetPearlsResult {
	std::optional< int > lifecycle = std::nullopt;
	int tally = 0;
	int credits = 0;
};

inline PlanetPearlsResult EvaluatePlanetPearls( const PlanetPearlsInput& input ) {
	PlanetPearlsResult result;
	result.tally = input.prior_tally;
	result.credits = input.credits;

	if ( input.defeated_owner == 0 && input.killer_owner != 0 ) {
		const int lc = ComputeWildNativeLifecycle(
			input.turn, input.prototype, input.life_flags, input.life_state_bit );
		result.lifecycle = lc;
		result.tally += 10 * ( lc + 1 );
	}
	if ( input.apply_credit && result.tally > 0 ) {
		result.credits += result.tally;
	}
	return result;
}

}// namespace game::backend::ecology
