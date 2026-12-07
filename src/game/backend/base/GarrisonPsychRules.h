#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <span>
#include <vector>

namespace game::backend::base {

enum class GarrisonUnitKind : int {
	Infantry = 0,
	PoliceInfantry = 1,
	CleanInfantry = 2,
	Aircraft = 3,
};

constexpr uint32_t kVehicleStateRequiresSupport = 0x00000010u;
constexpr uint32_t kVehicleStatePacifismDrone = 0x00200000u;
constexpr uint32_t kVehicleStatePacifismFreeFirst = 0x00400000u;

struct PsychFacilities {
	bool recreation_commons = false;
	bool hologram_theatre = false;
	bool paradise_garden = false;
	bool research_hospital = false;
	bool punishment_sphere = false;
	bool brood_pit = false;
};

struct CitizenMood {
	int talents = 0;
	int drones = 0;
	int superdrones = 0;
};

struct GarrisonPsychInput {
	int population = 1;
	int support = 0;
	int police = 0;
	int talent = 0;
	int difficulty = 3;
	int psych = 0;
	int faction_base_count = 1;
	PsychFacilities facilities = {};
	std::span< const GarrisonUnitKind > units = {};
};

struct GarrisonPsychResult {
	int support_eligible_units = 0;
	int charged_units = 0;
	int upkeep_minerals = 0;
	int pacifism_units = 0;
	std::vector< uint32_t > vehicle_state_flags = {};
	std::array< CitizenMood, 5 > psych_rows = {};
	CitizenMood final_mood = {};
};

namespace detail {

inline void NormalizeCitizenMood( const int population, CitizenMood& mood ) {
	while ( mood.drones + mood.superdrones + mood.talents > population
			&& mood.talents > 0
			&& ( mood.superdrones > 0 || mood.drones > 0 ) ) {
		if ( mood.superdrones > 0 ) {
			--mood.superdrones;
			--mood.talents;
		}
		else {
			--mood.drones;
			--mood.talents;
		}
	}
	mood.talents = std::clamp( mood.talents, 0, population );
	mood.drones = std::clamp( mood.drones, 0, population );
	if ( mood.drones + mood.superdrones > population && mood.superdrones > mood.drones ) {
		mood.superdrones = mood.drones;
	}
}

inline int FreeSupportSlots( const int support_rating, const int population ) {
	if ( support_rating <= -3 ) {
		return 0;
	}
	if ( support_rating <= -1 ) {
		return 1;
	}
	if ( support_rating == 0 ) {
		return 2;
	}
	if ( support_rating == 1 ) {
		return 3;
	}
	if ( support_rating == 2 ) {
		return 4;
	}
	return std::max( 4, population );
}

inline int SupportMineralsPerUnit( const int support_rating ) {
	return support_rating <= -4 ? 2 : 1;
}

}// namespace detail

inline GarrisonPsychResult EvaluateGarrisonSupportAndPsych( const GarrisonPsychInput& input ) {
	GarrisonPsychResult result;
	const int pop = input.population;
	const int effective_police = input.police + ( input.facilities.brood_pit ? 2 : 0 );

	// Stage 1: Garrison unit support and pacifism flags.
	const int free_slots = detail::FreeSupportSlots( input.support, pop );
	const int unit_cost = detail::SupportMineralsPerUnit( input.support );

	result.vehicle_state_flags.reserve( input.units.size() );
	for ( const GarrisonUnitKind kind : input.units ) {
		uint32_t flags = 0;
		if ( kind != GarrisonUnitKind::CleanInfantry ) {
			++result.support_eligible_units;
			if ( result.support_eligible_units > free_slots ) {
				++result.charged_units;
				flags |= kVehicleStateRequiresSupport;
			}
		}
		if ( kind == GarrisonUnitKind::Aircraft ) {
			++result.pacifism_units;
			if ( effective_police == -3 ) {
				flags |= ( result.pacifism_units == 1 )
					? kVehicleStatePacifismFreeFirst
					: kVehicleStatePacifismDrone;
			}
			else if ( effective_police <= -4 ) {
				flags |= kVehicleStatePacifismDrone;
			}
		}
		result.vehicle_state_flags.push_back( flags );
	}
	result.upkeep_minerals = result.charged_units * unit_cost;

	// Stage 2: Base citizen mood processing (5 display rows).
	CitizenMood mood;

	// Row 0: Population, difficulty, negative TALENT, bureaucracy limit, positive TALENT.
	mood.drones = std::max( 0, pop - ( 6 - input.difficulty ) );
	if ( input.talent < 0 ) {
		mood.drones = std::min( pop, mood.drones - input.talent );
	}
	const int bureaucracy_limit = ( 8 - input.difficulty ) * 2;
	if ( input.faction_base_count > bureaucracy_limit ) {
		const int bureaucracy_drones = std::min(
			pop,
			( input.faction_base_count - bureaucracy_limit ) / bureaucracy_limit );
		const int total_drones = mood.drones + bureaucracy_drones;
		if ( total_drones > pop ) {
			mood.superdrones = std::min( pop, mood.superdrones + ( total_drones - pop ) );
			mood.drones = pop;
		}
		else {
			mood.drones = total_drones;
		}
	}
	if ( input.talent > 0 ) {
		mood.talents += input.talent;
		detail::NormalizeCitizenMood( pop, mood );
	}
	result.psych_rows[ 0 ] = mood;

	// Row 1: Psych energy spending (2 psych per talent point; talents capped at population).
	mood.talents = std::min( pop, mood.talents + input.psych / 2 );
	detail::NormalizeCitizenMood( pop, mood );
	result.psych_rows[ 1 ] = mood;

	// Row 2: Facilities (Recreation Commons, Hologram Theatre, Paradise Garden, Research Hospital).
	if ( input.facilities.recreation_commons ) {
		mood.drones = std::max( 0, mood.drones - 2 );
	}
	if ( input.facilities.hologram_theatre ) {
		mood.drones = std::max( 0, mood.drones - 2 );
	}
	if ( input.facilities.paradise_garden ) {
		mood.talents = std::min( pop, mood.talents + 2 );
	}
	if ( input.facilities.research_hospital ) {
		mood.drones = std::max( 0, mood.drones - 1 );
	}
	detail::NormalizeCitizenMood( pop, mood );
	result.psych_rows[ 2 ] = mood;

	// Row 3: Police suppression or pacifism unrest.
	if ( effective_police >= -1 ) {
		const int max_police_units = ( effective_police <= 0 ) ? 1 : ( effective_police == 1 ? 2 : 3 );
		const int drones_per_unit = ( effective_police >= 3 ) ? 2 : 1;
		int police_infantry_count = 0;
		for ( const GarrisonUnitKind kind : input.units ) {
			if ( kind == GarrisonUnitKind::PoliceInfantry ) {
				++police_infantry_count;
			}
		}
		const int used_units = std::min( max_police_units, static_cast< int >( input.units.size() ) );
		const int nlm_bonus = std::min( max_police_units, police_infantry_count );
		mood.drones = std::max( 0, mood.drones - ( used_units * drones_per_unit + nlm_bonus ) );
		detail::NormalizeCitizenMood( pop, mood );
	}
	else if ( effective_police <= -3 ) {
		int pacifism_drones = 0;
		if ( effective_police == -3 ) {
			pacifism_drones = std::max( 0, result.pacifism_units - 1 );
		}
		else if ( effective_police == -4 ) {
			pacifism_drones = result.pacifism_units;
		}
		else {
			pacifism_drones = result.pacifism_units * 2;
		}
		mood.drones = std::min( pop, mood.drones + pacifism_drones );
		detail::NormalizeCitizenMood( pop, mood );
	}
	result.psych_rows[ 3 ] = mood;

	// Row 4: Final adjustments (Punishment Sphere clears drones and talents).
	if ( input.facilities.punishment_sphere ) {
		mood.drones = 0;
		mood.talents = 0;
	}
	result.psych_rows[ 4 ] = mood;
	result.final_mood = mood;
	return result;
}

}// namespace game::backend::base
