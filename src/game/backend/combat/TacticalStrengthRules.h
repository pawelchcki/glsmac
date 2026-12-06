#pragma once

#include "game/backend/combat/TerrainDefenseRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace game::backend::combat {

// Direct tactical strength computation and ordered combat modifiers for
// `combat.tactical_strength.v1` (and shared by `combat_tactical.best_defender.v1`
// and `combat.tactical_resolution.v1` air battles).
enum class TacticalChassis {
	Infantry = 0,
	Rover = 1,
	Foil = 2,
	Jet = 3,
};

enum TacticalAbilityMask : uint32_t {
	TACTICAL_ABIL_NONE = 0u,
	TACTICAL_ABIL_EMPATH = 1u << 0,
	TACTICAL_ABIL_TRANCE = 1u << 1,
	TACTICAL_ABIL_JAMMER = 1u << 2,
	TACTICAL_ABIL_AAA = 1u << 3,
	TACTICAL_ABIL_SAM = 1u << 4,
	TACTICAL_ABIL_BLINK = 1u << 5,
	TACTICAL_ABIL_AMPHIBIOUS = 1u << 6,
	TACTICAL_ABIL_NERVE_GAS = 1u << 7,
	TACTICAL_ABIL_SOPORIFIC_GAS = 1u << 8,
	TACTICAL_ABIL_DISSOCIATIVE_WAVE = 1u << 9,
	TACTICAL_ABIL_HEAVY_ARTILLERY = 1u << 10,
	TACTICAL_ABIL_CARRIER_DECK = 1u << 11,
};

enum TacticalFacilityMask : uint32_t {
	TACTICAL_FAC_NONE = 0u,
	TACTICAL_FAC_HQ = 1u << 0,
	TACTICAL_FAC_CRECHE = 1u << 1,
	TACTICAL_FAC_PERIMETER = 1u << 2,
	TACTICAL_FAC_TACHYON = 1u << 3,
	TACTICAL_FAC_NAVAL = 1u << 4,
	TACTICAL_FAC_AEROSPACE = 1u << 5,
};

enum class TacticalProject {
	None = 0,
	DreamTwister = 1,
	NeuralAmplifier = 2,
	PholusMutagen = 3,
	DefenseForce = 4,
};

enum class TacticalCombatMode {
	Direct = 0,
	Intercept = 8,
	AirDefense = 16,
	AirDefenseIntercept = 24,
};

enum class TacticalWildSide {
	None = 0,
	Attacker = 1,
	Defender = 2,
};

enum class TacticalTerrainKind {
	Clear = 0,
	Forest = 1,
	Rocky = 2,
	Fungus = 3,
};

enum class TacticalUnitPlan {
	Combat = 0,
	Probe = 1,
};

enum class TacticalModifierLabel {
	FactionPsi = 0,
	DreamTwister = 1,
	NeuralAmp = 2,
	ResonanceAttack = 3,
	ResonanceDefense = 4,
	Empath = 5,
	Trance = 6,
	Planet = 7,
	Fungus = 8,
	Fanatic = 9,
	MobileInOpen = 10,
	InfantryVsBase = 11,
	InPort = 12,
	AirToAir = 13,
	GroundStrike = 14,
	Downhill = 15,
	Uphill = 16,
	TerrainForest = 17,
	TerrainRocky = 18,
	TerrainFungus = 19,
	Bunker = 20,
	Base = 21,
	Perimeter = 22,
	NavalYard = 23,
	AerospaceComplex = 24,
	Tachyon = 25,
	Sensor = 26,
	Jammer = 27,
	Tracking = 28,
};

struct TacticalModifier {
	TacticalModifierLabel label = TacticalModifierLabel::Base;
	int percent = 0;
};

struct TacticalUnitSpec {
	CombatTriad triad = CombatTriad::Land;
	int speed = 1; // chassis speed: infantry=1, rover=2, foil=4, jet=8
	int weapon = 4;// -1 for psi, 0 for noncombat/probe, >0 for conventional
	int armor = 2; // -1 for psi, >0 for conventional
	bool resonance_weapon = false;
	bool resonance_armor = false;
	int reactor = 1;      // 1..4
	int morale = 2;       // stored unit morale 0..6
	int social_morale = 0;// -4..4
	int faction_psi = 0;  // -100..100
	int planet = 0;       // -4..4
	int altitude = 3;     // 0..7
	uint32_t abilities = TACTICAL_ABIL_NONE;
	TacticalUnitPlan plan = TacticalUnitPlan::Combat;
	bool is_wild = false;
};

