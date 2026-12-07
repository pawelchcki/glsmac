#pragma once

#include "game/backend/base/GarrisonPsychRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <span>
#include <vector>

namespace game::backend::base {

enum class SpecialistRole : int {
	Technician = 0,
	Doctor = 1,
	Librarian = 2,
	Engineer = 3,
	Empath = 4,
	Thinker = 5,
	Transcend = 6,
};

constexpr int kSpecialistRoleCount = 7;

constexpr int kTechFusionPower = 10;
constexpr int kTechPlanetaryNetworks = 32;
constexpr int kTechMindMachineInterface = 41;
constexpr int kTechCentauriMeditation = 47;
constexpr int kTechSecretsOfAlphaCentauri = 64;

struct SpecialistRoleDef {
	SpecialistRole role;
	int prereq_tech;
	int retire_tech;
	int economy;
	int psych;
	int labs;
};

inline constexpr std::array< SpecialistRoleDef, kSpecialistRoleCount > kStockSpecialistRoles = { {
	{ SpecialistRole::Technician, -1, kTechFusionPower, 3, 0, 0 },
	{ SpecialistRole::Doctor, -1, kTechCentauriMeditation, 0, 2, 0 },
	{ SpecialistRole::Librarian, kTechPlanetaryNetworks, kTechMindMachineInterface, 0, 0, 3 },
	{ SpecialistRole::Engineer, kTechFusionPower, -1, 3, 0, 2 },
	{ SpecialistRole::Empath, kTechCentauriMeditation, kTechSecretsOfAlphaCentauri, 2, 2, 0 },
	{ SpecialistRole::Thinker, kTechMindMachineInterface, kTechSecretsOfAlphaCentauri, 0, 1, 3 },
	{ SpecialistRole::Transcend, kTechSecretsOfAlphaCentauri, -1, 2, 2, 4 },
} };

struct SpecialistKnownTechs {
	bool fusion_power = false;
	bool planetary_networks = false;
	bool mind_machine_interface = false;
	bool centauri_meditation = false;
	bool secrets_of_alpha_centauri = false;

