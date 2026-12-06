#include "game/backend/combat/BestDefenderRules.h"
#include "game/backend/combat/PlanetaryWeaponRules.h"
#include "game/backend/combat/TacticalPromotionRules.h"
#include "game/backend/combat/TacticalResolutionRules.h"
#include "game/backend/combat/TacticalStrengthRules.h"

#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace combat = game::backend::combat;

namespace {

int ReadInt( std::istringstream& input, const int minimum, const int maximum ) {
	int64_t value = 0;
	if ( !( input >> value ) || value < minimum || value > maximum ) {
		throw std::invalid_argument( "Invalid integer input" );
	}
	return static_cast< int >( value );
}

uint32_t ReadUint32( std::istringstream& input, const uint32_t allowed_mask = 0xFFFFFFFFu ) {
	uint64_t value = 0;
	if ( !( input >> value ) || value > 0xFFFFFFFFull || ( static_cast< uint32_t >( value ) & ~allowed_mask ) != 0u ) {
		throw std::invalid_argument( "Invalid uint32 input" );
	}
	return static_cast< uint32_t >( value );
}

bool ReadBool( std::istringstream& input ) {
	return ReadInt( input, 0, 1 ) != 0;
}

std::string ReadToken( std::istringstream& input ) {
	std::string token;
	if ( !( input >> token ) ) {
		throw std::invalid_argument( "Missing token input" );
	}
	return token;
}

combat::CombatTriad ParseTriad( const std::string& token ) {
	if ( token == "land" ) return combat::CombatTriad::Land;
	if ( token == "sea" ) return combat::CombatTriad::Sea;
	if ( token == "air" ) return combat::CombatTriad::Air;
	throw std::invalid_argument( "Unknown triad: " + token );
}

combat::DefenderProfile ParseDefenderProfile( const std::string& token ) {
	if ( token == "scout" ) return combat::DefenderProfile::Scout;
	if ( token == "garrison" ) return combat::DefenderProfile::Garrison;
	if ( token == "line" ) return combat::DefenderProfile::Line;
	if ( token == "rover" ) return combat::DefenderProfile::Rover;
	if ( token == "artillery" ) return combat::DefenderProfile::Artillery;
	if ( token == "trance" ) return combat::DefenderProfile::Trance;
	if ( token == "empath" ) return combat::DefenderProfile::Empath;
	if ( token == "jammer" ) return combat::DefenderProfile::Jammer;
	if ( token == "aaa" ) return combat::DefenderProfile::Aaa;
	if ( token == "psi" ) return combat::DefenderProfile::Psi;
	if ( token == "psi_armor" ) return combat::DefenderProfile::PsiArmor;
	if ( token == "foil" ) return combat::DefenderProfile::Foil;
	if ( token == "carrier" ) return combat::DefenderProfile::Carrier;
	if ( token == "jet" ) return combat::DefenderProfile::Jet;
	if ( token == "fighter" ) return combat::DefenderProfile::Fighter;
	if ( token == "fusion" ) return combat::DefenderProfile::Fusion;
	if ( token == "probe" ) return combat::DefenderProfile::Probe;
	throw std::invalid_argument( "Unknown defender profile: " + token );
}

combat::DefenderSite ParseDefenderSite( const std::string& token ) {
	if ( token == "land" ) return combat::DefenderSite::Land;
	if ( token == "airbase" ) return combat::DefenderSite::Airbase;
	if ( token == "bunker" ) return combat::DefenderSite::Bunker;
	if ( token == "land_base" ) return combat::DefenderSite::LandBase;
	if ( token == "ocean" ) return combat::DefenderSite::Ocean;
	if ( token == "sea_base" ) return combat::DefenderSite::SeaBase;
	throw std::invalid_argument( "Unknown defender site: " + token );
}

combat::PromotionHomeKind ParseHome( const std::string& token ) {
	if ( token == "none" ) return combat::PromotionHomeKind::None;
	if ( token == "plain" ) return combat::PromotionHomeKind::Plain;
	if ( token == "creche" ) return combat::PromotionHomeKind::Creche;
	if ( token == "riot" ) return combat::PromotionHomeKind::Riot;
	if ( token == "riot_creche" ) return combat::PromotionHomeKind::RiotCreche;
	throw std::invalid_argument( "Unknown promotion home: " + token );
}

combat::PromotionWeaponKind ParsePromoWeapon( const std::string& token ) {
	if ( token == "conventional" ) return combat::PromotionWeaponKind::Conventional;
	if ( token == "psi" ) return combat::PromotionWeaponKind::Psi;
	if ( token == "unarmed" ) return combat::PromotionWeaponKind::Unarmed;
	throw std::invalid_argument( "Unknown promotion weapon: " + token );
}

combat::PromotionPlanKind ParsePromoPlan( const std::string& token ) {
	if ( token == "combat" ) return combat::PromotionPlanKind::Combat;
	if ( token == "transport" ) return combat::PromotionPlanKind::Transport;
	if ( token == "colony" ) return combat::PromotionPlanKind::Colony;
	if ( token == "artifact" ) return combat::PromotionPlanKind::Artifact;
	throw std::invalid_argument( "Unknown promotion plan: " + token );
}

combat::PromotionProjectOwner ParseProjectOwner( const std::string& token ) {
	if ( token == "absent" ) return combat::PromotionProjectOwner::Absent;
	if ( token == "own" ) return combat::PromotionProjectOwner::Own;
	if ( token == "rival" ) return combat::PromotionProjectOwner::Rival;
	throw std::invalid_argument( "Unknown project owner: " + token );
}

combat::RetreatChassis ParseRetreatChassis( const std::string& token ) {
	if ( token == "infantry" ) return combat::RetreatChassis::Infantry;
	if ( token == "speeder" ) return combat::RetreatChassis::Speeder;
	if ( token == "hovertank" ) return combat::RetreatChassis::Hovertank;
	if ( token == "foil" ) return combat::RetreatChassis::Foil;
	if ( token == "cruiser" ) return combat::RetreatChassis::Cruiser;
	if ( token == "needlejet" ) return combat::RetreatChassis::Needlejet;
	throw std::invalid_argument( "Unknown retreat chassis: " + token );
}

combat::ResolutionPlan ParseResolutionPlan( const std::string& token ) {
	if ( token == "combat" ) return combat::ResolutionPlan::Combat;
	if ( token == "former" ) return combat::ResolutionPlan::Former;
	if ( token == "probe" ) return combat::ResolutionPlan::Probe;
	if ( token == "colony" ) return combat::ResolutionPlan::Colony;
	if ( token == "supply" ) return combat::ResolutionPlan::Supply;
	if ( token == "artifact" ) return combat::ResolutionPlan::Artifact;
	throw std::invalid_argument( "Unknown resolution plan: " + token );
}

combat::PsiSource ParsePsiSource( const std::string& token ) {
	if ( token == "none" ) return combat::PsiSource::None;
	if ( token == "weapon" ) return combat::PsiSource::Weapon;
	if ( token == "armor" ) return combat::PsiSource::Armor;
	throw std::invalid_argument( "Unknown psi_source: " + token );
}

const char* TerrainLabelName( const combat::TerrainLabel label ) {
	switch ( label ) {
		case combat::TerrainLabel::Unchanged:
			return "unchanged";
		case combat::TerrainLabel::Rocky:
			return "rocky";
		case combat::TerrainLabel::Forest:
			return "forest";
		case combat::TerrainLabel::Fungus:
			return "fungus";
	}
	throw std::logic_error( "Invalid TerrainLabel" );
}

void WriteTacticalModifiersJson( std::ostringstream& out, const std::vector< combat::TacticalModifier >& mods ) {
	out << '[';
	for ( size_t i = 0; i < mods.size(); ++i ) {
		if ( i > 0 ) out << ',';
		out << "{\"label\":\"" << combat::TacticalModifierLabelName( mods[ i ].label )
			<< "\",\"percent\":" << mods[ i ].percent << '}';
	}
	out << ']';
}

void WriteDiplomacySummaryJson( std::ostringstream& out, const combat::AtrocityDiplomacySummary& d ) {
	out << "{\"atrocities\":" << d.atrocities
		<< ",\"blemishes\":" << d.blemishes
		<< ",\"major_atrocities\":" << d.major_atrocities
		<< ",\"notice_turns_slot\":" << d.notice_turns_slot
		<< ",\"reputation\":" << d.reputation
		<< ",\"sanctions\":" << d.sanctions
		<< ",\"victim_agenda\":" << d.victim_agenda
		<< ",\"victim_player_flags\":" << d.victim_player_flags
		<< ",\"victim_status\":" << d.victim_status << '}';
}

combat::TacticalUnitSpec ReadTacticalUnitSpec( std::istringstream& input, const bool is_wild ) {
	combat::TacticalUnitSpec u{};
	const auto chassis = ReadToken( input );
	if ( chassis == "infantry" ) {
		u.triad = combat::CombatTriad::Land;
		u.speed = 1;
	}
	else if ( chassis == "rover" ) {
		u.triad = combat::CombatTriad::Land;
		u.speed = 2;
	}
	else if ( chassis == "foil" ) {
		u.triad = combat::CombatTriad::Sea;
		u.speed = 4;
	}
	else if ( chassis == "jet" ) {
		u.triad = combat::CombatTriad::Air;
		u.speed = 8;
	}
	else
		throw std::invalid_argument( "Unknown chassis: " + chassis );

	const auto weapon = ReadToken( input );
	if ( weapon == "conventional" ) { u.weapon = 4; }
	else if ( weapon == "psi" ) { u.weapon = -1; }
	else if ( weapon == "resonance_laser" ) {
		u.weapon = 6;
		u.resonance_weapon = true;
	}
	else if ( weapon == "resonance_bolt" ) {
		u.weapon = 12;
		u.resonance_weapon = true;
	}
	else
		throw std::invalid_argument( "Unknown weapon: " + weapon );

	const auto armor = ReadToken( input );
	if ( armor == "conventional" ) { u.armor = 2; }
	else if ( armor == "psi" ) { u.armor = -1; }
	else if ( armor == "resonance_3" ) {
		u.armor = 3;
		u.resonance_armor = true;
	}
	else if ( armor == "resonance_8" ) {
		u.armor = 8;
		u.resonance_armor = true;
	}
	else
		throw std::invalid_argument( "Unknown armor: " + armor );

	u.reactor = ReadInt( input, 1, 4 );
	u.morale = ReadInt( input, 0, 6 );
	u.social_morale = ReadInt( input, -4, 4 );
	u.faction_psi = ReadInt( input, -100, 100 );
	u.planet = ReadInt( input, -4, 4 );
	u.altitude = ReadInt( input, 0, 7 );
	u.abilities = ReadUint32( input, 0xFFFu );
	u.is_wild = is_wild;
	return u;
}

combat::ResolutionUnit ReadResolutionUnit( std::istringstream& input ) {
	combat::ResolutionUnit u{};
	u.triad = ParseTriad( ReadToken( input ) );
	u.plan = ParseResolutionPlan( ReadToken( input ) );
	u.reactor = ReadInt( input, 1, 4 );
	u.damage = ReadInt( input, 0, 10 * u.reactor - 1 );
	return u;
}

std::string EvaluateLine( std::istringstream& input ) {
	const auto op = ReadToken( input );
	std::ostringstream out;

	if ( op == "tactical_strength" ) {
		combat::TacticalStrengthInput req{};
		const auto wild = ReadToken( input );
		bool att_wild = false;
		bool def_wild = false;
		if ( wild == "attacker" ) att_wild = true;
		else if ( wild == "defender" )
			def_wild = true;
		else if ( wild != "none" )
			throw std::invalid_argument( "Unknown wild: " + wild );

		req.attacker = ReadTacticalUnitSpec( input, att_wild );
		req.defender = ReadTacticalUnitSpec( input, def_wild );

		const auto terr = ReadToken( input );
		if ( terr == "clear" ) req.terrain = combat::TacticalTerrainKind::Clear;
		else if ( terr == "forest" )
			req.terrain = combat::TacticalTerrainKind::Forest;
		else if ( terr == "rocky" )
			req.terrain = combat::TacticalTerrainKind::Rocky;
		else if ( terr == "fungus" )
			req.terrain = combat::TacticalTerrainKind::Fungus;
		else
			throw std::invalid_argument( "Unknown terrain: " + terr );

		req.bunker = ReadBool( input );
		req.sensor = ReadBool( input );
		req.base_population = ReadInt( input, 0, 100 );
		req.facilities = ReadUint32( input, 0x3Fu );

		const auto proj = ReadToken( input );
		if ( proj == "none" ) req.project = combat::TacticalProject::None;
		else if ( proj == "dream_twister" )
			req.project = combat::TacticalProject::DreamTwister;
		else if ( proj == "neural_amplifier" )
			req.project = combat::TacticalProject::NeuralAmplifier;
		else if ( proj == "pholus_mutagen" )
			req.project = combat::TacticalProject::PholusMutagen;
		else if ( proj == "defense_force" )
			req.project = combat::TacticalProject::DefenseForce;
		else
			throw std::invalid_argument( "Unknown project: " + proj );

		req.fanatic = ReadBool( input );
		req.rules.elevation_percent = ReadInt( input, 0, 100 );
		req.turn = ReadInt( input, 0, 10000 );
		req.difficulty = ReadInt( input, 0, 5 );

		const auto mode = ReadToken( input );
		if ( mode == "direct" ) req.mode = combat::TacticalCombatMode::Direct;
		else if ( mode == "intercept" )
			req.mode = combat::TacticalCombatMode::Intercept;
		else if ( mode == "air_defense" )
			req.mode = combat::TacticalCombatMode::AirDefense;
		else if ( mode == "air_defense_intercept" )
			req.mode = combat::TacticalCombatMode::AirDefenseIntercept;
		else
			throw std::invalid_argument( "Unknown combat mode: " + mode );

		const auto res = combat::EvaluateTacticalStrength( req );
		out << "{\"battle_state\":[" << res.battle_state[ 0 ] << ',' << res.battle_state[ 1 ]
			<< "],\"modifiers\":{\"attacker\":";
		WriteTacticalModifiersJson( out, res.attacker_modifiers );
		out << ",\"defender\":";
		WriteTacticalModifiersJson( out, res.defender_modifiers );
		out << "},\"morale\":[" << res.morale[ 0 ] << ',' << res.morale[ 1 ]
			<< "],\"strengths\":[" << res.strengths[ 0 ] << ',' << res.strengths[ 1 ]
			<< "],\"terrain_label\":";
		if ( res.terrain_label.has_value() ) {
			out << '"' << TerrainLabelName( *res.terrain_label ) << '"';
		}
		else {
			out << "null";
		}
		out << '}';
		return out.str();
	}

	if ( op == "best_defender" ) {
		combat::BestDefenderInput req{};
		req.site = ParseDefenderSite( ReadToken( input ) );
		req.prefer_artillery = ReadBool( input );
		req.start = ReadInt( input, 1, 3 );
		req.attacker.profile = ParseDefenderProfile( ReadToken( input ) );
		req.attacker.morale = ReadInt( input, 0, 6 );
		req.attacker.damage = ReadInt( input, 0, 39 );
		req.attacker.designated = ReadBool( input );

		const int n = ReadInt( input, 1, 3 );
		req.stack.reserve( static_cast< size_t >( n ) );
		for ( int i = 0; i < n; ++i ) {
			combat::DefenderUnitInput u{};
			u.profile = ParseDefenderProfile( ReadToken( input ) );
			u.morale = ReadInt( input, 0, 6 );
			u.damage = ReadInt( input, 0, 39 );
			u.designated = ReadBool( input );
			req.stack.push_back( u );
		}
		req.chain.reserve( static_cast< size_t >( n ) );
		for ( int i = 0; i < n; ++i ) {
			req.chain.push_back( ReadInt( input, 1, n ) );
		}

		const auto res = combat::EvaluateBestDefender( req );
		out << "{\"selected\":" << res.selected << ",\"visits\":[";
		for ( size_t i = 0; i < res.visits.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& v = res.visits[ i ];
			out << "{\"leader\":";
			if ( v.leader.has_value() ) out << *v.leader;
			else
				out << "null";
			out << ",\"score\":";
			if ( v.score.has_value() ) out << *v.score;
			else
				out << "null";
			out << ",\"strengths\":";
			if ( v.strengths.has_value() ) {
				out << '[' << ( *v.strengths )[ 0 ] << ',' << ( *v.strengths )[ 1 ] << ']';
			}
			else {
				out << "null";
			}
			out << ",\"vehicle\":" << v.vehicle << '}';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "promo_promote" ) {
		combat::PromoteInput req{};
		req.morale = ReadInt( input, 0, 6 );
		req.social = ReadInt( input, -4, 4 );
		req.faction_morale = ReadInt( input, -3, 3 );
		req.home = ParseHome( ReadToken( input ) );
		req.weapon = ParsePromoWeapon( ReadToken( input ) );
		req.plan = ParsePromoPlan( ReadToken( input ) );
		req.missile = ReadBool( input );
		req.armor = ReadInt( input, 1, 99 );
		req.command_nexus = ParseProjectOwner( ReadToken( input ) );
		req.citizens_defense = ParseProjectOwner( ReadToken( input ) );
		req.seed = ReadUint32( input );

		const auto res = combat::EvaluatePromote( req );
		out << "{\"damage\":" << res.damage
			<< ",\"effective_after\":" << res.effective_after
			<< ",\"effective_before\":" << res.effective_before
			<< ",\"morale\":" << res.morale
			<< ",\"movement_spent\":" << res.movement_spent
			<< ",\"seed_after\":" << res.seed_after
			<< ",\"state\":" << res.state << '}';
		return out.str();
	}

	if ( op == "promo_monolith" ) {
		combat::MonolithInput req{};
		req.morale = ReadInt( input, 0, 6 );
		req.social = ReadInt( input, -4, 4 );
		req.faction_morale = ReadInt( input, -3, 3 );
		req.home = ParseHome( ReadToken( input ) );
		req.weapon = ParsePromoWeapon( ReadToken( input ) );
		req.already_upgraded = ReadBool( input );
		req.damage = ReadInt( input, 0, 9 );
		req.visited = ReadBool( input );
		req.turn = ReadInt( input, 0, 10000 );
		req.seed = ReadUint32( input );

		const auto res = combat::EvaluateMonolith( req );
		out << "{\"damage\":" << res.damage
			<< ",\"effective_after\":" << res.effective_after
			<< ",\"effective_before\":" << res.effective_before
			<< ",\"morale\":" << res.morale
			<< ",\"movement_spent\":" << res.movement_spent
			<< ",\"owner_view_items\":" << res.owner_view_items
			<< ",\"seed_after\":" << res.seed_after
			<< ",\"state\":" << res.state
			<< ",\"tile_items\":" << res.tile_items
			<< ",\"want_after\":" << res.want_after
			<< ",\"want_before\":" << res.want_before << '}';
		return out.str();
	}

	if ( op == "promo_retreat" ) {
		combat::RetreatInput req{};
		req.attacker = ParseRetreatChassis( ReadToken( input ) );
		req.defender = ParseRetreatChassis( ReadToken( input ) );
		req.reactor = ReadInt( input, 1, 4 );
		req.damage = ReadInt( input, 0, 10 * req.reactor - 1 );
		req.weapon = ParsePromoWeapon( ReadToken( input ) );
		req.hold = ReadBool( input );
		req.state_40 = ReadBool( input );
		req.jammer = ReadBool( input );
		req.wave = ReadBool( input );
		const auto terr = ReadToken( input );
		if ( terr == "open" ) req.terrain = combat::RetreatTerrain::Open;
		else if ( terr == "base" )
			req.terrain = combat::RetreatTerrain::Base;
		else if ( terr == "bunker" )
			req.terrain = combat::RetreatTerrain::Bunker;
		else if ( terr == "airbase" )
			req.terrain = combat::RetreatTerrain::Airbase;
		else
			throw std::invalid_argument( "Unknown retreat terrain: " + terr );
		req.stack_size = ReadInt( input, 1, 3 );
		req.combat_type = ReadInt( input, 0, 3 );

		const auto res = combat::EvaluateRetreat( req );
		out << "{\"attacker_speed\":" << res.attacker_speed
			<< ",\"defender_speed\":" << res.defender_speed
			<< ",\"withdrawal_damage_countdown\":" << res.withdrawal_damage_countdown << '}';
		return out.str();
	}

	if ( op == "promo_withdrawal" ) {
		combat::WithdrawalInput req{};
		req.defender = ParseRetreatChassis( ReadToken( input ) );
		req.damage = ReadInt( input, 0, 9 );
		req.offense_strength = ReadInt( input, 1, 100000 );
		req.defense_strength = ReadInt( input, 1, 100000 );
		const auto obs = ReadToken( input );
		if ( obs == "water" ) req.obstacle = combat::WithdrawalObstacle::Water;
		else if ( obs == "supply_pod" )
			req.obstacle = combat::WithdrawalObstacle::SupplyPod;
		else if ( obs == "fungus" )
			req.obstacle = combat::WithdrawalObstacle::Fungus;
		else
			throw std::invalid_argument( "Unknown obstacle: " + obs );
		req.blocked = ReadInt( input, 0, 7 );
		req.seed = ReadUint32( input );

		const auto res = combat::EvaluateWithdrawal( req );
		out << "{\"checkpoint\":\""
			<< ( res.checkpoint == combat::WithdrawalCheckpoint::AfterRelocation ? "after_relocation" : "zero_hit_points" )
			<< "\",\"defender_moved\":" << res.defender_moved
			<< ",\"initial_countdown\":" << res.initial_countdown
			<< ",\"occupied_tiles\":[";
		for ( size_t i = 0; i < res.occupied_tiles.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << '[' << res.occupied_tiles[ i ][ 0 ] << ',' << res.occupied_tiles[ i ][ 1 ]
				<< ',' << res.occupied_tiles[ i ][ 2 ] << ']';
		}
		out << "],\"rounds\":[";
		for ( size_t i = 0; i < res.rounds.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << '[' << res.rounds[ i ][ 0 ] << ',' << res.rounds[ i ][ 1 ] << ']';
		}
		out << "],\"seed_after\":" << res.seed_after << ",\"units\":[";
		for ( size_t i = 0; i < 2; ++i ) {
			if ( i > 0 ) out << ',';
			const auto& u = res.units[ i ];
			out << "{\"damage\":" << u.damage
				<< ",\"links\":[" << u.links[ 0 ] << ',' << u.links[ 1 ]
				<< "],\"position\":[" << u.position[ 0 ] << ',' << u.position[ 1 ] << "]}";
		}
		out << "]}";
		return out.str();
	}

	if ( op == "promo_stack_order" ) {
		combat::StackOrderInput req{};
		const int n = ReadInt( input, 1, 4 );
		req.order.reserve( static_cast< size_t >( n ) );
		for ( int i = 0; i < n; ++i ) {
			req.order.push_back( ReadInt( input, 0, n - 1 ) );
		}
		req.selected = ReadInt( input, 0, n - 1 );

		const auto res = combat::EvaluateStackOrder( req );
		out << "{\"lift\":[" << res.lift[ 0 ] << ',' << res.lift[ 1 ] << ',' << res.lift[ 2 ]
			<< "],\"tile_items\":" << res.tile_items
			<< ",\"tile_owner\":" << res.tile_owner
			<< ",\"units\":[";
		for ( size_t i = 0; i < res.units.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& u = res.units[ i ];
			out << "{\"links\":[" << u.links[ 0 ] << ',' << u.links[ 1 ]
				<< "],\"morale\":" << u.morale
				<< ",\"position\":[" << u.position[ 0 ] << ',' << u.position[ 1 ] << "]}";
		}
		out << "]}";
		return out.str();
	}

	if ( op == "res_round" ) {
		combat::RoundInput req{};
		req.attacker = ReadResolutionUnit( input );
		req.defender = ReadResolutionUnit( input );
		req.offense = ReadInt( input, 1, 100000 );
		req.defense = ReadInt( input, 1, 100000 );
		req.psi_source = ParsePsiSource( ReadToken( input ) );
		req.seed = ReadUint32( input );

		const auto res = combat::EvaluateRound( req );
		out << "{\"damage_after\":[" << res.damage_after[ 0 ] << ',' << res.damage_after[ 1 ]
			<< "],\"damage_weights\":[" << res.damage_weights[ 0 ] << ',' << res.damage_weights[ 1 ]
			<< "],\"displayed_odds\":[" << res.displayed_odds[ 0 ] << ',' << res.displayed_odds[ 1 ]
			<< "],\"hit_points\":[" << res.hit_points[ 0 ] << ',' << res.hit_points[ 1 ]
			<< "],\"rng_state\":" << res.rng_state << '}';
		return out.str();
	}

	if ( op == "res_bombard" ) {
		combat::BombardInput req{};
		req.defender = ReadResolutionUnit( input );
		const auto site = ReadToken( input );
		if ( site == "clear" ) req.site = combat::BombardSite::Clear;
		else if ( site == "bunker" )
			req.site = combat::BombardSite::Bunker;
		else if ( site == "base" )
			req.site = combat::BombardSite::Base;
		else
			throw std::invalid_argument( "Unknown bombard site: " + site );
		req.caps[ 0 ] = ReadInt( input, 0, 100 );
		req.caps[ 1 ] = ReadInt( input, 0, 100 );
		req.caps[ 2 ] = ReadInt( input, 0, 100 );
		req.offense = ReadInt( input, 1, 100000 );
		req.defense = ReadInt( input, 1, 100000 );
		req.seed = ReadUint32( input );

		const auto res = combat::EvaluateBombard( req );
		out << "{\"applied_damage\":" << res.applied_damage
			<< ",\"damage_after\":" << res.damage_after
			<< ",\"minimum_hp\":" << res.minimum_hp
			<< ",\"rng_state\":" << res.rng_state
			<< ",\"rolled_damage\":" << res.rolled_damage
			<< ",\"state\":" << res.state << '}';
		return out.str();
	}

	if ( op == "res_collateral" ) {
		combat::CollateralInput req{};
		req.attacker = ReadResolutionUnit( input );
		const int n = ReadInt( input, 1, 16 );
		req.stack.reserve( static_cast< size_t >( n ) );
		for ( int i = 0; i < n; ++i ) {
			req.stack.push_back( ReadResolutionUnit( input ) );
		}
		req.primary = ReadInt( input, 1, n );
		const auto site = ReadToken( input );
		if ( site == "land" ) req.site = combat::CollateralSite::Land;
		else if ( site == "ocean" )
			req.site = combat::CollateralSite::Ocean;
		else if ( site == "sea_base" )
			req.site = combat::CollateralSite::SeaBase;
		else
			throw std::invalid_argument( "Unknown collateral site: " + site );
		req.psi_source = ParsePsiSource( ReadToken( input ) );
		req.owner = ReadInt( input, 0, 7 );

		const auto res = combat::EvaluateCollateral( req );
		out << "{\"casualty_decisions\":[";
		for ( size_t i = 0; i < res.battle_kill.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << '"' << ( res.battle_kill[ i ] ? "battle_kill" : "keep" ) << '"';
		}
		out << "],\"damage_after\":[";
		for ( size_t i = 0; i < res.damage_after.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << res.damage_after[ i ];
		}
		out << "],\"damaged_count\":" << res.damaged_count
			<< ",\"stack_disposition\":\"" << ( res.wipe_stack ? "wipe" : "keep" )
			<< "\",\"state_after\":[";
		for ( size_t i = 0; i < res.state_after.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << res.state_after[ i ];
		}
		out << "],\"visited\":[";
		for ( size_t i = 0; i < res.visited.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << res.visited[ i ];
		}
		out << "]}";
		return out.str();
	}

	if ( op == "res_base" ) {
		combat::BaseAssaultInput req{};
		req.population = ReadInt( input, 1, 100 );
		req.gas = ReadBool( input );
		const auto prot = ReadToken( input );
		if ( prot == "none" ) req.protection = combat::BaseProtection::None;
		else if ( prot == "perimeter" )
			req.protection = combat::BaseProtection::Perimeter;
		else if ( prot == "tachyon" )
			req.protection = combat::BaseProtection::Tachyon;
		else if ( prot == "citizens" )
			req.protection = combat::BaseProtection::Citizens;
		else
			throw std::invalid_argument( "Unknown base protection: " + prot );
		req.objective = ReadBool( input );
		req.occupied = ReadBool( input );
		req.launch_water = ReadBool( input );
		req.difficulty = ReadInt( input, 0, 5 );

		const auto res = combat::EvaluateBaseAssault( req );
		const char* next_str = ( res.next_action == combat::BaseNextAction::BaseKill ) ? "base_kill"
			: ( res.next_action == combat::BaseNextAction::SpotBase )                  ? "spot_base"
																					   : "continue";
		out << "{\"intel_for_attacker\":" << res.intel_for_attacker
			<< ",\"next_action\":\"" << next_str
			<< "\",\"population_after\":" << res.population_after
			<< ",\"state\":" << res.state << '}';
		return out.str();
	}

	if ( op == "res_adjust" ) {
		combat::AdjustInput req{};
		req.attacker_owner = ReadInt( input, 0, 7 );
		req.defender_owner = ReadInt( input, 0, 7 );
		req.former = ReadBool( input );
		req.visible = ReadBool( input );
		const auto human = ReadToken( input );
		if ( human == "neither" ) req.human = combat::HumanSide::Neither;
		else if ( human == "attacker" )
			req.human = combat::HumanSide::Attacker;
		else if ( human == "defender" )
			req.human = combat::HumanSide::Defender;
		else
			throw std::invalid_argument( "Unknown human side: " + human );
		req.difficulty = ReadInt( input, 0, 5 );
		req.turn = ReadInt( input, 0, 10000 );
		req.base = ReadBool( input );
		req.hq = ReadBool( input );
		req.bases = ReadInt( input, 0, 100 );
		req.gas = ReadBool( input );
		req.offense = ReadInt( input, 1, 100000 );
		req.defense = ReadInt( input, 1, 100000 );

		const auto res = combat::EvaluateAdjust( req );
		out << "{\"after_gas\":" << res.after_gas << ",\"atrocity_arguments\":[";
		for ( size_t i = 0; i < res.atrocity_arguments.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << res.atrocity_arguments[ i ];
		}
		out << "],\"final_strengths\":[" << res.final_strengths[ 0 ] << ',' << res.final_strengths[ 1 ]
			<< "],\"modifier\":\"" << res.modifier
			<< "\",\"modifier_percent\":" << res.modifier_percent << '}';
		return out.str();
	}

	if ( op == "res_gas_decision" ) {
		combat::GasDecisionInput req{};
		req.ability = ReadBool( input );
		const auto pol = ReadToken( input );
		if ( pol == "neutral" ) req.policy = combat::GasPolicy::Neutral;
		else if ( pol == "retaliation" )
			req.policy = combat::GasPolicy::Retaliation;
		else if ( pol == "revenge" )
			req.policy = combat::GasPolicy::Revenge;
		else if ( pol == "vendetta" )
			req.policy = combat::GasPolicy::Vendetta;
		else if ( pol == "wanton" )
			req.policy = combat::GasPolicy::Wanton;
		else
			throw std::invalid_argument( "Unknown gas policy: " + pol );
		req.weapon_psi = ReadBool( input );
		req.armor_psi = ReadBool( input );
		req.base = ReadBool( input );
		req.repealed = ReadBool( input );
		req.apply = ReadBool( input );

		const auto res = combat::EvaluateGasDecision( req );
		out << "{\"activated\":" << res.activated << ",\"atrocity_arguments\":[";
		for ( size_t i = 0; i < res.atrocity_arguments.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << res.atrocity_arguments[ i ];
		}
		out << ']';
		if ( res.diplomacy_after.has_value() ) {
			out << ",\"diplomacy_after\":";
			WriteDiplomacySummaryJson( out, *res.diplomacy_after );
		}
		out << ",\"offense\":" << res.offense << ",\"state\":" << res.state << '}';
		return out.str();
	}

	if ( op == "res_air_battle" ) {
		combat::AirBattleInput req{};
		req.attacker = ParseDefenderProfile( ReadToken( input ) );
		const int n = ReadInt( input, 1, 3 );
		req.defenders.reserve( static_cast< size_t >( n ) );
		for ( int i = 0; i < n; ++i ) {
			req.defenders.push_back( ParseDefenderProfile( ReadToken( input ) ) );
		}
		req.site = ParseDefenderSite( ReadToken( input ) );
		req.damage = ReadInt( input, 0, 39 );
		req.morale = ReadInt( input, 0, 6 );
		req.seed = ReadUint32( input );

		const auto res = combat::EvaluateAirBattle( req );
		out << "{\"damage_weights\":[" << res.damage_weights[ 0 ] << ',' << res.damage_weights[ 1 ]
			<< "],\"defender_slot\":" << res.defender_slot
			<< ",\"evaluation_score\":" << res.evaluation_score
			<< ",\"mode\":" << res.mode
			<< ",\"raw_strengths\":[" << res.raw_strengths[ 0 ] << ',' << res.raw_strengths[ 1 ]
			<< "],\"rng_state\":" << res.rng_state
			<< ",\"round_damage\":[";
		for ( size_t i = 0; i < res.round_damage.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << '[' << res.round_damage[ i ][ 0 ] << ',' << res.round_damage[ i ][ 1 ] << ']';
		}
		out << "]}";
		return out.str();
	}

	if ( op == "res_elimination" ) {
		combat::EliminationInput req{};
		const auto oper = ReadToken( input );
		if ( oper == "unit" ) req.operation = combat::EliminationOperation::Unit;
		else if ( oper == "stack" )
			req.operation = combat::EliminationOperation::Stack;
		else
			throw std::invalid_argument( "Unknown elimination operation: " + oper );

		const auto lay = ReadToken( input );
		if ( lay == "attacker_first" ) req.layout = combat::EliminationLayout::AttackerFirst;
		else if ( lay == "interleaved" )
			req.layout = combat::EliminationLayout::Interleaved;
		else if ( lay == "attacker_last" )
			req.layout = combat::EliminationLayout::AttackerLast;
		else
			throw std::invalid_argument( "Unknown elimination layout: " + lay );

		const int n = ReadInt( input, 1, 5 );
		req.profiles.reserve( static_cast< size_t >( n ) );
		for ( int i = 0; i < n; ++i ) {
			const auto p = ReadToken( input );
			if ( p == "combat" ) req.profiles.push_back( combat::EliminationProfile::Combat );
			else if ( p == "former" )
				req.profiles.push_back( combat::EliminationProfile::Former );
			else if ( p == "probe" )
				req.profiles.push_back( combat::EliminationProfile::Probe );
			else if ( p == "native" )
				req.profiles.push_back( combat::EliminationProfile::Native );
			else
				throw std::invalid_argument( "Unknown elimination profile: " + p );
		}
		req.target = ReadInt( input, 0, n - 1 );
		req.reverse = ReadBool( input );
		req.turn = ReadInt( input, 0, 10000 );

		const auto res = combat::EvaluateElimination( req );
		const auto write_mat = [ & ]( const std::array< std::vector< int >, 3 >& m ) {
			out << '[';
			for ( size_t f = 0; f < 3; ++f ) {
				if ( f > 0 ) out << ',';
				out << '[';
				for ( size_t j = 0; j < m[ f ].size(); ++j ) {
					if ( j > 0 ) out << ',';
					out << m[ f ][ j ];
				}
				out << ']';
			}
			out << ']';
		};
		out << "{\"active\":";
		write_mat( res.active );
		out << ",\"combat_totals\":[" << res.combat_totals[ 0 ] << ',' << res.combat_totals[ 1 ] << ',' << res.combat_totals[ 2 ]
			<< "],\"counters\":[" << res.counters[ 0 ] << ',' << res.counters[ 1 ] << ',' << res.counters[ 2 ]
			<< "],\"lost\":";
		write_mat( res.lost );
		out << ",\"removal_order\":[";
		for ( size_t i = 0; i < res.removal_order.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << res.removal_order[ i ];
		}
		out << "],\"selected_ids\":[" << res.selected_ids[ 0 ] << ',' << res.selected_ids[ 1 ] << ','
			<< res.selected_ids[ 2 ] << ',' << res.selected_ids[ 3 ] << ',' << res.selected_ids[ 4 ]
			<< "],\"single_kill_result\":";
		if ( res.single_kill_result.has_value() ) out << *res.single_kill_result;
		else
			out << "null";
		out << ",\"survivors\":[";
		for ( size_t i = 0; i < res.survivors.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& s = res.survivors[ i ];
			out << "{\"faction\":" << s.faction
				<< ",\"next\":" << s.next
				<< ",\"original_slot\":" << s.original_slot
				<< ",\"previous\":" << s.previous
				<< ",\"xy\":[" << s.xy[ 0 ] << ',' << s.xy[ 1 ] << "]}";
		}
		out << "],\"tile_items\":[" << res.tile_items[ 0 ] << ',' << res.tile_items[ 1 ] << ',' << res.tile_items[ 2 ]
			<< "],\"vehicle_count\":" << res.vehicle_count << '}';
		return out.str();
	}

	if ( op == "res_amphibious" ) {
		combat::AmphibiousInput req{};
		const auto gate = ReadToken( input );
		if ( gate == "destination" ) req.gate = combat::AmphibiousGate::Destination;
		else if ( gate == "origin" )
			req.gate = combat::AmphibiousGate::Origin;
		else
			throw std::invalid_argument( "Unknown amphibious gate: " + gate );
		req.origin_altitude = ReadInt( input, 0, 7 );
		req.target_altitude = ReadInt( input, 0, 7 );
		req.source_base = ReadBool( input );
		req.target_base = ReadBool( input );
		const auto plan = ReadToken( input );
		if ( plan == "combat" ) req.plan = combat::TacticalUnitPlan::Combat;
		else if ( plan == "probe" )
			req.plan = combat::TacticalUnitPlan::Probe;
		else
			throw std::invalid_argument( "Unknown amphibious plan: " + plan );
		req.pods = ReadBool( input );
		const auto fb = ReadToken( input );
		if ( fb == "local" ) req.feedback = combat::AmphibiousFeedback::Local;
		else if ( fb == "remote" )
			req.feedback = combat::AmphibiousFeedback::Remote;
		else if ( fb == "quiet" )
			req.feedback = combat::AmphibiousFeedback::Quiet;
		else
			throw std::invalid_argument( "Unknown feedback: " + fb );

		const auto res = combat::EvaluateAmphibious( req );
		out << "{\"decision\":\"" << ( res.allow ? "continue" : "deny" ) << "\",\"message\":";
		if ( res.message.has_value() ) out << '"' << *res.message << '"';
		else
			out << "null";
		out << ",\"source_water\":" << res.source_water
			<< ",\"substitution\":\"" << res.substitution
			<< "\",\"target_base_slot\":" << res.target_base_slot
			<< ",\"target_water\":" << res.target_water
			<< ",\"triad\":" << res.triad << '}';
		return out.str();
	}

	if ( op == "plan_interception" ) {
		combat::InterceptionInput req{};
		req.pods = ReadInt( input, 0, 100 );
		req.used = ReadInt( input, 0, 100 );
		const auto fl = ReadToken( input );
		if ( fl == "absent" ) req.flechette = combat::FlechettePlacement::Absent;
		else if ( fl == "target" )
			req.flechette = combat::FlechettePlacement::Target;
		else if ( fl == "neighbor" )
			req.flechette = combat::FlechettePlacement::Neighbor;
		else if ( fl == "edge" )
			req.flechette = combat::FlechettePlacement::Edge;
		else if ( fl == "other_side" )
			req.flechette = combat::FlechettePlacement::OtherSide;
		else if ( fl == "beyond" )
			req.flechette = combat::FlechettePlacement::Beyond;
		else
			throw std::invalid_argument( "Unknown flechette: " + fl );
		req.owner = ReadInt( input, 1, 7 );
		req.center[ 0 ] = ReadInt( input, 0, 15 );
		req.center[ 1 ] = ReadInt( input, 0, 15 );
		req.wrap = ReadBool( input );
		req.seed = ReadUint32( input );

		const auto res = combat::EvaluateInterception( req );
		out << "{\"attempts\":[";
		for ( size_t i = 0; i < res.attempts.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& a = res.attempts[ i ];
			const char* src = ( a.source == combat::InterceptionSource::Orbital ) ? "orbital"
				: ( a.source == combat::InterceptionSource::Flechette )           ? "flechette"
																				  : "orbital_sacrifice";
			out << '{';
			if ( a.remainder.has_value() ) {
				out << "\"remainder\":" << *a.remainder << ',';
			}
			out << "\"source\":\"" << src << "\"}";
		}
		out << "],\"intercepted\":" << ( res.intercepted ? "true" : "false" )
			<< ",\"pods_after\":" << res.pods_after
			<< ",\"rng_state\":" << res.rng_state
			<< ",\"used_after\":" << res.used_after << '}';
		return out.str();
	}

	if ( op == "plan_blast" ) {
		combat::BlastInput req{};
		req.reactor = ReadInt( input, 1, 4 );
		const auto plan = ReadToken( input );
		if ( plan == "buster" ) req.plan = combat::BlastPlan::Buster;
		else if ( plan == "conventional" )
			req.plan = combat::BlastPlan::Conventional;
		else
			throw std::invalid_argument( "Unknown blast plan: " + plan );
		req.center[ 0 ] = ReadInt( input, 0, 15 );
		req.center[ 1 ] = ReadInt( input, 0, 15 );
		req.wrap = ReadBool( input );
		const auto occ = ReadToken( input );
		if ( occ == "empty" ) req.occupant = combat::BlastOccupant::Empty;
		else if ( occ == "vehicle" )
			req.occupant = combat::BlastOccupant::Vehicle;
		else if ( occ == "base" )
			req.occupant = combat::BlastOccupant::Base;
		else
			throw std::invalid_argument( "Unknown blast occupant: " + occ );
		req.owner = ReadInt( input, 1, 7 );
		req.offset[ 0 ] = ReadInt( input, -16, 16 );
		req.offset[ 1 ] = ReadInt( input, -16, 16 );

		const auto res = combat::EvaluateBlast( req );
		const char* next_str = ( res.next_action == combat::BlastNextAction::BaseKill ) ? "base_kill"
			: ( res.next_action == combat::BlastNextAction::StackKill )                 ? "stack_kill"
																						: "sweep_complete";
		out << "{\"base_victim\":" << res.base_victim
			<< ",\"next_action\":\"" << next_str
			<< "\",\"radius\":" << res.radius
			<< ",\"search_positions\":" << res.search_positions
			<< ",\"target_slot\":";
		if ( res.target_slot.has_value() ) out << *res.target_slot;
		else
			out << "null";
		out << ",\"tiles_visited\":[";
		for ( size_t i = 0; i < res.tiles_visited.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << '[' << res.tiles_visited[ i ][ 0 ] << ',' << res.tiles_visited[ i ][ 1 ] << ']';
		}
		out << "],\"unit_victim\":" << res.unit_victim << '}';
		return out.str();
	}

	if ( op == "plan_atrocity" ) {
		combat::PlanetaryAtrocityInput req{};
		req.base_owner = ReadInt( input, -1, 7 );
		req.unit_owner = ReadInt( input, -1, 7 );
		req.prior_major = ReadInt( input, 0, 100 );
		req.repealed = ReadBool( input );
		req.difficulty = ReadInt( input, 0, 5 );

		const auto res = combat::EvaluatePlanetaryAtrocity( req );
		out << '{';
		if ( res.diplomacy_after.has_value() ) {
			out << "\"diplomacy_after\":";
			WriteDiplomacySummaryJson( out, *res.diplomacy_after );
			out << ',';
		}
		out << "\"dispatched_arguments\":[" << res.dispatched_arguments[ 0 ] << ',' << res.dispatched_arguments[ 1 ] << "]}";
		return out.str();
	}

	if ( op == "plan_crater" ) {
		combat::CraterInput req{};
		req.level = ReadInt( input, 0, 6 );
		req.surrounding = ReadInt( input, 0, 6 );
		req.steps = ReadInt( input, 0, 4 );
		req.center[ 0 ] = ReadInt( input, 0, 11 );
		req.center[ 1 ] = ReadInt( input, 0, 7 );
		req.wrap = ReadBool( input );
		req.seed = ReadUint32( input );

		const auto res = combat::EvaluateCrater( req );
		out << "{\"changed_tiles\":[";
		for ( size_t i = 0; i < res.changed_tiles.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& ct = res.changed_tiles[ i ];
			out << "{\"fields\":{";
			bool first = true;
			const auto comma = [ & ]() { if ( !first ) out << ','; first = false; };
			if ( ct.contour.has_value() ) {
				comma();
				out << "\"contour\":" << *ct.contour;
			}
			if ( ct.faction_items.has_value() ) {
				comma();
				out << "\"faction_items\":[";
				for ( size_t f = 0; f < 7; ++f ) {
					if ( f > 0 ) out << ',';
					out << ( *ct.faction_items )[ f ];
				}
				out << ']';
			}
			if ( ct.items.has_value() ) {
				comma();
				out << "\"items\":" << *ct.items;
			}
			if ( ct.landmark.has_value() ) {
				comma();
				out << "\"landmark\":" << *ct.landmark;
			}
			if ( ct.level.has_value() ) {
				comma();
				out << "\"level\":" << *ct.level;
			}
			if ( ct.rocky.has_value() ) {
				comma();
				out << "\"rocky\":" << *ct.rocky;
			}
			out << "},\"xy\":[" << ct.xy[ 0 ] << ',' << ct.xy[ 1 ] << "]}";
		}
		out << "],\"map_flags\":" << res.map_flags << ",\"passes\":[";
		for ( size_t i = 0; i < res.passes.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& p = res.passes[ i ];
			out << "{\"contour\":" << p.contour << ",\"level\":" << p.level << ",\"seed\":" << p.seed << '}';
		}
		out << "],\"planet_busting_active\":" << res.planet_busting_active
			<< ",\"seed\":" << res.seed << '}';
		return out.str();
	}

	throw std::invalid_argument( "Unknown tactical combat operation: " + op );
}

}// namespace

int main() {
	try {
		std::string line;
		while ( std::getline( std::cin, line ) ) {
			std::istringstream input( line );
			const auto result = EvaluateLine( input );
			std::string extra;
			if ( input >> extra ) {
				throw std::invalid_argument( "Trailing candidate tactical combat input" );
			}
			std::cout << result << '\n';
		}
		if ( !std::cin.eof() ) {
			throw std::invalid_argument( "Cannot read candidate tactical combat input" );
		}
	}
	catch ( const std::exception& error ) {
		std::cerr << error.what() << '\n';
		return 1;
	}
	return 0;
}
