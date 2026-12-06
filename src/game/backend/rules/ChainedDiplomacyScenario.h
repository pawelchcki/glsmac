#pragma once

#include "game/backend/council/VoteRules.h"
#include "game/backend/diplomacy/AtrocityRules.h"
#include "game/backend/diplomacy/FrictionRules.h"
#include "game/backend/espionage/MindControlPricing.h"
#include "game/backend/espionage/ProbeMorale.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace game::backend::rules {

enum class DiplomacyTreatyAction : int {
	RemoveTreaty = 0,
	AddTreaty = 1,
	AddPact = 2,
};

struct ChainedDiplomacyInput {
	DiplomacyTreatyAction treaty = DiplomacyTreatyAction::RemoveTreaty;
	diplomacy::AtrocityEventKind event = diplomacy::AtrocityEventKind::Ordinary;
	int prior_atrocities = 19;
	int charter_repeals = 0;
	int friction_delta = -11;
	int proposal = 2;
	int target_population = 4;
	bool probe_tech = false;
};

struct ChainedDiplomacyCouncilEntry {
	int faction = 1;
	int votes = 0;
	int eligible = 0;
	int governor_score = 0;
};

struct ChainedDiplomacyResult {
	// 1. opening_quote
	int opening_quote_credits = 0;

	// 2. treaty
	int treaty_ambience = 0;
	std::array< uint32_t, 2 > treaty_status = { 0u, 0u };
	std::array< uint32_t, 2 > treaty_agenda = { 0u, 0u };
	std::array< int, 2 > treaty_combat = { 0, 0 };
	std::array< int, 2 > treaty_spoke = { 0, 0 };

	// 3. treaty_quote
	int treaty_quote_credits = 0;

	// 4. atrocity
	int atrocities = 0;
	int major_atrocities = 0;
	int blemishes = 0;
	int sanctions = 0;
	int notice_turns = -1;
	uint32_t victim_flags = 0u;
	std::array< uint32_t, 2 > atrocity_status = { 0u, 0u };
	std::array< uint32_t, 2 > atrocity_agenda = { 0u, 0u };
	std::array< int, 2 > atrocity_combat = { 0, 0 };
	std::array< int, 2 > atrocity_spoke = { 0, 0 };
	std::array< uint32_t, 7 > status_to_actor = {};
	std::array< uint32_t, 7 > status_from_actor = {};
	std::array< uint32_t, 7 > agenda_to_actor = {};
	std::vector< std::string > notices;

	// 5-8. friction, mood, patience (owner 2), patience (owner 1)
	int friction_stored = 0;
	int friction_cached = 0;
	int mood = 0;
	int patience_victim = 0;
	int patience_actor = 0;

	// 9-29. council queries for factions 1..7
	std::array< ChainedDiplomacyCouncilEntry, 7 > council = {};

	// 30. proposal
	std::vector< int > listed_proposals;
	std::string proposal_decision;

	// 31. probe_morale
	int probe_stored_morale = 2;
	int probe_effective_morale = 2;

	// 32. mind_control
	int final_quote_credits = 0;
	std::array< uint32_t, 2 > final_status = { 0u, 0u };
	std::array< uint32_t, 2 > final_agenda = { 0u, 0u };
	std::array< int, 2 > final_combat = { 0, 0 };
	std::array< int, 2 > final_spoke = { 0, 0 };
};

