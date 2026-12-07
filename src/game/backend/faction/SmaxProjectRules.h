#pragma once

#include "game/backend/base/EnergyAllocationRules.h"

#include <algorithm>

namespace game::backend::faction {

// ============================================================================
// Secret Project energy accounts and facility redundancy
// (`smax.project_energy_and_redundancy.v1`)
// ============================================================================

enum class ProjectHostState : int {
	Unbuilt = 0,
	Destroyed = 1,
	Local = 2,
	SameOwner = 3,
	Foreign = 4,
};

struct SmaxProjectEnergyInput {
	int owner = 1;
	int intake = 0;
	int psych_tenths = 0;
	int labs_tenths = 0;
	int mineral_surplus = 0;
	bool current_stockpile = false;
	bool previous_stockpile = false;

	bool has_energy_bank = false;
	bool has_network_node = false;
	bool has_biology_lab = false;
	bool has_fusion_lab = false;
	bool has_research_hospital = false;

	ProjectHostState planetary_energy_grid = ProjectHostState::Unbuilt;
	ProjectHostState cloudbase_academy = ProjectHostState::Unbuilt;
	ProjectHostState space_elevator = ProjectHostState::Unbuilt;
	ProjectHostState supercollider = ProjectHostState::Unbuilt;
	ProjectHostState theory_of_everything = ProjectHostState::Unbuilt;
};

struct SmaxProjectEnergyResult {
	base::EnergyTriplet allocation = {};
	base::EnergyTriplet after_projects = {};
	base::EnergyTriplet before_stockpile = {};
	base::EnergyTriplet before_mood = {};
	bool energy_bank_redundant = false;
	bool aerospace_complex_redundant = false;
};

inline bool IsProjectOwnedByFaction( const ProjectHostState state ) {
	return state == ProjectHostState::Local || state == ProjectHostState::SameOwner;
}

inline SmaxProjectEnergyResult EvaluateSmaxProjectEnergy( const SmaxProjectEnergyInput& input ) {
	SmaxProjectEnergyResult result{};

	result.allocation = base::ComputeRawEnergySplit(
		input.intake,
		input.psych_tenths,
		input.labs_tenths );

	const bool owns_energy_grid = IsProjectOwnedByFaction( input.planetary_energy_grid );
	const bool owns_cloudbase = IsProjectOwnedByFaction( input.cloudbase_academy );

	base::EnergyFacilities facs{};
	facs.energy_bank = input.has_energy_bank || owns_energy_grid;
	facs.network_node = input.has_network_node;
	facs.biology_lab = input.has_biology_lab;
	facs.fusion_lab = input.has_fusion_lab;
	facs.research_hospital = input.has_research_hospital;

	result.after_projects = base::ApplyEnergyFacilities( result.allocation, facs );
	if ( input.space_elevator == ProjectHostState::Local ) {
		result.after_projects.economy *= 2;
	}
	if ( input.supercollider == ProjectHostState::Local ) {
		result.after_projects.labs *= 2;
	}
	if ( input.theory_of_everything == ProjectHostState::Local ) {
		result.after_projects.labs *= 2;
	}

	result.before_stockpile = base::ApplySliderImbalancePenalty(
		result.after_projects,
		0,// Active faction EFFIC is 0 in this contract.
		input.psych_tenths,
		input.labs_tenths );

	result.before_mood = result.before_stockpile;
	if ( input.current_stockpile && input.previous_stockpile && input.mineral_surplus > 0 ) {
		int stockpile_energy = ( input.mineral_surplus + 1 ) / 2;
		if ( owns_energy_grid ) {
			stockpile_energy = ( stockpile_energy * 5 + 3 ) / 4;
		}
		result.before_mood.economy += stockpile_energy;
	}

	result.energy_bank_redundant = owns_energy_grid;
	result.aerospace_complex_redundant = owns_cloudbase;
	return result;
}

}// namespace game::backend::faction
