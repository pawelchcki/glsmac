#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <span>

namespace game::backend::ai {

// ============================================================================
// Directed attack preference (`ai_strategy.wants_to_attack.v1`)
// ============================================================================

enum class DiplomacyRole : uint8_t {
	None = 0,
	Actor = 1,
	Target = 2,
	Third = 3,
};

struct AttackProfile {
	int base_count = 3;
	int fight = 0;
	int difficulty = 3;
	int major_atrocities = 0;
	int commerce_bonus = 0;
	int blemishes = 0;
	int morale_pending = 0;
	int rule_morale = 0;
	int best_weapon = 2;
	int best_armor = 2;
	int military_strength = 0;
	bool alien = false;
};

struct AttackRegionRecord {
	int region = 0;
	int actor_bases = 0;
	int target_bases = 0;
	int actor_combat = 0;
	int target_combat = 0;
	int actor_force = 0;
	int target_force = 0;
	int third_force = 0;
};

struct WantsToAttackInput {
	std::array< int, 3 > slots = { 1, 2, 3 };
	DiplomacyRole human = DiplomacyRole::None;
	DiplomacyRole leader = DiplomacyRole::None;
	bool support = false;
	int turn = 100;
	bool intense_rivalry = false;
	bool team_up = false;
	bool agenda = false;

	uint32_t link_actor_target = 0;
	uint32_t link_actor_third = 0;
	uint32_t link_target_third = 0;
	uint32_t link_third_target = 0;

	AttackProfile actor = {};
	AttackProfile target = {};
	AttackProfile third = {};

	int actor_hq_region = -1; // -1 if absent
	int target_hq_region = -1;// -1 if absent