namespace detail {

// Third-party diplomatic response bits set when a major atrocity is enforced under the U.N. Charter:
// permanent hostility (0x80000000), hate/vendetta reaction (0x100), vendetta (0x10), commlink (0x8),
// plus third-party outrage (0x40) on the third party's directed status toward the actor.
constexpr uint32_t kDiplStatusThirdPartyMajorFromActor = 0x80000118u;
constexpr uint32_t kDiplStatusThirdPartyMajorToActor = 0x80000158u;

inline espionage::BuyerRelation BuyerRelationFromStatus( const uint32_t actor_to_victim_status ) {
	const bool has_pact = ( actor_to_victim_status & diplomacy::kDiplStatusPact ) != 0u;
	const bool has_treaty = ( actor_to_victim_status & diplomacy::kDiplStatusTreaty ) != 0u;
	if ( has_pact && has_treaty ) return espionage::BuyerRelation::PactAndTreaty;
	if ( has_pact ) return espionage::BuyerRelation::Pact;
	if ( has_treaty ) return espionage::BuyerRelation::Treaty;
	return espionage::BuyerRelation::None;
}

inline espionage::TargetGrievance TargetGrievanceFromStatus( const uint32_t victim_to_actor_status ) {
	const bool atrocity = ( victim_to_actor_status & diplomacy::kDiplStatusAtrocityVictim ) != 0u;
	const bool revenge = ( victim_to_actor_status & diplomacy::kDiplStatusWantRevenge ) != 0u;
	if ( atrocity && revenge ) return espionage::TargetGrievance::Both;
	if ( atrocity ) return espionage::TargetGrievance::Atrocity;
	if ( revenge ) return espionage::TargetGrievance::Revenge;
	return espionage::TargetGrievance::None;
}

inline int QuoteTargetBase(
	const int target_population,
	const uint32_t actor_to_victim_status,
	const uint32_t victim_to_actor_status ) {
	espionage::MindControlPricingInput req;
	req.map_width = 64;
	req.flat_map = false;
	req.base_x = 2;
	req.base_y = 0;
	req.population = target_population;
	req.state = espionage::BaseMoodState::Normal;
	req.relations = BuyerRelationFromStatus( actor_to_victim_status );
	req.grievance = TargetGrievanceFromStatus( victim_to_actor_status );
	req.humans = espionage::HumanParticipation::Target;
	req.target_difficulty = 3;
	req.target_credits = 500;
	req.target_market_cost = 180;
	return espionage::ComputeBaseMindControlPrice( req, {}, false );
}

inline int ComputeGovernorPreference(
	const int voter,
	const int candidate,
	const bool candidate_eligible,
	const uint32_t voter_to_candidate_status ) {
	if ( !candidate_eligible ) {
		return -9;
	}
	if ( voter == candidate ) {
		return 13;
	}
	int score = -2;
	if ( ( voter_to_candidate_status & diplomacy::kDiplStatusPact ) != 0u ) {
		score += 2;
	}
	return score;
}

}// namespace detail

