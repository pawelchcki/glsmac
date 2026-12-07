#pragma once

#include <cstdint>
#include <stdexcept>

namespace game::backend::combat {

// Base morale training and native lifecycle modifiers for
// `combat.base_morale_modifiers.v1`.
// Covers raw conventional triad morale modifiers, native breeding modifier,
// and native lifecycle training modifier prior to caller level assignment/caps.
enum BaseFacilityMask : uint32_t {
	FAC_CHILDRENS_CRECHE = 1u << 0,
	FAC_BIOLOGY_LAB = 1u << 1,
	FAC_COMMAND_CENTER = 1u << 2,
	FAC_NAVAL_YARD = 1u << 3,
	FAC_AEROSPACE_COMPLEX = 1u << 4,
	FAC_BIOENHANCEMENT_CENTER = 1u << 5,
	FAC_CENTAURI_PRESERVE = 1u << 6,
	FAC_TEMPLE_OF_PLANET = 1u << 7,
	FAC_BROOD_PIT = 1u << 8,
};

enum BaseProjectMask : uint32_t {
	PROJ_COMMAND_NEXUS = 1u << 0,
	PROJ_MARITIME_CONTROL_CENTER = 1u << 1,
	PROJ_CLOUDBASE_ACADEMY = 1u << 2,
	PROJ_CYBORG_FACTORY = 1u << 3,
	PROJ_XENOEMPATHY_DOME = 1u << 4,
	PROJ_PHOLUS_MUTAGEN = 1u << 5,
	PROJ_VOICE_OF_PLANET = 1u << 6,
	PROJ_DREAM_TWISTER = 1u << 7,
	PROJ_NEURAL_AMPLIFIER = 1u << 8,
};

struct BaseMoraleInput {
	int pending_morale = 0;     // -4..+4
	int faction_psi = 0;        // -50..+50
	uint32_t facilities = 0;    // bitmask of BaseFacilityMask
	uint32_t owned_projects = 0;// bitmask of BaseProjectMask owned by the base's faction
};

struct BaseMoraleOutput {
	int conventional_land = 0;
	int conventional_sea = 0;
	int conventional_air = 0;
	int breeding_modifier = 0;
	int native_lifecycle_modifier = 0;
};

inline BaseMoraleOutput EvaluateBaseMoraleModifiers( const BaseMoraleInput& input ) {
	if ( input.pending_morale < -4 || input.pending_morale > 4 || input.faction_psi < -50 || input.faction_psi > 50 ) {
		throw std::out_of_range( "Invalid base morale input" );
	}

	const auto has_fac = [ & ]( const uint32_t bit ) { return ( input.facilities & bit ) != 0; };
	const auto owns_proj = [ & ]( const uint32_t bit ) { return ( input.owned_projects & bit ) != 0; };

	const bool has_command = has_fac( FAC_COMMAND_CENTER ) || owns_proj( PROJ_COMMAND_NEXUS );
	const bool has_naval = has_fac( FAC_NAVAL_YARD ) || owns_proj( PROJ_MARITIME_CONTROL_CENTER );
	const bool has_aerospace = has_fac( FAC_AEROSPACE_COMPLEX ) || owns_proj( PROJ_CLOUDBASE_ACADEMY );
	const bool has_bio = has_fac( FAC_BIOENHANCEMENT_CENTER ) || owns_proj( PROJ_CYBORG_FACTORY );

	const auto conventional_for = [ & ]( const bool has_triad_facility ) {
		int modifier = ( has_triad_facility ? 2 : 0 ) + ( has_bio ? 2 : 0 );
		if ( input.pending_morale <= -2 ) {
			modifier /= 2;
		}
		return modifier;
	};

	const int breeding =
		( has_fac( FAC_BIOLOGY_LAB ) ? 1 : 0 ) + ( has_fac( FAC_CENTAURI_PRESERVE ) ? 1 : 0 ) + ( has_fac( FAC_TEMPLE_OF_PLANET ) ? 1 : 0 ) + ( has_bio ? 1 : 0 ) + ( owns_proj( PROJ_XENOEMPATHY_DOME ) ? 1 : 0 ) + ( owns_proj( PROJ_PHOLUS_MUTAGEN ) ? 1 : 0 ) + ( owns_proj( PROJ_VOICE_OF_PLANET ) ? 1 : 0 );

	const int native_lifecycle =
		breeding + ( owns_proj( PROJ_DREAM_TWISTER ) ? 1 : 0 ) + ( owns_proj( PROJ_NEURAL_AMPLIFIER ) ? 1 : 0 ) + ( input.faction_psi != 0 ? 1 : 0 );

	return BaseMoraleOutput{
		.conventional_land = conventional_for( has_command ),
		.conventional_sea = conventional_for( has_naval ),
		.conventional_air = conventional_for( has_aerospace ),
		.breeding_modifier = breeding,
		.native_lifecycle_modifier = native_lifecycle,
	};
}

}// namespace game::backend::combat
