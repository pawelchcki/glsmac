#pragma once

#include "game/backend/combat/TacticalStrengthRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace game::backend::combat {

// MSVCRT-compatible linear congruential RNG used by tactical combat,
// monolith checks, bombardment, air battles, and planetary defense rolls.
struct MsvcrtRng {
	uint32_t state = 0;

	uint32_t NextRaw() {
		state = state * 214013u + 2531011u;
		return ( state >> 16 ) & 0x7FFFu;
	}

	int NextBounded( const int bound ) {
		if ( bound <= 1 ) {
			return 0;
		}
		return static_cast< int >( NextRaw() % static_cast< uint32_t >( bound ) );
	}
};

// Victorious promotion, monolith use, withdrawal eligibility/relocation, and
// stack ordering for `combat.tactical_promotion.v1`.
enum class PromotionHomeKind {
	None = 0,
	Plain = 1,
	Creche = 2,
	Riot = 3,
	RiotCreche = 4,
};

enum class PromotionWeaponKind {
	Conventional = 0,
	Psi = 1,
	Unarmed = 2,
};

enum class PromotionPlanKind {
	Combat = 0,
	Transport = 1,
	Colony = 2,
	Artifact = 3,
};

enum class PromotionProjectOwner {
	Absent = 0,
	Own = 1,
	Rival = 2,
};

enum class RetreatChassis {
	Infantry = 0,
	Speeder = 1,
	Hovertank = 2,
	Foil = 3,
	Cruiser = 4,
	Needlejet = 5,
};

enum class RetreatTerrain {
	Open = 0,
	Base = 1,
	Bunker = 2,
	Airbase = 3,
};

enum class WithdrawalObstacle {
	Water = 0,
	SupplyPod = 1,
	Fungus = 2,
};

enum class WithdrawalCheckpoint {
	ZeroHitPoints = 0,
	AfterRelocation = 1,
};

struct PromoteInput {
	int morale = 0;        // 0..6
	int social = 0;        // -4..4
	int faction_morale = 0;// -3..3
	PromotionHomeKind home = PromotionHomeKind::None;
	PromotionWeaponKind weapon = PromotionWeaponKind::Conventional;
	PromotionPlanKind plan = PromotionPlanKind::Combat;
	bool missile = false;
	int armor = 1;// >= 1
	PromotionProjectOwner command_nexus = PromotionProjectOwner::Absent;
	PromotionProjectOwner citizens_defense = PromotionProjectOwner::Absent;
	uint32_t seed = 0;
};

struct PromoteOutput {
	int morale = 0;
	int effective_before = 0;
	int effective_after = 0;
	int damage = 0;
	int movement_spent = 0;
	uint32_t state = 0;
	uint32_t seed_after = 0;
};

struct MonolithInput {
	int morale = 0;        // 0..6
	int social = 0;        // -4..4
	int faction_morale = 0;// -3..3
	PromotionHomeKind home = PromotionHomeKind::None;
	PromotionWeaponKind weapon = PromotionWeaponKind::Conventional;
	bool already_upgraded = false;
	int damage = 0;// 0..9
	bool visited = false;
	int turn = 99;
	uint32_t seed = 0;
};

struct MonolithOutput {
	int morale = 0;
	int effective_before = 0;
	int effective_after = 0;
	int damage = 0;
	int movement_spent = 0;
	uint32_t state = 0;
	uint32_t tile_items = 0;
	uint32_t owner_view_items = 0;
	uint32_t seed_after = 0;
	int want_before = 0;
	int want_after = 0;
};

struct RetreatInput {
	RetreatChassis attacker = RetreatChassis::Infantry;
	RetreatChassis defender = RetreatChassis::Infantry;
	int reactor = 1;// 1..4
	int damage = 0; // 0 .. 10*reactor - 1
	PromotionWeaponKind weapon = PromotionWeaponKind::Conventional;
	bool hold = false;
	bool state_40 = false;
	bool jammer = false;
	bool wave = false;
	RetreatTerrain terrain = RetreatTerrain::Open;
	int stack_size = 1; // 1..3
	int combat_type = 0;// 0..3
};

