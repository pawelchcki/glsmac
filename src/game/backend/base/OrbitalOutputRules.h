#pragma once

#include <algorithm>

namespace game::backend::base {

enum class OrbitalProjectHost : int {
	Unbuilt = 0,
	Local = 1,
	Elsewhere = 2,
	Foreign = 3,
};

struct OrbitalInventory {
	int nutrient = 0;
	int mineral = 0;
	int energy = 0;
	int defense = 0;
};

struct OrbitalOutputInput {
	int owner = 1;
	int base_slot = 0;
	int population = 1;
	bool aerospace_complex = false;
	OrbitalProjectHost space_elevator = OrbitalProjectHost::Unbuilt;
	OrbitalProjectHost cloudbase_academy = OrbitalProjectHost::Unbuilt;
	OrbitalInventory satellites = {};
};

struct OrbitalOutputResult {
	int nutrient = 0;
	int mineral = 0;
	int energy = 0;
	int fourth_intake_row = 0;
};

inline bool HasFullOrbitalSupport( const OrbitalOutputInput& input ) {
	const auto is_owned = []( const OrbitalProjectHost host ) {
		return host == OrbitalProjectHost::Local || host == OrbitalProjectHost::Elsewhere;
	};
	return input.aerospace_complex
		|| is_owned( input.space_elevator )
		|| is_owned( input.cloudbase_academy );
}

inline int ComputeOrbitalResourceContribution(
	const int satellite_count,
	const int population,
	const bool full_support ) {
	const int uncapped = full_support ? satellite_count : ( satellite_count + 1 ) / 2;
	return std::min( population, uncapped );
}

inline OrbitalOutputResult EvaluateOrbitalOutput( const OrbitalOutputInput& input ) {
	const bool full_support = HasFullOrbitalSupport( input );
	OrbitalOutputResult result;
	result.nutrient = ComputeOrbitalResourceContribution( input.satellites.nutrient, input.population, full_support );
	result.mineral = ComputeOrbitalResourceContribution( input.satellites.mineral, input.population, full_support );
	result.energy = ComputeOrbitalResourceContribution( input.satellites.energy, input.population, full_support );
	result.fourth_intake_row = 0;
	return result;
}

}// namespace game::backend::base