	std::span< const AttackRegionRecord > regions = {};
};

inline bool IsGreatSatan(
	const DiplomacyRole role,
	const WantsToAttackInput& input,
	const AttackProfile& profile ) {
	if ( input.human != role || input.leader != role ) {
		return false;
	}
	if ( input.turn >= 275 ) {
		return false;
	}
	const int min_bases = ( input.turn >= 225 ) ? 6 : 5;
	if ( profile.base_count < min_bases ) {
		return false;
	}
	if ( input.intense_rivalry ) {
		return true;
	}
	return input.turn >= 100 && profile.difficulty >= 2;
}

inline bool EvaluateWantsToAttack( const WantsToAttackInput& input ) {
	constexpr uint32_t kDiploPact = 0x00000001u;
	constexpr uint32_t kDiploTreaty = 0x00000002u;
	constexpr uint32_t kDiploTruce = 0x00000008u;
	constexpr uint32_t kDiploVendetta = 0x00000010u;
	constexpr uint32_t kDiploWantRevenge = 0x00000020u;
	constexpr uint32_t kDiploAtrocityVictim = 0x00000040u;
	constexpr uint32_t kDiploVendettaRevenge = 0x00040000u;
	constexpr uint32_t kDiploSurrenderedPact = 0x02000001u;

	// Progenitor factions always want to attack each other.
	if ( input.actor.alien && input.target.alien ) {
		return true;
	}
	// Retribution against major atrocities when actor has clean record.
	if ( input.target.major_atrocities > 0 && input.actor.major_atrocities == 0 ) {
		return true;
	}
	// Direct revenge / atrocity victim flags override balance checks.
	if ( ( input.link_actor_target & ( kDiploWantRevenge | kDiploAtrocityVictim | kDiploVendettaRevenge ) ) != 0u ) {
		return true;
	}
	// Team-up-against-human focuses AI aggression exclusively on the human rival.
	if ( input.team_up && input.human != DiplomacyRole::Target ) {
		return false;
	}
	// Surrendered vassal will not attack its overlord's pact/treaty partner.
	if ( ( input.link_actor_third & kDiploSurrenderedPact ) == kDiploSurrenderedPact ) {
		if ( ( input.link_target_third & ( kDiploPact | kDiploTreaty ) ) != 0u ) {
			return false;
		}
		if ( input.human == DiplomacyRole::Third && ( input.link_third_target & ( kDiploPact | kDiploTreaty ) ) != 0u ) {
			return false;
		}
	}
	// Avoid attacking a rival currently at vendetta with the Great Satan.
	if ( ( input.link_target_third & kDiploVendetta ) != 0u && IsGreatSatan( DiplomacyRole::Third, input, input.third ) ) {
		return false;
	}
	// Avoid opening a second front against a weaker foe unless allied with current enemy.
	if ( ( input.link_actor_third & kDiploVendetta ) != 0u && ( input.link_target_third & kDiploPact ) == 0u ) {
		if ( input.third.military_strength > ( input.target.military_strength * 3 ) / 2 ) {
			return false;
		}
	}

	// Very small empires (< 2 bases) avoid launching wars; 2-base empires sharing
	// an HQ continent with the target commit immediately.
	if ( input.actor.base_count < 2 ) {
		return false;
	}
	if ( input.actor.base_count == 2 && ( input.actor_hq_region >= 0 || input.target_hq_region >= 0 ) ) {
		const int actor_land = ( input.actor_hq_region >= 1 && input.actor_hq_region <= 62 ) ? input.actor_hq_region : 0;
		const int target_land = ( input.target_hq_region >= 1 && input.target_hq_region <= 62 ) ? input.target_hq_region : 0;
		if ( actor_land == target_land ) {
			return true;
		}
	}

	// Pacifist AI (fight < 0) only initiates unprovoked attacks against the global leader.
	if ( input.actor.fight < 0 && input.leader != DiplomacyRole::Target ) {
		return false;
	}

	// Select primary land theater region (1..62): weight combined force, giving 4x
	// priority to the continent containing the actor's headquarters.
	const AttackRegionRecord* chosen = nullptr;
	int best_weight = -1;
	for ( const auto& rec : input.regions ) {
		if ( rec.region < 1 || rec.region > 62 ) {
			continue;
		}
		const int mult = ( rec.region == input.actor_hq_region ) ? 4 : 1;
		const int weight = mult * ( rec.actor_force + rec.target_force );
		if ( weight > best_weight ) {
			best_weight = weight;
			chosen = &rec;
		}
	}
	if ( chosen == nullptr ) {
		return false;
	}

	int actor_force = chosen->actor_force;
	const int target_force = chosen->target_force;
	if ( actor_force <= 0 ) {
		return false;
	}
	if ( input.support ) {
		actor_force += chosen->third_force / 4;
	}
	if ( actor_force < 4 ) {
		return false;
	}

	// High-commerce factions avoid unprovoked wars against unblemished peers with equal/better armor.
	if ( input.actor.commerce_bonus >= 10 && input.target.blemishes == 0 && input.actor.best_weapon <= input.target.best_armor ) {
		return false;
	}

	// Breaking an active Pact, Treaty, or Truce requires sufficient offensive reserve
	// beyond regional base garrisons (lower threshold when targeting the global leader).
	if ( ( input.link_actor_target & ( kDiploPact | kDiploTreaty | kDiploTruce ) ) != 0u ) {
		const int min_peace_break_force =
			2 * chosen->actor_bases + ( input.leader == DiplomacyRole::Target ? 2 : 4 );
		if ( actor_force < min_peace_break_force ) {
			return false;
		}
	}

	// Allied third-party presence (Pact or Treaty) contributes passive regional support
	// to the force balance when not already added via the explicit support argument.
	int effective_actor_force = actor_force;
	if ( !input.support && ( input.link_actor_third & ( kDiploPact | kDiploTreaty ) ) != 0u ) {
		effective_actor_force += chosen->third_force / 4;
	}

	const int actor_morale = std::clamp( input.actor.morale_pending, -4, 4 ) + input.actor.rule_morale;
	const int target_morale = std::clamp( input.target.morale_pending, -4, 4 ) + input.target.rule_morale;

	int eff_fight = input.actor.fight;
	if ( ( input.link_actor_target & kDiploVendetta ) != 0u ) {
		eff_fight += 1;
	}
	else if ( input.agenda && !input.intense_rivalry && ( input.link_actor_target & kDiploPact ) == 0u ) {
		eff_fight += 1;
	}

	const int64_t lhs = int64_t( effective_actor_force + 2 ) * 4 * int64_t( 16 + actor_morale );
	const int64_t rhs = int64_t( target_force ) * int64_t( 4 - eff_fight ) * int64_t( 16 + target_morale );
	return lhs >= rhs;
}

}// namespace game::backend::ai