struct RetreatOutput {
	int attacker_speed = 0;
	int defender_speed = 0;
	int withdrawal_damage_countdown = 0;
};

struct WithdrawalInput {
	RetreatChassis defender = RetreatChassis::Speeder;
	int damage = 0;          // 0..9
	int offense_strength = 1;// >= 1
	int defense_strength = 1;// >= 1
	WithdrawalObstacle obstacle = WithdrawalObstacle::Water;
	int blocked = 0;// 0..7 bitmask: 1=NE, 2=E, 4=SE
	uint32_t seed = 0;
};

struct WithdrawalUnitState {
	std::array< int, 2 > position = { 0, 0 };
	std::array< int, 2 > links = { -1, -1 };// [next, previous]
	int damage = 0;
};

struct WithdrawalOutput {
	WithdrawalCheckpoint checkpoint = WithdrawalCheckpoint::ZeroHitPoints;
	int initial_countdown = 0;
	int defender_moved = 0;
	std::vector< std::array< int, 2 > > rounds;
	std::array< WithdrawalUnitState, 2 > units;
	std::vector< std::array< int, 3 > > occupied_tiles;// [x, y, owner]
	uint32_t seed_after = 0;
};

struct StackOrderInput {
	std::vector< int > order;// permutation of 0..n-1 (1..4 elements)
	int selected = 0;        // 0..n-1
};

struct StackOrderUnit {
	std::array< int, 2 > position = { 0, 0 };
	std::array< int, 2 > links = { -1, -1 };// [next, previous]
	int morale = 0;
};

struct StackOrderOutput {
	std::array< int, 3 > lift = { -1, -1, -1 };
	uint32_t tile_items = 0x100002u;
	int tile_owner = 1;
	std::vector< StackOrderUnit > units;
};

constexpr int ComputeEffectiveUnitMorale(
	const int stored_morale,
	const int social,
	const int faction_morale,
	const PromotionHomeKind home,
	const PromotionWeaponKind weapon ) {
	if ( weapon == PromotionWeaponKind::Psi ) {
		return std::clamp( stored_morale, 0, 6 );
	}
	const bool has_creche = ( home == PromotionHomeKind::Creche || home == PromotionHomeKind::RiotCreche );
	const bool is_riot = ( home == PromotionHomeKind::Riot || home == PromotionHomeKind::RiotCreche );
	const int eff_social = ( has_creche && social < 0 ) ? std::min( 0, social + 2 ) : social;
	int mod = SocialMoraleAdjustment( eff_social ) + faction_morale;
	if ( is_riot ) {
		mod = std::max( 0, mod - 1 );
	}
	else if ( has_creche && mod <= -2 ) {
		mod += 1;
	}
	return std::clamp( stored_morale + mod, 0, 6 );
}

constexpr int ChassisBaseSpeed( const RetreatChassis chassis ) {
	switch ( chassis ) {
		case RetreatChassis::Infantry:
			return 1;
		case RetreatChassis::Speeder:
			return 2;
		case RetreatChassis::Hovertank:
			return 3;
		case RetreatChassis::Foil:
			return 4;
		case RetreatChassis::Cruiser:
			return 6;
		case RetreatChassis::Needlejet:
			return 8;
	}
	return 1;
}

constexpr CombatTriad ChassisTriad( const RetreatChassis chassis ) {
	switch ( chassis ) {
		case RetreatChassis::Infantry:
		case RetreatChassis::Speeder:
		case RetreatChassis::Hovertank:
			return CombatTriad::Land;
		case RetreatChassis::Foil:
		case RetreatChassis::Cruiser:
			return CombatTriad::Sea;
		case RetreatChassis::Needlejet:
			return CombatTriad::Air;
	}
	return CombatTriad::Land;
}

