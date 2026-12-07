#pragma once

#include "game/backend/combat/TacticalStrengthRules.h"

#include <algorithm>
#include <array>
#include <optional>
#include <stdexcept>
#include <vector>

namespace game::backend::combat {

// Stack defender selection for `combat_tactical.best_defender.v1`
// (and shared by `combat.tactical_resolution.v1` air battle evaluation).
enum class DefenderSite {
	Land = 0,
	Airbase = 1,
	Bunker = 2,
	LandBase = 3,
	Ocean = 4,
	SeaBase = 5,
};

enum class DefenderProfile {
	Scout = 0,
	Garrison = 1,
	Line = 2,
	Rover = 3,
	Artillery = 4,
	Trance = 5,
	Empath = 6,
	Jammer = 7,
	Aaa = 8,
	Psi = 9,
	PsiArmor = 10,
	Foil = 11,
	Carrier = 12,
	Jet = 13,
	Fighter = 14,
	Fusion = 15,
	Probe = 16,
};

struct DefenderUnitInput {
	DefenderProfile profile = DefenderProfile::Garrison;
	int morale = 2;// 0..6
	int damage = 0;// 0 .. 10*reactor - 1
	bool designated = false;
};

struct BestDefenderInput {
	DefenderUnitInput attacker{};
	std::vector< DefenderUnitInput > stack;// vehicles 1..N (1-indexed in chain/start)
	std::vector< int > chain;              // 1-indexed visit order of stack members
	int start = 1;                         // 1-indexed starting vehicle argument
	DefenderSite site = DefenderSite::Land;
	bool prefer_artillery = false;
};

struct BestDefenderVisit {
	int vehicle = 1;
	std::optional< std::array< int, 2 > > strengths;
	std::optional< int > score;
	std::optional< int > leader;
};

struct BestDefenderOutput {
	int selected = 1;
	std::vector< BestDefenderVisit > visits;
};

constexpr TacticalUnitSpec MakeDefenderProfileSpec( const DefenderProfile profile ) {
	TacticalUnitSpec u{};
	u.morale = 2;
	u.reactor = 1;
	u.plan = TacticalUnitPlan::Combat;
	switch ( profile ) {
		case DefenderProfile::Scout:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 1;
			u.armor = 1;
			break;
		case DefenderProfile::Garrison:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 1;
			u.armor = 4;
			break;
		case DefenderProfile::Line:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 4;
			u.armor = 2;
			break;
		case DefenderProfile::Rover:
			u.triad = CombatTriad::Land;
			u.speed = 2;
			u.weapon = 6;
			u.armor = 2;
			break;
		case DefenderProfile::Artillery:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 6;
			u.armor = 1;
			u.abilities = TACTICAL_ABIL_HEAVY_ARTILLERY;
			break;
		case DefenderProfile::Trance:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 1;
			u.armor = 2;
			u.abilities = TACTICAL_ABIL_TRANCE;
			break;
		case DefenderProfile::Empath:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 4;
			u.armor = 1;
			u.abilities = TACTICAL_ABIL_EMPATH;
			break;
		case DefenderProfile::Jammer:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 1;
			u.armor = 3;
			u.abilities = TACTICAL_ABIL_JAMMER;
			break;
		case DefenderProfile::Aaa:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 1;
			u.armor = 3;
			u.abilities = TACTICAL_ABIL_AAA;
			break;
		case DefenderProfile::Psi:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = -1;
			u.armor = 1;
			break;
		case DefenderProfile::PsiArmor:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 2;
			u.armor = -1;
			break;
		case DefenderProfile::Foil:
			u.triad = CombatTriad::Sea;
			u.speed = 4;
			u.weapon = 4;
			u.armor = 3;
			break;
		case DefenderProfile::Carrier:
			u.triad = CombatTriad::Sea;
			u.speed = 4;
			u.weapon = 4;
			u.armor = 3;
			u.reactor = 2;
			u.abilities = TACTICAL_ABIL_CARRIER_DECK;
			break;
		case DefenderProfile::Jet:
			u.triad = CombatTriad::Air;
			u.speed = 8;
			u.weapon = 6;
			u.armor = 1;
			break;
		case DefenderProfile::Fighter:
			u.triad = CombatTriad::Air;
			u.speed = 8;
			u.weapon = 6;
			u.armor = 1;
			u.abilities = TACTICAL_ABIL_SAM;
			break;
		case DefenderProfile::Fusion:
			u.triad = CombatTriad::Land;
			u.speed = 1;
			u.weapon = 1;
			u.armor = 4;
			u.reactor = 2;
			break;
		case DefenderProfile::Probe:
			u.triad = CombatTriad::Land;
			u.speed = 2;
			u.weapon = 0;
			u.armor = 1;
			u.plan = TacticalUnitPlan::Probe;
			break;
	}
	return u;
}

inline BestDefenderOutput EvaluateBestDefender( const BestDefenderInput& input ) {
	const int n = static_cast< int >( input.stack.size() );
	if ( n < 1 || static_cast< int >( input.chain.size() ) != n || input.start < 1 || input.start > n ) {
		throw std::out_of_range( "Invalid best_defender stack or start index" );
	}

	auto att = MakeDefenderProfileSpec( input.attacker.profile );
	att.morale = input.attacker.morale;
	att.altitude = ( att.triad == CombatTriad::Sea ) ? 2 : 3;
	if ( att.morale < 0 || att.morale > 6 || input.attacker.damage < 0 || input.attacker.damage >= 10 * att.reactor ) {
		throw std::out_of_range( "Invalid attacker unit in best_defender" );
	}

	const bool has_base = ( input.site == DefenderSite::LandBase || input.site == DefenderSite::SeaBase );
	const bool is_ocean = ( input.site == DefenderSite::Ocean || input.site == DefenderSite::SeaBase );
	const bool has_bunker = ( input.site == DefenderSite::Bunker );

	bool has_carrier = false;
	std::vector< TacticalUnitSpec > specs;
	specs.reserve( static_cast< size_t >( n ) );
	for ( int i = 0; i < n; ++i ) {
		auto spec = MakeDefenderProfileSpec( input.stack[ static_cast< size_t >( i ) ].profile );
		spec.morale = input.stack[ static_cast< size_t >( i ) ].morale;
		spec.altitude = is_ocean ? 2 : 3;
		const int max_hp = 10 * spec.reactor;
		if ( spec.morale < 0 || spec.morale > 6 || input.stack[ static_cast< size_t >( i ) ].damage < 0 || input.stack[ static_cast< size_t >( i ) ].damage >= max_hp ) {
			throw std::out_of_range( "Invalid defender unit in best_defender" );
		}
		if ( ( spec.abilities & TACTICAL_ABIL_CARRIER_DECK ) != 0 ) {
			has_carrier = true;
		}
		specs.push_back( spec );
	}

	const bool is_stationed = has_base || input.site == DefenderSite::Airbase || has_carrier;
	bool has_airborne = false;
	if ( !is_stationed ) {
		for ( const auto& s : specs ) {
			if ( s.triad == CombatTriad::Air ) {
				has_airborne = true;
				break;
			}
		}
	}

	const auto& start_spec = specs[ static_cast< size_t >( input.start - 1 ) ];
	const int base_off = ( att.weapon < 0 || start_spec.armor < 0 )
		? ( ( start_spec.triad == CombatTriad::Land ) ? 3 : 1 ) * 256 * ( att.morale + 6 ) / 8
		: std::max( 1, att.weapon ) * 256 * ( att.morale + 6 ) / 8;

	TacticalRulesConfig rules{};
	rules.port_bonus_percent = 50;

	BestDefenderOutput out{};
	out.selected = input.start;
	out.visits.reserve( static_cast< size_t >( n ) );
	int best_score = -1;

	for ( const int vid : input.chain ) {
		if ( vid < 1 || vid > n ) {
			throw std::out_of_range( "Invalid vehicle id in chain" );
		}
		const auto& u = input.stack[ static_cast< size_t >( vid - 1 ) ];
		const auto& def = specs[ static_cast< size_t >( vid - 1 ) ];

		if ( ( att.plan == TacticalUnitPlan::Probe && def.plan != TacticalUnitPlan::Probe ) || ( input.site == DefenderSite::Ocean && def.triad == CombatTriad::Land ) ) {
			out.visits.push_back( BestDefenderVisit{
				.vehicle = vid,
				.strengths = std::nullopt,
				.score = std::nullopt,
				.leader = std::nullopt,
			} );
			continue;
		}

		TacticalStrengthInput req{};
		req.attacker = att;
		req.defender = def;
		req.terrain = TacticalTerrainKind::Clear;
		req.bunker = has_bunker;
		req.base_population = has_base ? 4 : 0;
		req.rules = rules;
		req.allow_artillery_duel = true;
		req.allow_air_dogfight = true;

		const auto str = EvaluateTacticalStrength( req );
		const int os = str.strengths[ 0 ];
		const int ds = str.strengths[ 1 ];
		const int max_hp = 10 * def.reactor;
		const int hp = max_hp - u.damage;

		int score = 0;
		if ( att.plan == TacticalUnitPlan::Probe ) {
			score = ( ( vid == input.start ) ? 0x20000 : 0 ) + vid;
		}
		else {
			const bool def_can_art = ( ( def.abilities & TACTICAL_ABIL_HEAVY_ARTILLERY ) != 0 ) || ( def.triad == CombatTriad::Sea );
			const bool air_prio = ( att.triad == CombatTriad::Air && def.triad == CombatTriad::Air && ( ( def.abilities & TACTICAL_ABIL_SAM ) != 0 || ( ( att.abilities & TACTICAL_ABIL_SAM ) != 0 && !is_stationed ) ) );
			bool priority_bit = false;
			if ( input.prefer_artillery ) {
				priority_bit = def_can_art || air_prio;
			}
			else if ( has_airborne ) {
				priority_bit = air_prio;
			}
			else {
				priority_bit = air_prio || u.designated;
			}

			const int normalized = ( ( ds * hp / max_hp ) * base_off / os ) / 8 - def.weapon;
			score = ( priority_bit ? 0x40000000 : 0 ) + ( normalized << 15 ) + vid;
		}

		if ( score >= best_score ) {
			best_score = score;
			out.selected = vid;
		}

		out.visits.push_back( BestDefenderVisit{
			.vehicle = vid,
			.strengths = std::array< int, 2 >{ os, ds },
			.score = score,
			.leader = out.selected,
		} );
	}

	return out;
}

}// namespace game::backend::combat