struct TacticalRulesConfig {
	int psi_land_offense = 3;
	int psi_land_defense = 2;
	int psi_nonland_offense = 1;
	int psi_nonland_defense = 1;
	int mobile_open_percent = 25;
	int infantry_base_percent = 25;
	int base_intrinsic_percent = 25;
	int fanatic_percent = 25;
	int jammer_percent = 50;
	int trance_percent = 50;
	int empath_percent = 50;
	int aaa_percent = 100;
	int air_superiority_percent = 100;
	int ground_strike_penalty_percent = -50;
	int sensor_percent = 25;
	int planet_per_level_percent = 10;
	int port_bonus_percent = 100;
	int elevation_percent = 0;
};

struct TacticalStrengthInput {
	TacticalUnitSpec attacker{};
	TacticalUnitSpec defender{};
	TacticalTerrainKind terrain = TacticalTerrainKind::Clear;
	bool bunker = false;
	bool sensor = false;
	int base_population = 0;
	uint32_t facilities = TACTICAL_FAC_NONE;
	TacticalProject project = TacticalProject::None;
	bool fanatic = false;
	int turn = 100;
	int difficulty = 3;
	TacticalCombatMode mode = TacticalCombatMode::Direct;
	TacticalRulesConfig rules{};
	bool allow_artillery_duel = false;
	bool allow_air_dogfight = false;
};

struct TacticalStrengthOutput {
	std::array< int, 2 > strengths = { 0, 0 };
	std::array< int, 2 > morale = { 0, 0 };
	std::vector< TacticalModifier > attacker_modifiers;
	std::vector< TacticalModifier > defender_modifiers;
	std::array< int, 2 > battle_state = { 0, 0 };
	std::optional< TerrainLabel > terrain_label;
};

constexpr std::string_view TacticalModifierLabelName( const TacticalModifierLabel label ) {
	switch ( label ) {
		case TacticalModifierLabel::FactionPsi:
			return "faction_psi";
		case TacticalModifierLabel::DreamTwister:
			return "dream_twister";
		case TacticalModifierLabel::NeuralAmp:
			return "neural_amp";
		case TacticalModifierLabel::ResonanceAttack:
			return "resonance_attack";
		case TacticalModifierLabel::ResonanceDefense:
			return "resonance_defense";
		case TacticalModifierLabel::Empath:
			return "empath";
		case TacticalModifierLabel::Trance:
			return "trance";
		case TacticalModifierLabel::Planet:
			return "planet";
		case TacticalModifierLabel::Fungus:
			return "fungus";
		case TacticalModifierLabel::Fanatic:
			return "fanatic";
		case TacticalModifierLabel::MobileInOpen:
			return "mobile_in_open";
		case TacticalModifierLabel::InfantryVsBase:
			return "infantry_vs_base";
		case TacticalModifierLabel::InPort:
			return "in_port";
		case TacticalModifierLabel::AirToAir:
			return "air_to_air";
		case TacticalModifierLabel::GroundStrike:
			return "ground_strike";
		case TacticalModifierLabel::Downhill:
			return "downhill";
		case TacticalModifierLabel::Uphill:
			return "uphill";
		case TacticalModifierLabel::TerrainForest:
			return "terrain (forest)";
		case TacticalModifierLabel::TerrainRocky:
			return "terrain (rocky)";
		case TacticalModifierLabel::TerrainFungus:
			return "terrain (fungus)";
		case TacticalModifierLabel::Bunker:
			return "bunker";
		case TacticalModifierLabel::Base:
			return "base";
		case TacticalModifierLabel::Perimeter:
			return "perimeter";
		case TacticalModifierLabel::NavalYard:
			return "naval_yard";
		case TacticalModifierLabel::AerospaceComplex:
			return "aerospace_complex";
		case TacticalModifierLabel::Tachyon:
			return "tachyon";
		case TacticalModifierLabel::Sensor:
			return "sensor";
		case TacticalModifierLabel::Jammer:
			return "jammer";
		case TacticalModifierLabel::Tracking:
			return "tracking";
	}
	return "";
}

