#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <span>
#include <string>
#include <tuple>
#include <vector>

namespace game::backend::diplomacy {

inline constexpr uint32_t kTreatyBitPact = 0x00000001u;
inline constexpr uint32_t kTreatyBitTreaty = 0x00000002u;
inline constexpr uint32_t kTreatyBitTruce = 0x00000004u;
inline constexpr uint32_t kTreatyBitCommlink = 0x00000008u;
inline constexpr uint32_t kTreatyBitVendetta = 0x00000010u;
inline constexpr uint32_t kTreatyBitPeaceMask = kTreatyBitPact | kTreatyBitTreaty | kTreatyBitTruce;
inline constexpr uint32_t kTreatyBitInfiltrator = 0x00000020u;
inline constexpr uint32_t kTreatyBitRevenge = 0x00000040u;
inline constexpr uint32_t kTreatyBitWantToTalk = 0x00002000u;

inline constexpr uint32_t kTreatyOnPeaceClearMask = 0x00918050u;
inline constexpr uint32_t kTreatyOnVendettaClearMask = 0x05910C87u;
inline constexpr uint32_t kTreatyOnVendettaExtraSetMask = 0x80000108u;
inline constexpr uint32_t kTreatyOffPeaceClearMask = 0x01100000u;
inline constexpr uint32_t kTreatyOffVendettaClearMask = 0x00008040u;

struct BilateralEndpointState {
	uint32_t status = 0;
	uint32_t agenda = 0;
	int combat = 0;
	int spoke = -1;
	int reputation = 0;
};

enum class TreatyStepOperation : int {
	TreatyOn = 0,
	TreatyOff = 1,
	AgendaOn = 2,
	AgendaOff = 3,
	PledgeTruce = 4,
};

struct TreatyStep {
	TreatyStepOperation operation = TreatyStepOperation::TreatyOn;
	uint32_t mask = 0;
	bool reverse = false;
};

struct TreatySequenceInput {
	int first = 1;
	int second = 2;
	int current = 1;
	int turn = 0;
	int ambience = 0;
	std::array< BilateralEndpointState, 2 > initial = {};
	std::span< const TreatyStep > steps = {};
};

struct TreatySequenceCheckpoint {
	std::array< uint32_t, 2 > status = {};
	std::array< uint32_t, 2 > agenda = {};
	std::array< int, 2 > combat = {};
	std::array< int, 2 > spoke = {};
	std::array< int, 2 > reputation = {};
	int ambience = 0;
};

inline void ApplyTreatyOn(
	uint32_t& status_a,
	uint32_t& status_b,
	int& combat_a,
	int& combat_b,
	int& ambience,
	const bool involves_current,
	uint32_t mask ) {
	if ( ( mask & kTreatyBitPeaceMask ) != 0u ) {
		if ( ( mask & kTreatyBitPact ) != 0u ) {
			mask |= kTreatyBitTreaty;
		}
		if ( ( status_a & kTreatyBitVendetta ) != 0u && involves_current ) {
			ambience &= ~1;
		}
		status_a &= ~kTreatyOnPeaceClearMask;
		status_b &= ~kTreatyOnPeaceClearMask;
	}
	if ( ( mask & kTreatyBitVendetta ) != 0u ) {
		if ( ( status_a & kTreatyBitVendetta ) == 0u && involves_current ) {
			ambience |= 1;
		}
		if ( ( status_a & kTreatyBitPeaceMask ) != 0u ) {
			combat_a = 0;
			combat_b = 0;
		}
		status_a &= ~kTreatyOnVendettaClearMask;
		status_b &= ~kTreatyOnVendettaClearMask;
		mask |= kTreatyOnVendettaExtraSetMask;
	}
	status_a |= mask;
	status_b |= mask;
}

inline void ApplyTreatyOff(
	uint32_t& status_a,
	uint32_t& status_b,
	uint32_t& agenda_a,
	uint32_t& agenda_b,
	const uint32_t mask ) {
	status_a &= ~mask;
	status_b &= ~mask;
	if ( ( mask & kTreatyBitPeaceMask ) != 0u ) {
		status_a &= ~kTreatyOffPeaceClearMask;
		status_b &= ~kTreatyOffPeaceClearMask;
	}
	if ( ( mask & kTreatyBitVendetta ) != 0u ) {
		status_a &= ~kTreatyOffVendettaClearMask;
		status_b &= ~kTreatyOffVendettaClearMask;
	}
	if ( ( mask & kTreatyBitInfiltrator ) != 0u ) {
		agenda_a &= ~0x0C00u;
		agenda_b &= ~0x0C00u;
	}
}

inline std::vector< TreatySequenceCheckpoint > EvaluateTreatySequence( const TreatySequenceInput& input ) {
	std::array< uint32_t, 2 > status = { input.initial[ 0 ].status, input.initial[ 1 ].status };
	std::array< uint32_t, 2 > agenda = { input.initial[ 0 ].agenda, input.initial[ 1 ].agenda };
	std::array< int, 2 > combat = { input.initial[ 0 ].combat, input.initial[ 1 ].combat };
	std::array< int, 2 > spoke = { input.initial[ 0 ].spoke, input.initial[ 1 ].spoke };
	std::array< int, 2 > reputation = { input.initial[ 0 ].reputation, input.initial[ 1 ].reputation };
	int ambience = input.ambience;
	const bool involves_current = ( input.current == input.first ) || ( input.current == input.second );

	std::vector< TreatySequenceCheckpoint > checkpoints;
	checkpoints.reserve( input.steps.size() );
	for ( const auto& step : input.steps ) {
		const size_t ia = step.reverse ? 1u : 0u;
		const size_t ib = step.reverse ? 0u : 1u;
		switch ( step.operation ) {
			case TreatyStepOperation::TreatyOn:
				ApplyTreatyOn(
					status[ ia ], status[ ib ], combat[ ia ], combat[ ib ],
					ambience, involves_current, step.mask );
				break;
			case TreatyStepOperation::TreatyOff:
				ApplyTreatyOff( status[ ia ], status[ ib ], agenda[ ia ], agenda[ ib ], step.mask );
				break;
			case TreatyStepOperation::AgendaOn:
				if ( ( step.mask & 0x20u ) != 0u ) {
					agenda[ ia ] &= ~0x40u;
					agenda[ ib ] &= ~0x40u;
				}
				agenda[ ia ] |= step.mask;
				agenda[ ib ] |= step.mask;
				break;
			case TreatyStepOperation::AgendaOff:
				agenda[ ia ] &= ~step.mask;
				agenda[ ib ] &= ~step.mask;
				break;
			case TreatyStepOperation::PledgeTruce:
				ApplyTreatyOff( status[ ia ], status[ ib ], agenda[ ia ], agenda[ ib ], kTreatyBitVendetta );
				ApplyTreatyOn(
					status[ ia ], status[ ib ], combat[ ia ], combat[ ib ],
					ambience, involves_current, kTreatyBitTruce );
				status[ ia ] |= 0x200u;
				status[ ib ] |= 0x200u;
				spoke[ ia ] = input.turn;
				reputation[ ia ] += 1;
				reputation[ ib ] += 1;
				if ( involves_current ) {
					ambience &= ~1;
				}
				break;
		}
		checkpoints.push_back( TreatySequenceCheckpoint{
			.status = status,
			.agenda = agenda,
			.combat = combat,
			.spoke = spoke,
			.reputation = reputation,
			.ambience = ambience,
		} );
	}
	return checkpoints;
}

struct SurrenderEvaluationInput {
	int turn = 0;
	int bases = 0;
	std::array< int, 2 > might = {};
	std::array< int, 2 > military = {};
	int rival_rank = 0;
	uint32_t rival_status = 0;
	uint32_t rival_agenda = 0;
	int allies = 0;
};

struct SurrenderEvaluationResult {
	int can_surrender = 0;
	int friction = 0;
	int hostility = 0;
	int previous_hostility = 0;
	int rival_pacts = 0;
	int rival_pact_score = 0;
	int tribute_demand = 50;
};

inline SurrenderEvaluationResult EvaluateSurrenderEligibility( const SurrenderEvaluationInput& input ) {
	const bool pact_with_player = ( input.rival_status & kTreatyBitPact ) != 0u;
	const int rival_pacts = input.allies + ( pact_with_player ? 1 : 0 );
	const int rival_pact_score = 5 * input.allies + ( pact_with_player ? input.might[ 0 ] : 0 );

	int friction = 0;
	int hostility = 0;
	if ( ( input.rival_agenda & 0x8u ) != 0u ) {
		friction = 6;
		hostility = 1;
	}
	else if ( pact_with_player ) {
		friction = -5;
	}
	else if ( ( input.rival_status & kTreatyBitVendetta ) != 0u ) {
		friction = 5;
	}

	const int tribute_demand =
		( input.rival_rank <= 4
		  && ( input.rival_status & kTreatyBitVendetta ) != 0u
		  && ( input.rival_status & 0x40000u ) == 0u
		  && ( input.rival_agenda & 0x8u ) == 0u )
		? 0
		: 50;

	const bool can_surrender =
		input.turn > 100
		&& input.bases >= 5
		&& input.rival_rank < 6
		&& !pact_with_player
		&& input.allies < 2
		&& input.military[ 0 ] > input.military[ 1 ]
		&& input.might[ 0 ] >= 3 * input.might[ 1 ] + rival_pact_score;

	return SurrenderEvaluationResult{
		.can_surrender = can_surrender ? 1 : 0,
		.friction = friction,
		.hostility = hostility,
		.previous_hostility = 0,
		.rival_pacts = rival_pacts,
		.rival_pact_score = rival_pact_score,
		.tribute_demand = tribute_demand,
	};
}

struct InterventionChange {
	int from = 0;
	int to = 0;
	uint32_t status = 0;
	std::optional< int > combat = std::nullopt;
	std::optional< int > spoke = std::nullopt;
	std::optional< int > counter = std::nullopt;
};

struct InterventionDialog {
	std::string ally;
	std::string key;
};

struct PactInterventionInput {
	uint32_t alive = 0;
	uint32_t humans = 0;
	int defender = 1;
	int attacker = 2;
	int current = 1;
	std::array< uint32_t, 7 > to_attacker = {};
	std::array< uint32_t, 7 > to_defender = {};
};

struct PactInterventionResult {
	std::vector< InterventionChange > changes = {};
	std::vector< InterventionDialog > dialogs = {};
};

inline PactInterventionResult EvaluatePactIntervention( const PactInterventionInput& input ) {
	PactInterventionResult result;
	const bool def_human = ( input.humans & ( 1u << static_cast< unsigned >( input.defender ) ) ) != 0u;
	const bool att_human = ( input.humans & ( 1u << static_cast< unsigned >( input.attacker ) ) ) != 0u;

	for ( int ally = 1; ally <= 7; ++ally ) {
		if ( ally == input.defender || ally == input.attacker ) {
			continue;
		}
		const uint32_t bit = 1u << static_cast< unsigned >( ally );
		if ( ( input.alive & bit ) == 0u || ( input.humans & bit ) != 0u ) {
			continue;
		}
		const size_t idx = static_cast< size_t >( ally - 1 );
		if ( ( input.to_defender[ idx ] & kTreatyBitPact ) == 0u ) {
			continue;
		}
		const uint32_t sa = input.to_attacker[ idx ];
		if ( ( sa & ( kTreatyBitPact | kTreatyBitVendetta ) ) != 0u ) {
			continue;
		}

		if ( def_human || att_human ) {
			uint32_t s_ally = sa;
			uint32_t s_att = 0;
			int cb_ally = 1;
			int cb_att = 1;
			int unused_amb = 0;
			ApplyTreatyOn( s_ally, s_att, cb_ally, cb_att, unused_amb, false, kTreatyBitVendetta );
			s_ally |= kTreatyBitRevenge;

			InterventionChange ch_att{
				.from = input.attacker,
				.to = ally,
				.status = s_att,
			};
			InterventionChange ch_ally{
				.from = ally,
				.to = input.attacker,
				.status = s_ally,
				.counter = 50,
			};
			if ( cb_att == 0 ) {
				ch_att.combat = 0;
				ch_ally.combat = 0;
			}
			if ( att_human ) {
				ch_att.spoke = 137;
			}
			result.changes.push_back( ch_att );
			result.changes.push_back( ch_ally );
		}

		if ( input.current == input.defender ) {
			result.dialogs.push_back( InterventionDialog{
				.ally = "Faction" + std::to_string( ally ),
				.key = "AIDSUS",
			} );
		}
		else if ( input.current == input.attacker ) {
			result.dialogs.push_back( InterventionDialog{
				.ally = "Faction" + std::to_string( ally ),
				.key = "AIDSTHEM",
			} );
		}
	}

	std::sort(
		result.changes.begin(),
		result.changes.end(),
		[]( const InterventionChange& lhs, const InterventionChange& rhs ) {
			return std::tie( lhs.from, lhs.to ) < std::tie( rhs.from, rhs.to );
		} );
	return result;
}

enum class EscalationBranch : int {
	Continue = 0,
	ContinueAtSpokeCheck = 1,
	VendettaSet = 2,
};

struct EscalationInput {
	int hostility = 0;
	bool refused = false;
	int last_spoke = -1;
	uint32_t player_status = 0;
	uint32_t rival_status = 0;
};

struct EscalationResult {
	EscalationBranch branch = EscalationBranch::Continue;
	std::array< uint32_t, 2 > status = {};
	std::array< int, 2 > combat = { 3, 6 };
};

inline EscalationResult EvaluateRefusedDemandEscalation( const EscalationInput& input ) {
	EscalationResult result;
	result.status = { input.player_status, input.rival_status };
	result.combat = { 3, 6 };

	if ( input.hostility == 0 || !input.refused ) {
		result.branch = EscalationBranch::Continue;
		return result;
	}

	if ( ( input.player_status & ( kTreatyBitTreaty | kTreatyBitTruce ) ) == 0u ) {
		if ( ( input.rival_status & kTreatyBitVendetta ) != 0u ) {
			result.branch = EscalationBranch::Continue;
			return result;
		}
		if ( input.last_spoke <= 0 ) {
			result.branch = EscalationBranch::ContinueAtSpokeCheck;
			return result;
		}
		if ( ( input.rival_status & kTreatyBitWantToTalk ) != 0u ) {
			result.branch = EscalationBranch::Continue;
			return result;
		}
	}

	int unused_amb = 0;
	ApplyTreatyOn(
		result.status[ 1 ], result.status[ 0 ],
		result.combat[ 1 ], result.combat[ 0 ],
		unused_amb, false, kTreatyBitVendetta );
	result.branch = EscalationBranch::VendettaSet;
	return result;
}

struct UnmetCommlinkInput {
	int first = 1;
	int second = 2;
	bool alive = true;
};

struct UnmetCommlinkResult {
	int returned = 1;
	int selected_target_word = 0;
	std::string notice_key;
	int duration_ms = 5000;
};

inline UnmetCommlinkResult EvaluateUnmetCommlink( const UnmetCommlinkInput& input ) {
	return UnmetCommlinkResult{
		.returned = 1,
		.selected_target_word = 16 + input.second,
		.notice_key = input.alive ? "NOTMETYET" : "ERADICATED",
		.duration_ms = 5000,
	};
}

enum class ContactCheckpoint : int {
	LanguageRefusal = 0,
	CachedReturn = 1,
	InvitationDispatch = 2,
};

struct ContactInvitationInput {
	int first = 1;
	int second = 2;
	uint32_t alien_mask = 0;
	uint32_t social_psych_owners = 0;
	uint32_t progenitor_psych_owners = 0;
	bool caption_off = false;
	int initial_mode = 0;
	int button = 0;
};

struct ContactInvitationResult {
	ContactCheckpoint checkpoint = ContactCheckpoint::InvitationDispatch;
	std::vector< int > buttons_used = {};
	int caption_mode = 0;
	int caption_off = 0;
	int contact_target = 2;
	std::optional< int > return_value = std::nullopt;
};

inline ContactInvitationResult EvaluateContactInvitation( const ContactInvitationInput& input ) {
	const bool first_alien = ( input.alien_mask & ( 1u << static_cast< unsigned >( input.first ) ) ) != 0u;
	const bool second_alien = ( input.alien_mask & ( 1u << static_cast< unsigned >( input.second ) ) ) != 0u;
	if ( first_alien != second_alien ) {
		const unsigned alien_slot = static_cast< unsigned >( first_alien ? input.first : input.second );
		const unsigned human_slot = static_cast< unsigned >( first_alien ? input.second : input.first );
		const bool can_communicate =
			( ( input.social_psych_owners & ( 1u << alien_slot ) ) != 0u )
			|| ( ( input.progenitor_psych_owners & ( 1u << human_slot ) ) != 0u );
		if ( !can_communicate ) {
			return ContactInvitationResult{
				.checkpoint = ContactCheckpoint::LanguageRefusal,
				.buttons_used = {},
				.caption_mode = 0,
				.caption_off = input.caption_off ? 1 : 0,
				.contact_target = input.second,
				.return_value = 0,
			};
		}
	}

	if ( input.caption_off ) {
		return ContactInvitationResult{
			.checkpoint = ContactCheckpoint::CachedReturn,
			.buttons_used = {},
			.caption_mode = input.initial_mode,
			.caption_off = 1,
			.contact_target = input.second,
			.return_value = input.initial_mode,
		};
	}

	if ( input.initial_mode != 0 ) {
		return ContactInvitationResult{
			.checkpoint = ContactCheckpoint::InvitationDispatch,
			.buttons_used = {},
			.caption_mode = input.initial_mode,
			.caption_off = 1,
			.contact_target = input.second,
			.return_value = std::nullopt,
		};
	}

	return ContactInvitationResult{
		.checkpoint = ContactCheckpoint::InvitationDispatch,
		.buttons_used = { input.button },
		.caption_mode = ( input.button == 0 ) ? 1 : 0,
		.caption_off = 1,
		.contact_target = input.second,
		.return_value = std::nullopt,
	};
}

}// namespace game::backend::diplomacy
