#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <span>
#include <string>

namespace game {
namespace backend {
namespace espionage {

enum class TelepathicMatrixHost : int {
	Absent = 0,
	Own = 1,
	Rival = 2,
};

enum class TargetBaseProfile : int {
	None = 0,
	Ordinary = 1,
	CovertOpsCenter = 2,
};

struct ProbeTechEntry {
	int id = 0;
	bool improves_probe = false;
	uint8_t owners = 0;
	std::array< int, 2 > prerequisites = { -1, -1 };
};

struct ProbeMoraleRatesInput {
	int actor = 1;
	int target = 2;
	int unit_morale = 0;
	int actor_probe = 0;
	int target_probe = 0;
	TelepathicMatrixHost telepathic_matrix = TelepathicMatrixHost::Absent;
	TargetBaseProfile target_base = TargetBaseProfile::None;
	bool algorithmic_enhancement = false;
	bool hunter_seeker = false;
	int risk = 0;
};

struct ProbeMoraleRatesResult {
	int effective_morale = 2;
	int rate_return = 0;
	std::string rate_text;
	int parse_gender = 0;
	int parse_plurality = 0;
};

inline bool IsProbeTechOwned( const ProbeTechEntry& tech, int faction ) {
	if ( faction < 1 || faction > 7 || tech.id < 0 || tech.id >= 88 ) {
		return false;
	}
	const bool enabled = tech.prerequisites[ 0 ] == -1
		|| ( tech.prerequisites[ 0 ] >= 0 && tech.prerequisites[ 1 ] != -2 );
	return enabled && ( ( tech.owners & static_cast< uint8_t >( 1u << faction ) ) != 0 );
}

inline int ComputeProbeEffectiveMorale(
	const ProbeMoraleRatesInput& input,
	std::span< const ProbeTechEntry > technologies ) {
	int improving_techs = 0;
	for ( const auto& tech : technologies ) {
		if ( tech.improves_probe && IsProbeTechOwned( tech, input.actor ) ) {
			++improving_techs;
		}
	}
	const int probe_bonus = std::clamp( input.actor_probe, 0, 3 );
	const int matrix_bonus = input.telepathic_matrix == TelepathicMatrixHost::Own ? 2 : 0;
	const int raw = input.unit_morale + probe_bonus + matrix_bonus + improving_techs;
	return std::clamp( raw, 2, 6 );
}

inline ProbeMoraleRatesResult ComputeProbeMoraleAndRates(
	const ProbeMoraleRatesInput& input,
	std::span< const ProbeTechEntry > technologies ) {
	ProbeMoraleRatesResult result;
	result.effective_morale = ComputeProbeEffectiveMorale( input, technologies );
	result.parse_gender = 0;
	result.parse_plurality = 0;

	if ( input.risk < 0 ) {
		result.rate_return = -1;
		result.rate_text = "100%";
		return result;
	}

	const int effective_target_probe = input.target_probe
		+ ( input.target_base == TargetBaseProfile::CovertOpsCenter ? 2 : 0 );
	const int defense_bonus = std::clamp( -effective_target_probe, 0, 2 );

	int success_denom = result.effective_morale / 2 + 1 + defense_bonus;
	int survival_denom = result.effective_morale + defense_bonus;
	if ( input.algorithmic_enhancement && !input.hunter_seeker ) {
		success_denom *= 2;
		survival_denom *= 2;
	}

	int success_rate = 100 - ( 100 * input.risk ) / success_denom;
	const int survival_rate = 100 - ( 100 * ( input.risk + 1 ) ) / survival_denom;

	if ( input.hunter_seeker ) {
		success_rate /= 2;
	}
	result.rate_text = std::to_string( success_rate ) + "%";

	if ( input.hunter_seeker ) {
		success_rate /= 2;
	}
	if ( success_rate != survival_rate ) {
		result.rate_text += ", " + std::to_string( survival_rate ) + "%";
	}
	result.rate_return = success_rate;
	return result;
}

}
}
}// namespace game::backend::espionage
