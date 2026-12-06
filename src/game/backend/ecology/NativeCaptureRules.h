#pragma once

#include <algorithm>
#include <cstdint>
#include <span>
#include <vector>

namespace game::backend::ecology {

inline constexpr uint32_t kNativeCaptureFlagAttempted = 0x2000u;
inline constexpr uint32_t kNativeCaptureAttackModeFlag = 0x2u;
inline constexpr uint32_t kNativeLifecycleStateBit = 0x100u;

enum class NativeCaptureCheckpoint : int {
	StackTransferred = 0,
	CaptureFailed = 1,
	Agitated = 2,
	OrdinaryCombat = 3,
	AlternateCombat = 4,
};

struct NativeCaptureTargetResult {
	int owner = 0;
	int morale = 2;
	int home = -1;
	uint32_t flags = 0;
	int moves_spent = 0;
};

struct NativeCaptureInput {
	int faction = 1;
	int target_owner = 0;
	int triad = 0;
	int morale = 2;
	int moves_spent = 0;
	int planet = 0;
	int base_planet = 0;
	int active = 0;
	uint32_t attack_flags = 0;
	uint32_t target_flags = 0;
	uint32_t faction_flags = 0;
	uint32_t installations = 0;
	int agitation_owner = 0;
	int eco_damage = 0;
	int near_owner = 1;
	int near_pop = 3;
	int target_slot = 1;
	int turn = 0;
	uint32_t seed = 0;
	std::span< const int > stack = {};
};

struct NativeCaptureResult {
	NativeCaptureCheckpoint checkpoint = NativeCaptureCheckpoint::OrdinaryCombat;
	uint32_t final_seed = 0;
	std::vector< int > random_draws = {};
	std::vector< NativeCaptureTargetResult > targets = {};
};

inline int StepMsvcCrtRand( uint32_t& seed ) {
	seed = seed * 214013u + 2531011u;
	return static_cast< int >( ( seed >> 16 ) & 0x7FFFu );
}

inline bool IsCapturableNativePrototype( const int prototype_id ) {
	return prototype_id == 8 || prototype_id == 9 || prototype_id == 10
		|| prototype_id == 14 || prototype_id == 15;
}

// Wild native lifecycle progression by turn, unit lifecycle flag bits (bits 3..4),
// lifecycle state bit (bit 8), and Locusts of Chiron (+1) bonus.
inline int ComputeWildNativeLifecycle(
	const int turn,
	const int prototype_id,
	const int life_flags,
	const bool life_state_bit ) {
	int grade = 0;
	if ( turn >= 330 ) {
		grade = 6;
	}
	else if ( turn >= 250 ) {
		grade = 4;
	}
	else if ( turn >= 170 ) {
		grade = 3;
	}
	else if ( turn >= 90 ) {
		grade = 2;
	}
	else if ( turn >= 45 ) {
		grade = 1;
	}

	grade += life_flags & 3;
	if ( life_state_bit ) {
		grade += 1;
	}
	if ( prototype_id == 10 ) {
		grade += 1;
	}
	return std::clamp( grade, 0, 6 );
}

inline NativeCaptureResult EvaluateNativeCapture( const NativeCaptureInput& input ) {
	NativeCaptureResult result;
	result.final_seed = input.seed;
	result.targets.reserve( input.stack.size() );
	for ( size_t i = 0; i < input.stack.size(); ++i ) {
		result.targets.push_back( NativeCaptureTargetResult{
			.owner = input.target_owner,
			.morale = 2,
			.home = -1,
			.flags = input.target_flags,
			.moves_spent = 0,
		} );
	}

	if ( ( input.attack_flags & kNativeCaptureAttackModeFlag ) == 0u ) {
		result.checkpoint = NativeCaptureCheckpoint::AlternateCombat;
		return result;
	}

	if ( input.target_slot < 1 || static_cast< size_t >( input.target_slot ) > input.stack.size() ) {
		result.checkpoint = NativeCaptureCheckpoint::OrdinaryCombat;
		return result;
	}

	const size_t selected_index = static_cast< size_t >( input.target_slot - 1 );
	const int selected_prototype = input.stack[ selected_index ];

	if ( input.target_owner != 0 || input.triad == 2 || input.planet <= 0
		 || !IsCapturableNativePrototype( selected_prototype ) ) {
		result.checkpoint = NativeCaptureCheckpoint::OrdinaryCombat;
		return result;
	}

	const int max_movement_points = 3 * ( 1 + ( input.morale == 6 ? 1 : 0 ) );
	const int remaining_movement = max_movement_points - input.moves_spent;
	const bool guaranteed_first_capture = input.base_planet > 0 && input.active == 0;
	if ( !guaranteed_first_capture && remaining_movement < 3 ) {
		result.checkpoint = NativeCaptureCheckpoint::OrdinaryCombat;
		return result;
	}

	if ( input.agitation_owner == input.faction || input.eco_damage > 0 ) {
		result.checkpoint = NativeCaptureCheckpoint::Agitated;
		return result;
	}

	if ( ( input.target_flags & kNativeCaptureFlagAttempted ) != 0u ) {
		result.checkpoint = NativeCaptureCheckpoint::CaptureFailed;
		return result;
	}

	const int draw1 = StepMsvcCrtRand( result.final_seed );
	result.random_draws.push_back( draw1 );
	if ( ( draw1 % 4 ) < input.planet ) {
		const int draw2 = StepMsvcCrtRand( result.final_seed );
		result.random_draws.push_back( draw2 );
		const int crowd_denominator = 100 + input.turn / 5;
		if ( ( draw2 % crowd_denominator ) < 10 * input.active ) {
			const int draw3 = StepMsvcCrtRand( result.final_seed );
			result.random_draws.push_back( draw3 );
			if ( ( draw3 % 10 ) != 0 ) {
				result.targets[ selected_index ].flags |= kNativeCaptureFlagAttempted;
				result.checkpoint = NativeCaptureCheckpoint::CaptureFailed;
				return result;
			}
		}
	}
	else if ( !guaranteed_first_capture ) {
		result.targets[ selected_index ].flags |= kNativeCaptureFlagAttempted;
		result.checkpoint = NativeCaptureCheckpoint::CaptureFailed;
		return result;
	}

	const int assigned_home = ( input.near_owner == input.faction && input.near_pop >= 3 ) ? 1 : -1;
	const int life_flags = static_cast< int >( ( input.target_flags >> 3 ) & 3u );
	const bool life_state_bit = ( input.target_flags & kNativeLifecycleStateBit ) != 0u;
	for ( size_t i = 0; i < input.stack.size(); ++i ) {
		const int proto = input.stack[ i ];
		result.targets[ i ].owner = input.faction;
		result.targets[ i ].home = assigned_home;
		result.targets[ i ].morale = ComputeWildNativeLifecycle( input.turn, proto, life_flags, life_state_bit );
		result.targets[ i ].moves_spent = ( proto == 10 ) ? 9 : 3;
	}

	result.checkpoint = NativeCaptureCheckpoint::StackTransferred;
	return result;
}

}// namespace game::backend::ecology