	bool HasTech( const int tech_id ) const {
		switch ( tech_id ) {
			case -1:
				return true;
			case kTechFusionPower:
				return fusion_power;
			case kTechPlanetaryNetworks:
				return planetary_networks;
			case kTechMindMachineInterface:
				return mind_machine_interface;
			case kTechCentauriMeditation:
				return centauri_meditation;
			case kTechSecretsOfAlphaCentauri:
				return secrets_of_alpha_centauri;
			default:
				return false;
		}
	}
};

struct SpecialistIncome {
	int economy = 0;
	int psych = 0;
	int labs = 0;
};

struct SpecialistEvaluationInput {
	SpecialistKnownTechs known_techs = {};
	int population = 1;
	int minimum_size = 5;
	std::span< const SpecialistRole > jobs = {};
	int overflow = 0;
	int difficulty = 3;
	int social_talent = 0;
	std::optional< int > edited_slot = std::nullopt;
};

struct SpecialistEvaluationResult {
	SpecialistRole best_job = SpecialistRole::Doctor;
	std::vector< SpecialistRole > offered_jobs = {};
	std::vector< SpecialistRole > assigned_jobs = {};
	SpecialistIncome specialist_income = {};
	std::array< CitizenMood, 5 > psych_rows = {};
	CitizenMood final_mood = {};
	bool qualifies_for_golden_age = false;
};

inline SpecialistRole SelectBestSpecialist(
	const SpecialistKnownTechs& known_techs,
	const int population,
	const int minimum_size ) {
	if ( population < minimum_size ) {
		return SpecialistRole::Doctor;
	}
	if ( known_techs.secrets_of_alpha_centauri ) {
		return SpecialistRole::Transcend;
	}
	if ( known_techs.centauri_meditation ) {
		return SpecialistRole::Empath;
	}
	return SpecialistRole::Doctor;
}

inline SpecialistRole UpgradeRetiredSpecialist(
	SpecialistRole role,
	const SpecialistKnownTechs& known_techs ) {
	for ( int guard = 0; guard < kSpecialistRoleCount; ++guard ) {
		const auto& def = kStockSpecialistRoles[ static_cast< size_t >( role ) ];
		if ( def.retire_tech < 0 || !known_techs.HasTech( def.retire_tech ) ) {
			return role;
		}
		bool upgraded = false;
		for ( const auto& candidate : kStockSpecialistRoles ) {
			if ( candidate.prereq_tech == def.retire_tech ) {
				role = candidate.role;
				upgraded = true;
				break;
			}
		}
		if ( !upgraded ) {
			return role;
		}
	}
	return role;
}

inline SpecialistEvaluationResult EvaluateBaseSpecialists( const SpecialistEvaluationInput& input ) {
	SpecialistEvaluationResult result;
	const bool meets_min_size = input.population >= input.minimum_size;

	result.best_job = SelectBestSpecialist( input.known_techs, input.population, input.minimum_size );

	std::optional< SpecialistRole > edited_role = std::nullopt;
	if ( input.edited_slot.has_value()
		 && *input.edited_slot >= 0
		 && static_cast< size_t >( *input.edited_slot ) < input.jobs.size() ) {
		edited_role = input.jobs[ static_cast< size_t >( *input.edited_slot ) ];
	}

	for ( const auto& def : kStockSpecialistRoles ) {
		if ( !input.known_techs.HasTech( def.prereq_tech ) ) {
			continue;
		}
		const bool retired = def.retire_tech >= 0 && input.known_techs.HasTech( def.retire_tech );
		if ( retired && ( !edited_role.has_value() || *edited_role != def.role ) ) {
			continue;
		}
		if ( !meets_min_size && def.psych < 2 ) {
			continue;
		}
		result.offered_jobs.push_back( def.role );
	}

	result.assigned_jobs.reserve( input.jobs.size() );
	for ( const SpecialistRole saved_role : input.jobs ) {
		const SpecialistRole resolved = UpgradeRetiredSpecialist( saved_role, input.known_techs );
		result.assigned_jobs.push_back( resolved );
		const auto& def = kStockSpecialistRoles[ static_cast< size_t >( resolved ) ];
		result.specialist_income.economy += def.economy;
		result.specialist_income.psych += def.psych;
		result.specialist_income.labs += def.labs;
	}

	if ( input.overflow > 0 ) {
		const auto& best_def = kStockSpecialistRoles[ static_cast< size_t >( result.best_job ) ];
		result.specialist_income.economy += input.overflow * best_def.economy;
		result.specialist_income.psych += input.overflow * best_def.psych;
		result.specialist_income.labs += input.overflow * best_def.labs;
	}

	const int total_specialists = static_cast< int >( input.jobs.size() ) + input.overflow;
	const int workers = std::max( 0, input.population - total_specialists );

	CitizenMood mood;
	mood.drones = std::max( 0, input.population - ( 6 - input.difficulty ) );
	if ( input.social_talent < 0 ) {
		mood.drones -= input.social_talent;
	}
	else if ( input.social_talent > 0 ) {
		mood.talents += input.social_talent;
	}
	detail::NormalizeCitizenMood( workers, mood );
	result.psych_rows[ 0 ] = mood;

	mood.talents += result.specialist_income.psych / 2;
	detail::NormalizeCitizenMood( workers, mood );
	result.psych_rows[ 1 ] = mood;
	result.psych_rows[ 2 ] = mood;
	result.psych_rows[ 3 ] = mood;
	result.psych_rows[ 4 ] = mood;
	result.final_mood = mood;

	result.qualifies_for_golden_age =
		input.population >= 3
		&& mood.drones == 0
		&& mood.talents >= ( input.population + 1 ) / 2;

	return result;
}

}// namespace game::backend::base
