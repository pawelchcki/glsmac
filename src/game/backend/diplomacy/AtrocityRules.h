#pragma once

#include <algorithm>
#include <cstdint>

namespace game {
namespace backend {
namespace diplomacy {

inline constexpr uint32_t kDiplStatusWantRevenge = 0x20u;
inline constexpr uint32_t kDiplStatusAtrocityVictim = 0x40000u;
inline constexpr uint32_t kDiplStatusWantonAtrocityVictim = 0x80000u;
inline constexpr uint32_t kDiplAgendaAtrocity = 0x4u;
inline constexpr uint32_t kPlayerFlagRepeatAtrocityNotice = 0x1000000u;

enum class AtrocityEventKind : int {
	Ordinary = 0,
	Major = 1,
};

struct TwoPartyAtrocityInput {
	int actor = 1;
	int victim = 2;
	bool actor_human = false;
	AtrocityEventKind event = AtrocityEventKind::Ordinary;
	bool skip_initial_check = false;
	bool skip_species_check = false;
	int repeals = 0;
	int reinstatements = 0;
	int sunspots = 0;
	int difficulty = 0;
	uint32_t actor_status = 0;
	uint32_t victim_status = 0;
	uint32_t victim_agenda = 0;
	int atrocities = 0;
	int major_atrocities = 0;
	int blemishes = 0;
	int gifts = 0;
	int sanctions = 0;
};

struct TwoPartyAtrocityResult {
	int atrocities = 0;
	int major_atrocities = 0;
	int blemishes = 0;
	int sanctions = 0;
	uint32_t victim_status = 0;
	uint32_t victim_agenda = 0;
	uint32_t victim_player_flags = 0;
	int notice_turns_slot = -1;
	int reputation = 0;
};

inline int ComputeReputation( int blemishes, int gifts ) {
	return std::clamp( blemishes - gifts, 0, 99 );
}

inline TwoPartyAtrocityResult EvaluateTwoPartyAtrocity( const TwoPartyAtrocityInput& input ) {
	TwoPartyAtrocityResult result;
	result.atrocities = input.atrocities;
	result.major_atrocities = input.major_atrocities;
	result.blemishes = input.blemishes;
	result.sanctions = input.sanctions;
	result.victim_status = input.victim_status;
	result.victim_agenda = input.victim_agenda;
	result.victim_player_flags = 0u;
	result.notice_turns_slot = -1;

	const bool charter_in_force = input.repeals <= input.reinstatements;

	const auto apply_major = [ & ]() {
		result.victim_status |= kDiplStatusWantonAtrocityVictim
			| kDiplStatusAtrocityVictim
			| kDiplStatusWantRevenge;
		result.victim_agenda |= kDiplAgendaAtrocity;
		if ( !charter_in_force ) {
			return;
		}
		++result.major_atrocities;
		if ( ( input.actor_status & kDiplStatusWantonAtrocityVictim ) == 0u ) {
			result.blemishes = std::clamp( result.blemishes + 2, 6, 99 );
		}
	};

	if ( input.event == AtrocityEventKind::Major ) {
		apply_major();
	}
	else {
		result.victim_status |= kDiplStatusAtrocityVictim | kDiplStatusWantRevenge;
		result.victim_agenda |= kDiplAgendaAtrocity;

		if ( charter_in_force && input.sunspots == 0 && input.skip_species_check ) {
			if ( input.skip_initial_check || result.atrocities == 0 ) {
				++result.atrocities;
				if ( ( input.actor_status & kDiplStatusAtrocityVictim ) == 0u ) {
					++result.blemishes;
				}
			}

			const int escalation_limit = ( 8 - input.difficulty ) * 4;
			if ( result.atrocities > escalation_limit ) {
				apply_major();
			}
			else {
				const int sanction_turns = 10 * result.atrocities;
				result.sanctions += sanction_turns;
				result.notice_turns_slot = sanction_turns;
				if ( input.actor_human && result.atrocities >= 5
					 && ( input.victim_status & kDiplStatusAtrocityVictim ) == 0u ) {
					result.victim_player_flags |= kPlayerFlagRepeatAtrocityNotice;
				}
			}
		}
	}

	result.reputation = ComputeReputation( result.blemishes, input.gifts );
	return result;
}

}
}
}// namespace game::backend::diplomacy
