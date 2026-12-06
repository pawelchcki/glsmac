#pragma once

#include "game/backend/council/VoteRules.h"
#include "game/backend/map/tile/Geometry.h"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace game {
namespace backend {
namespace rules {

enum class ProbeTargetBaseKind : int {
	Absent = 0,
	Ordinary = 1,
	CovertOps = 2,
};

struct ProbeSuccessInput {
	int target_faction = 1;
	int morale = 0;
	int difficulty = 0;
	int probe_rating = 0;
	ProbeTargetBaseKind base = ProbeTargetBaseKind::Absent;
	bool enhanced = false;
	bool hunter_seeker = false;
};

struct ProbeSuccessResult {
	int returned = 0;
	std::string dialog_odds;
	int parse_gender = 0;
	int parse_plural = 0;
};

inline ProbeSuccessResult EvaluateProbeSuccess( const ProbeSuccessInput& input ) {
	ProbeSuccessResult result;
	result.parse_gender = 0;
	result.parse_plural = 0;

	if ( input.difficulty < 0 ) {
		result.returned = -1;
		result.dialog_odds = "100%";
		return result;
	}

	const int effective_probe = input.probe_rating
		+ ( input.base == ProbeTargetBaseKind::CovertOps ? 2 : 0 );
	const int defense_bonus = std::clamp( -effective_probe, 0, 2 );
	const int effective_morale = std::max( 1, input.morale );

	int success_denom = effective_morale / 2 + 1 + defense_bonus;
	int survival_denom = effective_morale + defense_bonus;
	if ( input.enhanced && !input.hunter_seeker ) {
		success_denom *= 2;
		survival_denom *= 2;
	}

	int success_rate = 100 - ( 100 * input.difficulty ) / success_denom;
	const int survival_rate = 100 - ( 100 * ( input.difficulty + 1 ) ) / survival_denom;

	if ( input.hunter_seeker ) {
		success_rate /= 2;
	}
	result.dialog_odds = std::to_string( success_rate ) + "%";

	if ( input.hunter_seeker ) {
		success_rate /= 2;
	}
	if ( success_rate != survival_rate ) {
		result.dialog_odds += ", " + std::to_string( survival_rate ) + "%";
	}
	result.returned = success_rate;
	return result;
}

enum class MindControlHqLocation : int {
	Absent = 0,
	Target = 1,
	Near = 2,
	Far = 3,
	Seam = 4,
};

enum class MindControlGarrisonKind : int {
	Empty = 0,
	Combat = 1,
	EncryptedCombat = 2,
	EncryptedFormer = 3,
};

enum class MindControlBaseState : int {
	Normal = 0,
	Riots = 1,
	GoldenAge = 2,
};

enum class MindControlGrievance : int {
	None = 0,
	Revenge = 1,
	Atrocity = 2,
};

struct WorldBaseMindControlInput {
	int population = 1;
	int energy = 0;
	int prior_control = 0;
	int difficulty = 3;
	bool human_attacker = true;
	MindControlHqLocation hq = MindControlHqLocation::Absent;
	MindControlGarrisonKind garrison = MindControlGarrisonKind::Empty;
	bool has_creche = false;
	bool has_genejack = false;
	bool has_punishment = false;
	bool stapled = false;
	bool former_owner = false;
	MindControlBaseState state = MindControlBaseState::Normal;
	bool pact = false;
	MindControlGrievance grievance = MindControlGrievance::None;
};

inline int EvaluateWorldBaseMindControlCost( const WorldBaseMindControlInput& input ) {
	if ( input.hq == MindControlHqLocation::Target ) {
		return -1;
	}

	constexpr int kMapWidth = 32;
	constexpr int kBaseX = 2;
	constexpr int kBaseY = 2;

	int dist = 12;
	if ( input.hq != MindControlHqLocation::Absent ) {
		int hq_x = kBaseX;
		int hq_y = kBaseY;
		switch ( input.hq ) {
			case MindControlHqLocation::Near:
				hq_x = 3;
				hq_y = 3;
				break;
			case MindControlHqLocation::Far:
				hq_x = 18;
				hq_y = 8;
				break;
			case MindControlHqLocation::Seam:
				hq_x = 30;
				hq_y = 2;
				break;
			case MindControlHqLocation::Absent:
			case MindControlHqLocation::Target:
				break;
		}
		const int raw = map::tile::GetVectorDistance( kBaseX, kBaseY, hq_x, hq_y, kMapWidth, false );
		dist = std::max( 1, raw );
	}

	if ( input.has_genejack ) {
		dist *= 2;
	}
	if ( input.has_creche ) {
		dist /= 2;
	}
	if ( input.has_punishment ) {
		dist /= 2;
	}
	if ( input.stapled ) {
		dist /= 2;
	}

	const int64_t unit_cost = static_cast< int64_t >( 1200 + input.energy ) / ( dist + 4 );

	const int64_t combat_units = ( input.garrison == MindControlGarrisonKind::Combat
								   || input.garrison == MindControlGarrisonKind::EncryptedCombat )
		? 1
		: 0;
	const int64_t encrypted_units = ( input.garrison == MindControlGarrisonKind::EncryptedCombat
									  || input.garrison == MindControlGarrisonKind::EncryptedFormer )
		? 1
		: 0;

	const int64_t multiplier = static_cast< int64_t >( input.population )
		+ static_cast< int64_t >( input.prior_control / 4 )
		+ combat_units * ( 1 + encrypted_units );

	int64_t cost = unit_cost * multiplier;

	if ( !input.human_attacker && input.difficulty > 3 ) {
		cost = ( cost * 3 ) / input.difficulty;
	}
	if ( input.pact ) {
		cost *= 2;
	}
	if ( input.former_owner ) {
		cost /= 2;
	}
	if ( input.state == MindControlBaseState::Riots ) {
		cost /= 2;
	}
	else if ( input.state == MindControlBaseState::GoldenAge ) {
		cost *= 2;
	}
	if ( input.grievance == MindControlGrievance::Atrocity ) {
		cost *= 2;
	}
	else if ( input.grievance == MindControlGrievance::Revenge ) {
		cost = ( cost * 3 ) / 2;
	}

	return static_cast< int >( cost );
}

struct WorldCouncilVotesInput {
	int faction = 1;
	std::vector< council::CouncilBase > bases;
	int guild_base = -1;
	int immortality_base = -1;
	bool expansion = true;
	bool alien = false;
	int vote_bonus = -1;
};

inline int EvaluateWorldCouncilVotes( const WorldCouncilVotesInput& input ) {
	council::CouncilWorldInput world;
	world.bases = input.bases;
	world.empath_guild_base = input.guild_base;
	world.clinical_immortality_base = input.immortality_base;
	world.expansion = input.expansion;
	if ( input.faction >= 1 && input.faction <= 7 ) {
		const size_t idx = static_cast< size_t >( input.faction );
		world.is_alien[ idx ] = input.alien;
		if ( input.vote_bonus >= 0 ) {
			world.vote_multipliers[ idx ].push_back( input.vote_bonus );
		}
	}
	return council::ComputeFactionCouncilVotes( world, input.faction );
}

struct EndgameRatingInput {
	int faction_id = 1;
	int difficulty = 0;
	bool intense_rivalry = false;
	int score_points = 0;
};

inline int EvaluateEndgameRatingPercent( const EndgameRatingInput& input ) {
	constexpr std::array< int, 6 > kDifficultyScale = { 6, 7, 8, 10, 12, 15 };
	const int diff = std::clamp( input.difficulty, 0, 5 );
	const int64_t scale = static_cast< int64_t >( kDifficultyScale[ static_cast< size_t >( diff ) ] )
		+ ( input.intense_rivalry ? 1 : 0 );
	return static_cast< int >( ( static_cast< int64_t >( input.score_points ) * scale ) / 160 );
}

struct ScenarioObjectiveBase {
	int owner = 0;
	int population = 1;
	bool objective = false;
};

struct ScenarioObjectiveVehicle {
	int owner = 0;
	bool objective = false;
};

struct ScenarioObjectiveCountInput {
	int faction_id = 1;
	bool alive = true;
	int energy_credits = 0;
	bool all_bases = false;
	bool count_population = false;
	bool count_credits = false;
};

inline int EvaluateScenarioObjectiveCount(
	const ScenarioObjectiveCountInput& input,
	std::span< const ScenarioObjectiveBase > bases,
	std::span< const ScenarioObjectiveVehicle > vehicles ) {
	if ( !input.alive || input.faction_id < 1 || input.faction_id > 7 ) {
		return 0;
	}
	int count = 0;
	for ( const auto& base : bases ) {
		if ( base.owner == input.faction_id ) {
			if ( input.all_bases || base.objective ) {
				++count;
			}
			if ( input.count_population ) {
				count += base.population;
			}
		}
	}
	for ( const auto& vehicle : vehicles ) {
		if ( vehicle.owner == input.faction_id && vehicle.objective ) {
			++count;
		}
	}
	if ( input.count_credits ) {
		count += input.energy_credits;
	}
	return count;
}

}
}
}// namespace game::backend::rules
