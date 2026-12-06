#pragma once

#include <optional>
#include <stdexcept>

namespace game::backend::combat {

// Strategic psi component valuation for `combat.strategic_psi.v1`.
// Evaluates the strategic weapon and armor scores of Psi Attack and Psi Defense
// components from cached enemy best ratings, the land psi combat ratio, the
// faction's PSI percentage modifier, and Dream Twister / Neural Amplifier
// project ownership.
struct StrategicPsiInput {
	int faction = 1;                            // 1..7
	int faction_psi_percent = 0;                // -100..100
	int enemy_best_weapon = 0;                  // 0..99
	int enemy_best_armor = 0;                   // 0..99
	int land_psi_offense = 3;                   // 1..8
	int land_psi_defense = 2;                   // 1..8
	std::optional< int > dream_twister_owner;   // nullopt or 1..7
	std::optional< int > neural_amplifier_owner;// nullopt or 1..7
};

struct StrategicPsiOutput {
	int weapon_score = 0;
	int armor_score = 0;
};

inline int ApplyStrategicPsiFactor(
	const int base_score,
	const int faction_psi_percent,
	const bool owns_amplifying_project ) {
	int value = base_score;
	if ( faction_psi_percent != 0 ) {
		value = value * ( 100 + faction_psi_percent ) / 100;
	}
	if ( owns_amplifying_project ) {
		value = value * 150 / 100;
	}
	return value;
}

inline StrategicPsiOutput EvaluateStrategicPsi( const StrategicPsiInput& input ) {
	if ( input.faction < 1 || input.faction > 7 || input.faction_psi_percent < -100 || input.faction_psi_percent > 100 || input.enemy_best_weapon < 0 || input.enemy_best_weapon > 99 || input.enemy_best_armor < 0 || input.enemy_best_armor > 99 || input.land_psi_offense < 1 || input.land_psi_offense > 8 || input.land_psi_defense < 1 || input.land_psi_defense > 8 ) {
		throw std::out_of_range( "Invalid strategic psi input" );
	}
	if ( input.dream_twister_owner && ( *input.dream_twister_owner < 1 || *input.dream_twister_owner > 7 ) ) {
		throw std::out_of_range( "Invalid Dream Twister owner" );
	}
	if ( input.neural_amplifier_owner && ( *input.neural_amplifier_owner < 1 || *input.neural_amplifier_owner > 7 ) ) {
		throw std::out_of_range( "Invalid Neural Amplifier owner" );
	}

	const int weapon_base = input.enemy_best_armor * input.land_psi_offense / input.land_psi_defense;
	const int armor_base = input.enemy_best_weapon * input.land_psi_defense / input.land_psi_offense;

	const bool owns_dream_twister = input.dream_twister_owner.has_value() && *input.dream_twister_owner == input.faction;
	const bool owns_neural_amplifier = input.neural_amplifier_owner.has_value() && *input.neural_amplifier_owner == input.faction;

	return StrategicPsiOutput{
		.weapon_score = ApplyStrategicPsiFactor( weapon_base, input.faction_psi_percent, owns_dream_twister ),
		.armor_score = ApplyStrategicPsiFactor( armor_base, input.faction_psi_percent, owns_neural_amplifier ),
	};
}

}// namespace game::backend::combat