constexpr int ComputeVehicleRoadSpeed(
	const RetreatChassis chassis,
	const int reactor,
	const int damage ) {
	const int base = ChassisBaseSpeed( chassis );
	const CombatTriad triad = ChassisTriad( chassis );
	const int max_hp = 10 * reactor;
	const int hp = max_hp - damage;
	int eff = 0;
	if ( triad == CombatTriad::Air ) {
		eff = base + 2 * reactor;
	}
	else if ( triad == CombatTriad::Sea ) {
		eff = std::max( 2, ( base * hp + max_hp - 1 ) / max_hp );
	}
	else {
		eff = std::max( 1, ( base * hp + max_hp - 1 ) / max_hp );
	}
	return eff * 3;
}

inline PromoteOutput EvaluatePromote( const PromoteInput& input ) {
	if ( input.morale < 0 || input.morale > 6 || input.social < -4 || input.social > 4 || input.faction_morale < -3 || input.faction_morale > 3 || input.armor < 1 ) {
		throw std::out_of_range( "Invalid promote input" );
	}

	const int eff_before = ComputeEffectiveUnitMorale(
		input.morale, input.social, input.faction_morale, input.home, input.weapon );
	int morale = input.morale;
	MsvcrtRng rng{ input.seed };

	const bool eligible = !input.missile && ( input.plan == PromotionPlanKind::Combat || input.plan == PromotionPlanKind::Transport || input.armor > 1 );
	if ( eligible && morale < 6 && eff_before < 6 ) {
		if ( eff_before < 3 ) {
			++morale;
		}
		else if ( ( rng.NextRaw() & 1u ) == 0u ) {
			++morale;
		}
	}

	const int eff_after = ComputeEffectiveUnitMorale(
		morale, input.social, input.faction_morale, input.home, input.weapon );

	return PromoteOutput{
		.morale = morale,
		.effective_before = eff_before,
		.effective_after = eff_after,
		.damage = 0,
		.movement_spent = 0,
		.state = 0u,
		.seed_after = rng.state,
	};
}

inline MonolithOutput EvaluateMonolith( const MonolithInput& input ) {
	if ( input.morale < 0 || input.morale > 6 || input.social < -4 || input.social > 4 || input.faction_morale < -3 || input.faction_morale > 3 || input.damage < 0 || input.damage > 9 || input.turn < 0 ) {
		throw std::out_of_range( "Invalid monolith input" );
	}

	constexpr uint32_t VSTATE_MONOLITH_UPGRADED = 0x100u;
	constexpr uint32_t TILE_MONOLITH_BASE = 0x2002u;
	constexpr uint32_t TILE_BIT_MONOLITH = 0x2000u;
	constexpr uint32_t TILE_BIT_MONOLITH_VISITED = 0x02000000u;

	int morale = input.morale;
	int damage = input.damage;
	bool upgraded = input.already_upgraded;
	uint32_t state = upgraded ? VSTATE_MONOLITH_UPGRADED : 0u;
	uint32_t tile_items = TILE_MONOLITH_BASE | ( input.visited ? TILE_BIT_MONOLITH_VISITED : 0u );
	uint32_t owner_view = 0u;
	MsvcrtRng rng{ input.seed };

	const auto want_monolith = []( const int m, const int eff, const bool is_upg, const PromotionWeaponKind w ) {
		if ( is_upg || w == PromotionWeaponKind::Unarmed ) {
			return 0;
		}
		return ( m < 6 && eff < 6 ) ? 1 : 0;
	};

	const int eff_before = ComputeEffectiveUnitMorale(
		morale, input.social, input.faction_morale, input.home, input.weapon );
	const int want_before = want_monolith( morale, eff_before, upgraded, input.weapon );

	bool used = false;
	if ( damage > 0 ) {
		damage = 0;
		used = true;
	}

	if ( input.weapon == PromotionWeaponKind::Unarmed ) {
		if ( !used ) {
			state |= VSTATE_MONOLITH_UPGRADED;
			upgraded = true;
		}
	}
	else if ( !upgraded && morale < 6 && eff_before < 6 ) {
		++morale;
		state |= VSTATE_MONOLITH_UPGRADED;
		upgraded = true;
		used = true;
		const uint32_t roll = rng.NextRaw();
		if ( input.turn >= 100 && input.visited && ( roll & 31u ) == 0u ) {
			tile_items &= ~TILE_BIT_MONOLITH;
			owner_view = tile_items;
		}
		else {
			tile_items |= TILE_BIT_MONOLITH_VISITED;
		}
	}

	const int eff_after = ComputeEffectiveUnitMorale(
		morale, input.social, input.faction_morale, input.home, input.weapon );
	int movement_spent = 0;
	if ( used ) {
		const int speed = 1 + ( ( eff_after >= 6 && input.weapon != PromotionWeaponKind::Psi ) ? 1 : 0 );
		movement_spent = speed * 3;
	}
	const int want_after = want_monolith( morale, eff_after, upgraded, input.weapon );

	return MonolithOutput{
		.morale = morale,
		.effective_before = eff_before,
		.effective_after = eff_after,
		.damage = damage,
		.movement_spent = movement_spent,
		.state = state,
		.tile_items = tile_items,
		.owner_view_items = owner_view,
		.seed_after = rng.state,
		.want_before = want_before,
		.want_after = want_after,
	};
}