constexpr int WildNativeMorale( const int turn ) {
	int level = 0;
	if ( turn >= 45 ) ++level;
	if ( turn >= 90 ) ++level;
	if ( turn >= 170 ) ++level;
	if ( turn >= 250 ) ++level;
	if ( turn >= 330 ) level += 2;
	return level;
}

constexpr int SocialMoraleAdjustment( const int social_morale ) {
	if ( social_morale <= -2 ) return social_morale + 1;
	if ( social_morale >= 2 ) return social_morale - 1;
	return social_morale;
}

inline TacticalStrengthOutput EvaluateTacticalStrength( const TacticalStrengthInput& input ) {
	const auto& att = input.attacker;
	const auto& def = input.defender;
	const auto& rules = input.rules;

	if ( att.morale < 0 || att.morale > 6 || def.morale < 0 || def.morale > 6 || att.reactor < 1 || att.reactor > 4 || def.reactor < 1 || def.reactor > 4 || att.altitude < 0 || att.altitude > 7 || def.altitude < 0 || def.altitude > 7 || input.base_population < 0 || input.difficulty < 0 || input.difficulty > 5 || input.turn < 0 ) {
		throw std::out_of_range( "Invalid tactical strength input" );
	}

	const bool has_base = input.base_population > 0;
	const bool def_wave = ( def.abilities & TACTICAL_ABIL_DISSOCIATIVE_WAVE ) != 0;

	int am = 0;
	if ( att.is_wild ) {
		am = WildNativeMorale( input.turn );
	}
	else {
		am = std::clamp( att.morale + SocialMoraleAdjustment( att.social_morale ), 0, 6 );
	}

	int dm = 0;
	if ( def.is_wild ) {
		dm = WildNativeMorale( input.turn );
		if ( ( att.abilities & TACTICAL_ABIL_SOPORIFIC_GAS ) != 0 && !def_wave ) {
			dm -= 2;
		}
		dm = std::clamp( dm, 1, 6 );
	}
	else {
		const int s_adj = SocialMoraleAdjustment( def.social_morale );
		dm = std::clamp( def.morale + s_adj, 0, 6 );
		if ( ( att.abilities & TACTICAL_ABIL_SOPORIFIC_GAS ) != 0 && !def_wave ) {
			dm -= 2;
		}
		if ( has_base ) {
			if ( def.social_morale == 2 || def.social_morale == 3 ) {
				dm += 1;
			}
			if ( ( input.facilities & TACTICAL_FAC_CRECHE ) != 0 ) {
				dm += 1;
				if ( def.social_morale < 0 ) {
					dm -= s_adj;
				}
			}
		}
		dm = std::clamp( dm, 1, 6 );
	}

	TacticalStrengthOutput out{};
	out.morale = { am, dm };

	const auto apply_mod = []( int& value, std::vector< TacticalModifier >& list,
							   const TacticalModifierLabel label, const int percent ) {
		if ( percent == 0 ) {
			return;
		}
		if ( list.size() < 4 ) {
			list.push_back( TacticalModifier{ label, percent } );
		}
		value = value * ( 100 + percent ) / 100;
	};

	// Probe vs Probe special case.
	if ( att.plan == TacticalUnitPlan::Probe && def.plan == TacticalUnitPlan::Probe ) {
		out.strengths = {
			2 * 256 * ( am + 6 ) / 8,
			2 * 256 * ( dm + 6 ) / 8,
		};
		return out;
	}

	const bool att_can_art = ( ( att.abilities & TACTICAL_ABIL_HEAVY_ARTILLERY ) != 0 ) || ( att.triad == CombatTriad::Sea );
	const bool def_can_art = ( ( def.abilities & TACTICAL_ABIL_HEAVY_ARTILLERY ) != 0 ) || ( def.triad == CombatTriad::Sea );
	const bool is_artillery_duel = input.allow_artillery_duel && att_can_art && def_can_art;
	const bool is_air_dogfight = input.allow_air_dogfight && att.triad == CombatTriad::Air && def.triad == CombatTriad::Air && ( ( def.abilities & TACTICAL_ABIL_SAM ) != 0 );
	const bool is_psi = ( att.weapon < 0 || def.armor < 0 ) && !is_artillery_duel;

	if ( is_artillery_duel ) {
		out.strengths = {
			att.weapon * 256 * ( am + 6 ) / 8,
			def.weapon * 256 * ( dm + 6 ) / 8,
		};
		return out;
	}

	if ( is_air_dogfight ) {
		out.strengths = {
			att.weapon * 256 * ( am + 6 ) / 8,
			def.weapon * 256 * ( dm + 6 ) / 8,
		};
		return out;
	}

	int off_val = 0;
	int def_val = 0;

	if ( is_psi ) {
		const int base_off = ( def.triad == CombatTriad::Land ) ? rules.psi_land_offense : rules.psi_nonland_offense;
		const int base_def = ( def.triad == CombatTriad::Land ) ? rules.psi_land_defense : rules.psi_nonland_defense;
		off_val = base_off * 256 * ( am + 6 ) / 8;
		def_val = base_def * 64 * ( dm + 6 ) / 8;

		if ( !att.is_wild ) {
			if ( att.faction_psi != 0 ) {
				apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::FactionPsi, att.faction_psi );
			}
			if ( input.project == TacticalProject::DreamTwister ) {
				apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::DreamTwister, 50 );
			}
			if ( att.resonance_weapon && def.armor < 0 ) {
				apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::ResonanceAttack, 25 );
			}
			if ( ( att.abilities & TACTICAL_ABIL_EMPATH ) != 0 && !def_wave && ( def.armor < 0 || def.is_wild ) ) {
				apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::Empath, rules.empath_percent );
			}
			if ( att.planet != 0 ) {
				apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::Planet, att.planet * rules.planet_per_level_percent );
			}
		}
		else if ( input.terrain == TacticalTerrainKind::Fungus ) {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::Fungus, 50 );
		}

		if ( !def.is_wild ) {
			if ( def.faction_psi != 0 ) {
				apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::FactionPsi, def.faction_psi );
			}
			if ( input.project == TacticalProject::NeuralAmplifier ) {
				apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::NeuralAmp, 50 );
			}
		}

		if ( def.triad == CombatTriad::Sea && has_base ) {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::InPort, rules.port_bonus_percent );
		}
		if ( has_base && ( att.abilities & TACTICAL_ABIL_BLINK ) == 0 ) {
			apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Base, rules.base_intrinsic_percent );
		}
		def_val *= 4;
		if ( input.sensor && def.altitude >= 3 ) {
			apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Sensor, rules.sensor_percent );
		}
		if ( !def.is_wild ) {
			if ( ( def.abilities & TACTICAL_ABIL_TRANCE ) != 0 && att.weapon < 0 ) {
				apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Trance, rules.trance_percent );
			}
			if ( def.resonance_armor && att.weapon < 0 ) {
				apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::ResonanceDefense, 25 );
			}
		}

		out.strengths = { off_val, def_val };
		return out;
	}

	// Conventional combat.
	off_val = std::max( 1, att.weapon ) * 256 * ( am + 6 ) / 8;

	// Noncombat defender (weapon == 0) defends with fixed minimal strength 2.
	if ( def.weapon == 0 ) {
		if ( input.fanatic ) {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::Fanatic, rules.fanatic_percent );
		}
		if ( att.triad == CombatTriad::Land && att.speed > 1 && def.triad == CombatTriad::Land && !has_base && input.terrain == TacticalTerrainKind::Clear ) {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::MobileInOpen, rules.mobile_open_percent );
		}
		if ( att.triad == CombatTriad::Land && att.speed == 1 && has_base ) {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::InfantryVsBase, rules.infantry_base_percent );
		}
		if ( att.triad == CombatTriad::Air && ( att.abilities & TACTICAL_ABIL_SAM ) != 0 ) {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::GroundStrike, rules.ground_strike_penalty_percent );
		}
		out.strengths = { off_val, 2 };
		return out;
	}

	def_val = def.armor * 64 * ( dm + 6 ) / 8;

	if ( input.fanatic ) {
		apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::Fanatic, rules.fanatic_percent );
	}
	if ( att.triad == CombatTriad::Land && att.speed > 1 && def.triad == CombatTriad::Land && !has_base && input.terrain == TacticalTerrainKind::Clear ) {
		apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::MobileInOpen, rules.mobile_open_percent );
	}
	if ( rules.elevation_percent > 0 && att.triad == CombatTriad::Land ) {
		if ( att.altitude > def.altitude ) {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::Downhill, rules.elevation_percent );
		}
		else if ( def.altitude > att.altitude ) {
			apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Uphill, rules.elevation_percent );
		}
	}
	if ( att.triad == CombatTriad::Land && att.speed == 1 && has_base ) {
		apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::InfantryVsBase, rules.infantry_base_percent );
	}
	if ( def.triad == CombatTriad::Sea && has_base ) {
		apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::InPort, rules.port_bonus_percent );
	}
	if ( att.triad == CombatTriad::Air && ( att.abilities & TACTICAL_ABIL_SAM ) != 0 ) {
		if ( def.triad == CombatTriad::Air ) {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::AirToAir, rules.air_superiority_percent );
		}
		else {
			apply_mod( off_val, out.attacker_modifiers, TacticalModifierLabel::GroundStrike, rules.ground_strike_penalty_percent );
		}
	}

	if ( has_base && ( att.abilities & TACTICAL_ABIL_BLINK ) == 0 ) {
		const bool has_triad_fac =
			( att.triad == CombatTriad::Land && ( ( input.facilities & TACTICAL_FAC_PERIMETER ) != 0 || input.project == TacticalProject::DefenseForce ) ) || ( att.triad == CombatTriad::Sea && ( input.facilities & TACTICAL_FAC_NAVAL ) != 0 ) || ( att.triad == CombatTriad::Air && ( input.facilities & TACTICAL_FAC_AEROSPACE ) != 0 );
		const bool has_tachyon = ( input.facilities & TACTICAL_FAC_TACHYON ) != 0;
		if ( has_tachyon ) {
			apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Tachyon, has_triad_fac ? 200 : 100 );
		}
		else if ( has_triad_fac ) {
			const auto label = ( att.triad == CombatTriad::Land ) ? TacticalModifierLabel::Perimeter
				: ( att.triad == CombatTriad::Sea )               ? TacticalModifierLabel::NavalYard
																  : TacticalModifierLabel::AerospaceComplex;
			apply_mod( def_val, out.defender_modifiers, label, 100 );
		}
		else {
			apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Base, rules.base_intrinsic_percent );
		}
	}

	def_val *= 4;

	if ( def.triad == CombatTriad::Land && !has_base ) {
		if ( input.terrain == TacticalTerrainKind::Fungus ) {
			if ( !att.is_wild ) {
				out.terrain_label = TerrainLabel::Fungus;
				const int pct = ( input.project == TacticalProject::PholusMutagen ) ? 100 : 50;
				apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::TerrainFungus, pct );
			}
		}
		else if ( input.terrain == TacticalTerrainKind::Forest ) {
			if ( att.triad == CombatTriad::Land ) {
				out.terrain_label = TerrainLabel::Forest;
				apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::TerrainForest, 50 );
			}
			else {
				out.terrain_label = TerrainLabel::Rocky;
			}
		}
		else if ( input.terrain == TacticalTerrainKind::Rocky ) {
			out.terrain_label = TerrainLabel::Rocky;
			apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::TerrainRocky, 50 );
		}
		else {
			out.terrain_label = TerrainLabel::Rocky;
		}
	}

	if ( input.bunker && !has_base && def.triad == CombatTriad::Land && att.triad != CombatTriad::Air && ( att.abilities & TACTICAL_ABIL_BLINK ) == 0 ) {
		apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Bunker, 50 );
	}

	if ( input.sensor && def.altitude >= 3 ) {
		apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Sensor, rules.sensor_percent );
	}
	if ( ( def.abilities & TACTICAL_ABIL_JAMMER ) != 0 && att.triad == CombatTriad::Land && att.speed > 1 ) {
		apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Jammer, rules.jammer_percent );
	}
	if ( att.triad == CombatTriad::Air && ( def.abilities & TACTICAL_ABIL_AAA ) != 0 ) {
		apply_mod( def_val, out.defender_modifiers, TacticalModifierLabel::Tracking, rules.aaa_percent );
	}

	out.strengths = { off_val, def_val };
	return out;
}

}// namespace game::backend::combat