inline ChainedDiplomacyResult RunChainedDiplomacyScenario( const ChainedDiplomacyInput& input ) {
	if ( input.prior_atrocities < 0 || input.prior_atrocities > 100 ) {
		throw std::invalid_argument( "Chained diplomacy prior_atrocities out of range" );
	}
	if ( input.charter_repeals < 0 || input.charter_repeals > 10 ) {
		throw std::invalid_argument( "Chained diplomacy charter_repeals out of range" );
	}
	if ( input.target_population < 1 || input.target_population > 127 ) {
		throw std::invalid_argument( "Chained diplomacy target_population out of range" );
	}
	if ( input.proposal < 0 || input.proposal > 9 ) {
		throw std::invalid_argument( "Chained diplomacy proposal out of range" );
	}

	constexpr int kActor = 1;
	constexpr int kVictim = 2;

	// Persistent 7-faction diplomatic state (1-indexed slots 1..7).
	std::array< std::array< uint32_t, 8 >, 8 > status = {};
	std::array< std::array< uint32_t, 8 >, 8 > agenda = {};
	std::array< int, 2 > combat_counters = { 0, 0 };
	std::array< int, 2 > spoke_turns = { 0, 0 };

	// Initial bilateral state: commlink + treaty in both directions.
	status[ kActor ][ kVictim ] = diplomacy::kDiplStatusCommlink | diplomacy::kDiplStatusTreaty;
	status[ kVictim ][ kActor ] = diplomacy::kDiplStatusCommlink | diplomacy::kDiplStatusTreaty;

	ChainedDiplomacyResult out;

	// 1. opening_quote
	out.opening_quote_credits = detail::QuoteTargetBase(
		input.target_population, status[ kActor ][ kVictim ], status[ kVictim ][ kActor ] );

	// 2. treaty transition (actor 1 -> victim 2)
	switch ( input.treaty ) {
		case DiplomacyTreatyAction::RemoveTreaty:
			status[ kActor ][ kVictim ] &= ~diplomacy::kDiplStatusTreaty;
			status[ kVictim ][ kActor ] &= ~diplomacy::kDiplStatusTreaty;
			break;
		case DiplomacyTreatyAction::AddTreaty:
			status[ kActor ][ kVictim ] |= diplomacy::kDiplStatusTreaty;
			status[ kVictim ][ kActor ] |= diplomacy::kDiplStatusTreaty;
			break;
		case DiplomacyTreatyAction::AddPact:
			status[ kActor ][ kVictim ] |= diplomacy::kDiplStatusPact;
			status[ kVictim ][ kActor ] |= diplomacy::kDiplStatusPact;
			break;
	}
	out.treaty_ambience = 0;
	out.treaty_status = { status[ kActor ][ kVictim ], status[ kVictim ][ kActor ] };
	out.treaty_agenda = { agenda[ kActor ][ kVictim ], agenda[ kVictim ][ kActor ] };
	out.treaty_combat = combat_counters;
	out.treaty_spoke = spoke_turns;

	// 3. treaty_quote
	out.treaty_quote_credits = detail::QuoteTargetBase(
		input.target_population, status[ kActor ][ kVictim ], status[ kVictim ][ kActor ] );

	// 4. atrocity (forced ordinary or direct major)
	diplomacy::TwoPartyAtrocityInput atr_req;
	atr_req.actor = kActor;
	atr_req.victim = kVictim;
	atr_req.actor_human = false;
	atr_req.event = input.event;
	atr_req.skip_initial_check = true;
	atr_req.skip_species_check = true;
	atr_req.repeals = input.charter_repeals;
	atr_req.reinstatements = 0;
	atr_req.sunspots = 0;
	atr_req.difficulty = 3;
	atr_req.actor_status = status[ kActor ][ kVictim ];
	atr_req.victim_status = status[ kVictim ][ kActor ];
	atr_req.victim_agenda = agenda[ kVictim ][ kActor ];
	atr_req.atrocities = input.prior_atrocities;
	atr_req.major_atrocities = 0;
	atr_req.blemishes = 0;
	atr_req.gifts = 0;
	atr_req.sanctions = 31;

	const diplomacy::TwoPartyAtrocityResult atr_res = diplomacy::EvaluateTwoPartyAtrocity( atr_req );
	status[ kVictim ][ kActor ] = atr_res.victim_status;
	agenda[ kVictim ][ kActor ] = atr_res.victim_agenda;

	// Major atrocity under active U.N. Charter triggers global vendetta and notices for factions 3..7.
	if ( atr_res.major_atrocities > 0 ) {
		for ( int f = 3; f <= 7; ++f ) {
			status[ static_cast< size_t >( f ) ][ kActor ] |= detail::kDiplStatusThirdPartyMajorToActor;
			status[ kActor ][ static_cast< size_t >( f ) ] |= detail::kDiplStatusThirdPartyMajorFromActor;
			out.notices.emplace_back( "MAJORATROCITY1" );
		}
	}

	out.atrocities = atr_res.atrocities;
	out.major_atrocities = atr_res.major_atrocities;
	out.blemishes = atr_res.blemishes;
	out.sanctions = atr_res.sanctions;
	out.notice_turns = atr_res.notice_turns_slot;
	out.victim_flags = atr_res.victim_player_flags;
	out.atrocity_status = { status[ kActor ][ kVictim ], status[ kVictim ][ kActor ] };
	out.atrocity_agenda = { agenda[ kActor ][ kVictim ], agenda[ kVictim ][ kActor ] };
	out.atrocity_combat = combat_counters;
	out.atrocity_spoke = spoke_turns;
	for ( int f = 1; f <= 7; ++f ) {
		out.status_to_actor[ static_cast< size_t >( f - 1 ) ] = status[ static_cast< size_t >( f ) ][ kActor ];
		out.status_from_actor[ static_cast< size_t >( f - 1 ) ] = status[ kActor ][ static_cast< size_t >( f ) ];
		out.agenda_to_actor[ static_cast< size_t >( f - 1 ) ] = agenda[ static_cast< size_t >( f ) ][ kActor ];
	}

	// 5-8. friction, mood, patience (victim=2 then actor=1)
	diplomacy::FrictionSequenceInput fr_req;
	fr_req.owner = kVictim;
	fr_req.partner = kActor;
	fr_req.cache_owner = kVictim;
	fr_req.cache_partner = kActor;
	fr_req.friction = 8;
	fr_req.cached = 8;
	fr_req.status = status[ kVictim ][ kActor ];
	fr_req.reverse_status = status[ kActor ][ kVictim ];
	const std::array< int, 1 > deltas = { input.friction_delta };
	const auto fr_steps = diplomacy::EvaluateFrictionSequence( fr_req, deltas );
	out.friction_stored = fr_steps[ 0 ].friction;
	out.friction_cached = fr_steps[ 0 ].cached;
	out.mood = fr_steps[ 0 ].mood;
	out.patience_victim = fr_steps[ 0 ].patience;
	out.patience_actor = fr_steps[ 0 ].reverse_patience;

	// 9-29. Planetary Council vote weights, eligibility, and governor preferences for factions 1..7.
	council::CouncilWorldInput world;
	world.expansion = true;
	world.is_alien[ kActor ] = true;
	const std::array< int, 7 > pops = { 7, input.target_population, 5, 6, 3, 4, 1 };
	for ( int f = 1; f <= 7; ++f ) {
		world.is_living[ static_cast< size_t >( f ) ] = true;
		world.bases.push_back( council::CouncilBase{ f, pops[ static_cast< size_t >( f - 1 ) ] } );
	}
	const auto standings = council::EvaluateCouncilStandings( world );
	const bool victim_eligible = standings[ kVictim - 1 ].eligible;

	for ( int f = 1; f <= 7; ++f ) {
		const auto& st = standings[ static_cast< size_t >( f - 1 ) ];
		out.council[ static_cast< size_t >( f - 1 ) ] = ChainedDiplomacyCouncilEntry{
			.faction = f,
			.votes = st.votes,
			.eligible = st.eligible ? 1 : 0,
			.governor_score = detail::ComputeGovernorPreference(
				f, kVictim, victim_eligible, status[ static_cast< size_t >( f ) ][ kVictim ] ),
		};
	}

	// 30. Planetary Council human proposal menu & selection decision.
	const bool charter_in_force = input.charter_repeals == 0;
	out.listed_proposals.push_back( 0 );// Elect Planetary Governor
	if ( victim_eligible ) {
		out.listed_proposals.push_back( 1 );// Unite Behind Me as Supreme Leader
	}
	out.listed_proposals.push_back( 2 );                       // Salvage Unity Fusion Core
	out.listed_proposals.push_back( 3 );                       // Global Trade Pact
	out.listed_proposals.push_back( 5 );                       // Launch Solar Shade
	out.listed_proposals.push_back( 7 );                       // Melt Polar Caps
	out.listed_proposals.push_back( charter_in_force ? 8 : 9 );// Repeal / Reinstate U.N. Charter

	const bool available = std::find(
							   out.listed_proposals.begin(), out.listed_proposals.end(), input.proposal )
		!= out.listed_proposals.end();
	out.proposal_decision = available ? "may_proceed" : "no_selection";

	// 31. Probe effective morale for actor 1 (stored morale 2, social PROBE +1, optional improve-probe tech).
	espionage::ProbeMoraleRatesInput pm_req;
	pm_req.actor = kActor;
	pm_req.target = kVictim;
	pm_req.unit_morale = 2;
	pm_req.actor_probe = 1;
	const std::array< espionage::ProbeTechEntry, 1 > probe_techs = { {
		espionage::ProbeTechEntry{
			.id = 0,
			.improves_probe = true,
			.owners = static_cast< uint8_t >( input.probe_tech ? ( 1u << kActor ) : 0u ),
			.prerequisites = { -1, -1 },
		},
	} };
	out.probe_stored_morale = 2;
	out.probe_effective_morale = espionage::ComputeProbeEffectiveMorale( pm_req, probe_techs );

	// 32. Final mind-control quote with surviving diplomatic relations.
	out.final_quote_credits = detail::QuoteTargetBase(
		input.target_population, status[ kActor ][ kVictim ], status[ kVictim ][ kActor ] );
	out.final_status = { status[ kActor ][ kVictim ], status[ kVictim ][ kActor ] };
	out.final_agenda = { agenda[ kActor ][ kVictim ], agenda[ kVictim ][ kActor ] };
	out.final_combat = combat_counters;
	out.final_spoke = spoke_turns;

	return out;
}

}// namespace game::backend::rules