inline RetreatOutput EvaluateRetreat( const RetreatInput& input ) {
	if ( input.reactor < 1 || input.reactor > 4 || input.damage < 0 || input.damage >= 10 * input.reactor || input.stack_size < 1 || input.stack_size > 3 || input.combat_type < 0 || input.combat_type > 3 ) {
		throw std::out_of_range( "Invalid retreat input" );
	}

	const int att_speed = ComputeVehicleRoadSpeed( input.attacker, 1, 0 );
	const int def_speed = ComputeVehicleRoadSpeed( input.defender, input.reactor, input.damage );
	const int hp = 10 * input.reactor - input.damage;
	const bool eligible =
		def_speed > att_speed && ChassisTriad( input.defender ) != CombatTriad::Air && ChassisTriad( input.attacker ) != CombatTriad::Air && input.weapon != PromotionWeaponKind::Unarmed && !input.hold && !input.state_40 && ( !input.jammer || input.wave ) && input.terrain == RetreatTerrain::Open && input.stack_size == 1 && input.combat_type == 0;

	return RetreatOutput{
		.attacker_speed = att_speed,
		.defender_speed = def_speed,
		.withdrawal_damage_countdown = eligible ? ( hp + 1 ) / 2 : 0,
	};
}

inline WithdrawalOutput EvaluateWithdrawal( const WithdrawalInput& input ) {
	if ( input.damage < 0 || input.damage > 9 || input.offense_strength < 1 || input.defense_strength < 1 || input.blocked < 0 || input.blocked > 7 ) {
		throw std::out_of_range( "Invalid withdrawal input" );
	}

	const int att_speed = ComputeVehicleRoadSpeed( RetreatChassis::Infantry, 1, 0 );
	const int def_speed = ComputeVehicleRoadSpeed( input.defender, 1, input.damage );
	const int hp = 10 - input.damage;
	int countdown = ( def_speed > att_speed ) ? ( hp + 1 ) / 2 : 0;
	const int initial_countdown = countdown;

	MsvcrtRng rng{ input.seed };
	int att_dmg = 0;
	int def_dmg = input.damage;
	std::array< int, 2 > def_pos = { 4, 4 };
	int defender_moved = 0;
	WithdrawalCheckpoint checkpoint = WithdrawalCheckpoint::ZeroHitPoints;
	std::vector< std::array< int, 2 > > rounds;

	constexpr std::array< std::pair< int, std::array< int, 2 > >, 3 > kEscapeOrder = { {
		{ 2, { 6, 4 } },// East
		{ 1, { 5, 3 } },// Northeast
		{ 4, { 5, 5 } },// Southeast
	} };

	while ( att_dmg < 10 && def_dmg < 10 ) {
		const int att_roll = rng.NextBounded( input.offense_strength );
		const int def_roll = rng.NextBounded( input.defense_strength );
		if ( att_roll > def_roll ) {
			++def_dmg;
			rounds.push_back( { att_dmg, def_dmg } );
			if ( countdown > 0 ) {
				--countdown;
				if ( countdown == 0 && def_dmg < 10 ) {
					bool escaped = false;
					for ( const auto& [ bit, pos ] : kEscapeOrder ) {
						if ( ( input.blocked & bit ) == 0 ) {
							def_pos = pos;
							defender_moved = 1;
							checkpoint = WithdrawalCheckpoint::AfterRelocation;
							escaped = true;
							break;
						}
					}
					if ( escaped ) {
						break;
					}
				}
			}
		}
		else {
			++att_dmg;
			rounds.push_back( { att_dmg, def_dmg } );
		}
	}

	std::vector< std::array< int, 3 > > occupied = {
		{ 2, 4, 1 },
		{ def_pos[ 0 ], def_pos[ 1 ], 2 },
	};
	std::sort( occupied.begin(), occupied.end(), []( const auto& a, const auto& b ) {
		return ( a[ 1 ] != b[ 1 ] ) ? ( a[ 1 ] < b[ 1 ] ) : ( a[ 0 ] < b[ 0 ] );
	} );

	WithdrawalOutput out{};
	out.checkpoint = checkpoint;
	out.initial_countdown = initial_countdown;
	out.defender_moved = defender_moved;
	out.rounds = std::move( rounds );
	out.units[ 0 ] = WithdrawalUnitState{ .position = { 2, 4 }, .links = { -1, -1 }, .damage = att_dmg };
	out.units[ 1 ] = WithdrawalUnitState{ .position = def_pos, .links = { -1, -1 }, .damage = def_dmg };
	out.occupied_tiles = std::move( occupied );
	out.seed_after = rng.state;
	return out;
}

