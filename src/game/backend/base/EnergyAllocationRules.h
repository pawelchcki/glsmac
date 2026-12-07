#pragma once

#include "game/backend/map/tile/Geometry.h"

#include <algorithm>
#include <cstdint>
#include <cstdlib>

namespace game::backend::base {

struct EnergyFacilities {
	bool childrens_creche = false;
	bool energy_bank = false;
	bool network_node = false;
	bool biology_lab = false;
	bool hologram_theatre = false;
	bool tree_farm = false;
	bool hybrid_forest = false;
	bool fusion_lab = false;
	bool quantum_lab = false;
	bool research_hospital = false;
	bool nanohospital = false;
};

struct EnergyTriplet {
	int economy = 0;
	int psych = 0;
	int labs = 0;
};

struct BaseEnergyInput {
	int map_width = 64;
	bool flat = false;
	int base_x = 0;
	int base_y = 0;
	bool has_hq = true;
	int hq_x = 0;
	int hq_y = 0;
	int faction_id = 1;
	int efficiency = 0;
	int intake = 0;
	int convoy_in = 0;
	int convoy_out = 0;
	int psych_tenths = 0;
	int labs_tenths = 0;
	EnergyFacilities facilities = {};
};

struct BaseEnergyResult {
	int intake = 0;
	int consumption = 0;
	int inefficiency = 0;
	int surplus = 0;
	EnergyTriplet allocation = {};
	EnergyTriplet with_facilities = {};
	EnergyTriplet final_output = {};
};

inline int ComputeEnergyInefficiency(
	const int available_energy,
	const int hq_distance,
	const int efficiency,
	const bool has_childrens_creche ) {
	if ( available_energy <= 0 || hq_distance <= 0 ) {
		return 0;
	}
	const int effective_eff = efficiency + ( has_childrens_creche ? 2 : 0 );
	if ( effective_eff <= -4 ) {
		return available_energy;
	}
	const int64_t denom = static_cast< int64_t >( 4 + effective_eff ) * 8;
	const int64_t loss = ( static_cast< int64_t >( available_energy ) * hq_distance ) / denom;
	return static_cast< int >( std::min< int64_t >( available_energy, loss ) );
}

inline EnergyTriplet ComputeRawEnergySplit(
	const int surplus,
	const int psych_tenths,
	const int labs_tenths ) {
	const int clamped = std::clamp( surplus, 0, 9999 );
	const int econ_tenths = 10 - psych_tenths - labs_tenths;
	EnergyTriplet result;
	result.economy = ( clamped * econ_tenths + 4 ) / 10;
	result.psych = ( clamped * psych_tenths + 4 ) / 10;
	result.labs = clamped - result.economy - result.psych;
	return result;
}

inline EnergyTriplet ApplyEnergyFacilities(
	const EnergyTriplet& allocation,
	const EnergyFacilities& f ) {
	const int econ_halves = 2
		+ static_cast< int >( f.energy_bank )
		+ static_cast< int >( f.tree_farm )
		+ static_cast< int >( f.hybrid_forest )
		+ static_cast< int >( f.fusion_lab )
		+ static_cast< int >( f.quantum_lab );

	const int labs_base = allocation.labs + ( f.biology_lab ? 2 : 0 );
	const int labs_halves = 2
		+ static_cast< int >( f.network_node )
		+ static_cast< int >( f.fusion_lab )
		+ static_cast< int >( f.quantum_lab )
		+ static_cast< int >( f.research_hospital )
		+ static_cast< int >( f.nanohospital );

	const int psych_quarters = 4
		+ 2 * ( static_cast< int >( f.tree_farm ) + static_cast< int >( f.hybrid_forest ) + static_cast< int >( f.hologram_theatre ) )
		+ static_cast< int >( f.research_hospital )
		+ static_cast< int >( f.nanohospital );

	EnergyTriplet result;
	result.economy = ( allocation.economy * econ_halves + 1 ) / 2;
	result.labs = ( labs_base * labs_halves + 1 ) / 2;
	result.psych = ( allocation.psych * psych_quarters + 3 ) / 4;
	return result;
}

inline EnergyTriplet ApplySliderImbalancePenalty(
	const EnergyTriplet& after_facilities,
	const int efficiency,
	const int psych_tenths,
	const int labs_tenths ) {
	EnergyTriplet result = after_facilities;
	const int econ_tenths = 10 - psych_tenths - labs_tenths;
	const int excess_steps = std::abs( econ_tenths - labs_tenths ) / 2;
	if ( efficiency >= 4 || excess_steps == 0 ) {
		return result;
	}

	const int clamped_eff = std::max( -4, efficiency );
	const int penalty_pct = std::min( 40, ( 4 - clamped_eff ) * excess_steps * 2 );

	if ( econ_tenths > labs_tenths ) {
		result.economy -= ( result.economy * penalty_pct + 50 ) / 100;
		result.labs -= ( result.labs * ( 2 * penalty_pct ) + 50 ) / 100;
	}
	else {
		result.labs -= ( result.labs * penalty_pct + 50 ) / 100;
		result.economy -= ( result.economy * ( 2 * penalty_pct ) + 50 ) / 100;
	}
	return result;
}

inline BaseEnergyResult EvaluateBaseEnergyAllocation( const BaseEnergyInput& input ) {
	BaseEnergyResult result;
	result.intake = input.intake + input.convoy_in;
	result.consumption = input.convoy_out;

	const int available = std::max( 0, result.intake - result.consumption );
	const int hq_distance = input.has_hq
		? map::tile::GetVectorDistance( input.base_x, input.base_y, input.hq_x, input.hq_y, input.map_width, input.flat )
		: 16;

	result.inefficiency = ComputeEnergyInefficiency(
		available,
		hq_distance,
		input.efficiency,
		input.facilities.childrens_creche );
	result.surplus = result.intake - result.consumption - result.inefficiency;

	result.allocation = ComputeRawEnergySplit(
		result.surplus,
		input.psych_tenths,
		input.labs_tenths );
	result.with_facilities = ApplyEnergyFacilities( result.allocation, input.facilities );
	result.final_output = ApplySliderImbalancePenalty(
		result.with_facilities,
		input.efficiency,
		input.psych_tenths,
		input.labs_tenths );
	return result;
}

}// namespace game::backend::base
