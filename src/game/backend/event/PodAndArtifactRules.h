#pragma once

#include "game/backend/ecology/NativeCaptureRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <span>

namespace game::backend::event {

inline constexpr uint32_t kPlayerFlagArtifactStudiedFirst = 0x10u;
inline constexpr uint32_t kPlayerFlagArtifactStudiedAgain = 0x4u;
inline constexpr uint32_t kBaseFlagArtifactLinked = 0x400u;

struct MonolithInterestInput {
	int weapon_rating = 0;
	int morale = 0;
	int social_morale = 0;
	int faction_morale = 0;
	bool morale_immunity = false;
	bool home_base = false;
	bool creche = false;
	bool brood_pit = false;
	bool riot = false;
	bool upgraded = false;
};

struct MonolithInterestResult {
	int effective_morale = 0;
	bool wants_monolith = false;
};

inline MonolithInterestResult EvaluateMonolithInterest( const MonolithInterestInput& input ) {
	int effective = 0;
	if ( input.weapon_rating == -1 ) {
		effective = std::clamp( input.morale, 0, 6 );
	}
	else {
		int sm = std::clamp( input.social_morale, -4, 4 );
		if ( sm <= -2 ) {
			sm += 1;
		}
		else if ( sm >= 2 ) {
			sm -= 1;
		}

		int mod = sm + ( input.faction_morale < 0 ? input.faction_morale : 0 );
		if ( input.home_base && input.creche && mod < 0 ) {
			mod /= 2;
		}
		if ( input.faction_morale > 0 ) {
			mod += input.faction_morale;
		}
		if ( input.morale_immunity ) {
			if ( mod < 0 ) {
				mod = 0;
			}
		}
		else if ( input.home_base && input.riot ) {
			mod = std::max( 0, mod - 1 );
		}
		effective = std::clamp( input.morale + mod, 0, 6 );
	}

	const bool wants = !input.upgraded
		&& input.weapon_rating != 0
		&& input.morale < 6
		&& effective < 6;
	return MonolithInterestResult{
		.effective_morale = effective,
		.wants_monolith = wants,
	};
}

struct PodBaseEntry {
	int owner = 1;
	bool linked = false;
};

enum class ArtifactPodRoute : int {
	Reroll = 0,
	SpawnCall = 1,
};

struct ArtifactPodFallbackInput {
	int owner = 1;
	bool ocean = false;
	bool no_artifacts = false;
	bool artifact_objective = false;
	int active_artifacts = 0;
	int pod_awards = 0;
	bool artifact_explorer = false;
	std::span< const PodBaseEntry > bases = {};
};

struct ArtifactPodFallbackResult {
	ArtifactPodRoute route = ArtifactPodRoute::Reroll;
	int pod_awards_after = 0;
	std::optional< std::array< int, 4 > > spawn_arguments = std::nullopt;
};

inline ArtifactPodFallbackResult EvaluateArtifactPodFallback( const ArtifactPodFallbackInput& input ) {
	int unlinked_owned = 0;
	for ( const auto& b : input.bases ) {
		if ( b.owner == input.owner && !b.linked ) {
			++unlinked_owned;
		}
	}

	bool eligible = false;
	if ( !input.ocean && !input.no_artifacts ) {
		eligible = input.artifact_objective || ( input.active_artifacts < unlinked_owned );
	}

	ArtifactPodFallbackResult result;
	result.pod_awards_after = input.pod_awards + ( eligible ? 1 : 0 );
	if ( eligible && !input.artifact_explorer ) {
		result.route = ArtifactPodRoute::SpawnCall;
		result.spawn_arguments = std::array< int, 4 >{ 7, input.owner, 4, 2 };
	}
	else {
		result.route = ArtifactPodRoute::Reroll;
	}
	return result;
}

enum class ArtifactBaseRoute : int {
	Continue = 0,
	StudyCall = 1,
	ConsumeCall = 2,
};

struct ArtifactBaseDecisionInput {
	int owner = 1;
	int base = 0;
	bool human = false;
	bool network_node = false;
	bool linked = false;
	int translator_base = -1;
	int production_id = 0;
	int minerals = 0;
	int unit_cost_rows = 10;
};

struct ArtifactBaseDecisionResult {
	ArtifactBaseRoute route = ArtifactBaseRoute::Continue;
	std::optional< int > call_vehicle = std::nullopt;
	int minerals = 0;
	int mineral_snapshot = 0;
	int previous_item = -1;
};

inline ArtifactBaseDecisionResult EvaluateArtifactBaseDecision( const ArtifactBaseDecisionInput& input ) {
	const bool can_study = ( input.network_node && !input.linked )
		|| ( input.translator_base == input.base );
	if ( can_study ) {
		return ArtifactBaseDecisionResult{
			.route = ArtifactBaseRoute::StudyCall,
			.call_vehicle = 0,
			.minerals = input.minerals,
			.mineral_snapshot = 0,
			.previous_item = -1,
		};
	}

	if ( !input.human && input.production_id <= -70 && input.minerals >= 100 ) {
		const int updated_minerals = input.minerals + 5 * input.unit_cost_rows;
		return ArtifactBaseDecisionResult{
			.route = ArtifactBaseRoute::ConsumeCall,
			.call_vehicle = 0,
			.minerals = updated_minerals,
			.mineral_snapshot = updated_minerals,
			.previous_item = input.production_id,
		};
	}

	return ArtifactBaseDecisionResult{
		.route = ArtifactBaseRoute::Continue,
		.call_vehicle = std::nullopt,
		.minerals = input.minerals,
		.mineral_snapshot = 0,
		.previous_item = -1,
	};
}

struct ArtifactStudyInput {
	int owner = 1;
	int base = -1;
	uint32_t enabled = 0;
	uint32_t ownership = 0;
	bool expansion = true;
	bool linked = false;
	uint32_t player_flags = 0;
	uint32_t seed = 0;
};

struct ArtifactStudyResult {
	std::optional< std::array< int, 4 > > award_arguments = std::nullopt;
	std::optional< uint32_t > base_flags = std::nullopt;
	uint32_t player_flags = 0;
	uint32_t seed_after = 0;
};

inline ArtifactStudyResult EvaluateArtifactStudy( const ArtifactStudyInput& input ) {
	ArtifactStudyResult result;
	result.seed_after = input.seed;
	result.player_flags = input.player_flags
		| ( ( input.player_flags & kPlayerFlagArtifactStudiedFirst ) == 0u
				? kPlayerFlagArtifactStudiedFirst
				: kPlayerFlagArtifactStudiedAgain );
	if ( input.base >= 0 ) {
		result.base_flags = kBaseFlagArtifactLinked;
	}

	struct TechNode {
		int id;
		int own_bit;
		int enable_bit;// -1 means always enabled
		int prereq_a_bit;
		int prereq_b_bit;
	};
	static constexpr std::array< TechNode, 6 > kGraph = { {
		{ 0, 0, -1, -1, -1 },
		{ 1, 1, -1, -1, -1 },
		{ 2, 2, 0, 0, -1 },
		{ 12, 3, 1, 0, 1 },
		{ 39, 4, 2, 2, 3 },
		{ 80, 5, 3, 1, -1 },
	} };

	const auto is_node_enabled = [ & ]( const int idx ) -> bool {
		const auto& n = kGraph[ static_cast< size_t >( idx ) ];
		if ( !input.expansion && n.id >= 77 ) {
			return false;
		}
		return n.enable_bit < 0
			|| ( input.enabled & ( 1u << static_cast< unsigned >( n.enable_bit ) ) ) != 0u;
	};
	const auto has_usable_prereq = [ & ]( const int idx ) -> bool {
		if ( idx < 0 ) {
			return true;
		}
		return is_node_enabled( idx )
			&& ( input.ownership & ( 1u << static_cast< unsigned >( kGraph[ static_cast< size_t >( idx ) ].own_bit ) ) ) != 0u;
	};

	int best_tech = -1;
	int best_score = -1;
	for ( int i = 0; i < static_cast< int >( kGraph.size() ); ++i ) {
		const auto& node = kGraph[ static_cast< size_t >( i ) ];
		if ( !is_node_enabled( i ) ) {
			continue;
		}
		if ( ( input.ownership & ( 1u << static_cast< unsigned >( node.own_bit ) ) ) != 0u ) {
			continue;
		}
		if ( !has_usable_prereq( node.prereq_a_bit ) || !has_usable_prereq( node.prereq_b_bit ) ) {
			continue;
		}

		const int score = ecology::StepMsvcCrtRand( result.seed_after ) % 8;
		if ( score > best_score ) {
			best_score = score;
			best_tech = node.id;
		}
	}

	if ( best_tech >= 0 ) {
		result.award_arguments = std::array< int, 4 >{ input.owner, best_tech, 0, 0 };
	}
	return result;
}

struct ArtifactTechLeapInput {
	std::array< int, 2 > prerequisites = { -1, -1 };
	uint32_t ancestor_owners = 0;
	bool reactor_unlock = false;
	bool weapon_unlock = false;
	int available_weapon = 0;
	int weapon_rating = 1;
	int faction_rank = 0;
};

inline bool EvaluateArtifactTechLeap( const ArtifactTechLeapInput& input ) {
	for ( const int prereq : input.prerequisites ) {
		if ( prereq == -2 ) {
			return false;
		}
		if ( prereq == 4 && ( input.ancestor_owners & 0x3u ) != 0x3u ) {
			return false;
		}
		if ( prereq == 5 && ( input.ancestor_owners & 0xCu ) != 0xCu ) {
			return false;
		}
	}
	if ( input.reactor_unlock ) {
		return false;
	}
	if ( input.weapon_unlock ) {
		if ( input.faction_rank >= 3 ) {
			return false;
		}
		const int best_available_slot = ( input.available_weapon == 23 ) ? 0 : input.available_weapon;
		if ( input.weapon_rating > best_available_slot + 2 ) {
			return false;
		}
	}
	return true;
}

}// namespace game::backend::event