inline StackOrderOutput EvaluateStackOrder( const StackOrderInput& input ) {
	const int n = static_cast< int >( input.order.size() );
	if ( n < 1 || n > 4 || input.selected < 0 || input.selected >= n ) {
		throw std::out_of_range( "Invalid stack_order input" );
	}

	std::vector< int > seen( static_cast< size_t >( n ), 0 );
	for ( const int id : input.order ) {
		if ( id < 0 || id >= n || seen[ static_cast< size_t >( id ) ] != 0 ) {
			throw std::invalid_argument( "stack_order requires a permutation of 0..n-1" );
		}
		seen[ static_cast< size_t >( id ) ] = 1;
	}

	StackOrderOutput out{};
	std::vector< int > result_order;
	if ( input.order[ 0 ] == input.selected ) {
		out.lift = { -1, -1, -1 };
		result_order = input.order;
	}
	else {
		out.lift = { 0, -1, 0 };
		result_order.push_back( input.selected );
		for ( const int id : input.order ) {
			if ( id != input.selected ) {
				result_order.push_back( id );
			}
		}
	}

	out.units.resize( static_cast< size_t >( n ) );
	for ( int i = 0; i < n; ++i ) {
		out.units[ static_cast< size_t >( i ) ].position = { 0, 0 };
		out.units[ static_cast< size_t >( i ) ].morale = i;
	}
	for ( int idx = 0; idx < n; ++idx ) {
		const int id = result_order[ static_cast< size_t >( idx ) ];
		const int next_id = ( idx + 1 < n ) ? result_order[ static_cast< size_t >( idx + 1 ) ] : -1;
		const int prev_id = ( idx > 0 ) ? result_order[ static_cast< size_t >( idx - 1 ) ] : -1;
		out.units[ static_cast< size_t >( id ) ].links = { next_id, prev_id };
	}
	return out;
}

}// namespace game::backend::combat
