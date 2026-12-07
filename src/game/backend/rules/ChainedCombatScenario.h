#pragma once

#include "game/backend/combat/BestDefenderRules.h"
#include "game/backend/combat/TacticalPromotionRules.h"
#include "game/backend/combat/TacticalResolutionRules.h"
#include "game/backend/combat/TacticalStrengthRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace game::backend::rules {

struct ChainedCombatVehicle {
	int design = 32;
	combat::DefenderProfile profile = combat::DefenderProfile::Line;
	int owner = 1;
	std::array< int, 2 > xy = { 2, 4 };
	int morale = 1;
	int damage = 0;
	int movement_spent = 0;
	uint32_t state = 0u;
	std::array< int, 2 > links = { -1, -1 };// [next, previous]
};

struct ChainedCombatVisit {
	int slot = 1;
	std::array< int, 2 > strengths = { 0, 0 };
	int score = 0;
	int leader = 1;
};

struct ChainedCombatInput {
	combat::DefenderProfile attacker = combat::DefenderProfile::Line;
	std::array< combat::DefenderProfile, 2 > defenders = {
		combat::DefenderProfile::Garrison,
		combat::DefenderProfile::Line,
	};
	combat::DefenderSite site = combat::DefenderSite::Land;
	int first_damage = 0;
	bool reverse = false;
	int morale = 1;
	uint32_t seed = 3u;
};

struct ChainedCombatResult {
	// 1. selection
	int selected_slot = 1;
	std::vector< ChainedCombatVisit > visits;
	std::vector< ChainedCombatVehicle > selection_roster;
	std::array< uint32_t, 2 > selection_tile_items = { 0u, 0u };

	// 2. strength
	combat::TacticalStrengthOutput strength{};

	// 3. weights
	std::array< int, 2 > hit_points = { 0, 0 };
	std::array< int, 2 > damage_weights = { 1, 1 };

	// 4. rounds
	int casualty_slot = 0;
	std::vector< std::array< int, 2 > > round_damage;
	uint32_t rounds_seed = 0u;

	// 5. promotion
	int survivor_slot = 0;
	std::vector< ChainedCombatVehicle > promotion_roster;
	uint32_t promotion_seed = 0u;

	// 6. elimination
	std::array< int, 3 > elimination_counters = { 0, 0, 0 };
	std::array< int, 2 > combat_totals = { 0, 0 };
	std::array< uint32_t, 2 > elimination_tile_items = { 0u, 0u };
	std::vector< ChainedCombatVehicle > elimination_roster;

	// 7. monolith
	int monolith_slot = 0;
	std::vector< ChainedCombatVehicle > monolith_roster;
	std::array< uint32_t, 2 > monolith_tile_items = { 0u, 0u };
	uint32_t monolith_seed = 0u;

	// 8 & 9. effective_morale_slot_0 / slot_1
	std::array< int, 2 > effective_morale = { 0, 0 };
};

namespace detail {

constexpr uint32_t kCombatTileBaseMask = 0x00102002u;// land + monolith (0x2000) + vehicle (0x2) + base fixture bit (0x100000)
constexpr uint32_t kCombatTileVehicleBit = 0x00000002u;
constexpr uint32_t kCombatTileBaseBit = 0x00000001u;
constexpr uint32_t kCombatTileBunkerBit = 0x00000800u;
constexpr uint32_t kCombatTileMonolithVisitedBit = 0x02000000u;
constexpr uint32_t kCombatVehicleMonolithUpgradedBit = 0x00000100u;

constexpr combat::PromotionWeaponKind WeaponKindForSpec( const combat::TacticalUnitSpec& spec ) {
	if ( spec.weapon < 0 ) {
		return combat::PromotionWeaponKind::Psi;
	}
	if ( spec.weapon == 0 ) {
		return combat::PromotionWeaponKind::Unarmed;
	}
	return combat::PromotionWeaponKind::Conventional;
}

}// namespace detail

inline ChainedCombatResult RunChainedCombatScenario( const ChainedCombatInput& input ) {
	if ( input.morale < 0 || input.morale > 6 ) {
		throw std::invalid_argument( "Chained combat morale must be in [0, 6]" );
	}
	if ( input.site != combat::DefenderSite::Land && input.site != combat::DefenderSite::Bunker && input.site != combat::DefenderSite::LandBase ) {
		throw std::invalid_argument( "Chained combat site must be land, bunker, or land_base" );
	}

	const combat::TacticalUnitSpec att_base_spec = combat::MakeDefenderProfileSpec( input.attacker );
	const combat::TacticalUnitSpec def0_base_spec = combat::MakeDefenderProfileSpec( input.defenders[ 0 ] );
	if ( input.first_damage < 0 || input.first_damage >= 10 * def0_base_spec.reactor ) {
		throw std::invalid_argument( "Chained combat first_damage out of range" );
	}

	// Build initial 3-vehicle roster: slot 0 = attacker (design 32), slots 1..2 = defenders (designs 33, 34).
	std::vector< ChainedCombatVehicle > roster( 3 );
	roster[ 0 ] = ChainedCombatVehicle{
		.design = 32,
		.profile = input.attacker,
		.owner = 1,
		.xy = { 2, 4 },
		.morale = input.morale,
		.damage = 0,
		.movement_spent = 0,
		.state = 0u,
		.links = { -1, -1 },
	};
	roster[ 1 ] = ChainedCombatVehicle{
		.design = 33,
		.profile = input.defenders[ 0 ],
		.owner = 2,
		.xy = { 4, 4 },
		.morale = 3,
		.damage = input.first_damage,
		.movement_spent = 0,
		.state = 0u,
		.links = input.reverse ? std::array< int, 2 >{ -1, 2 } : std::array< int, 2 >{ 2, -1 },
	};
	roster[ 2 ] = ChainedCombatVehicle{
		.design = 34,
		.profile = input.defenders[ 1 ],
		.owner = 2,
		.xy = { 4, 4 },
		.morale = 2,
		.damage = 0,
		.movement_spent = 0,
		.state = 0u,
		.links = input.reverse ? std::array< int, 2 >{ 1, -1 } : std::array< int, 2 >{ -1, 1 },
	};

	std::array< uint32_t, 2 > tile_items = {
		detail::kCombatTileBaseMask,
		detail::kCombatTileBaseMask,
	};
	if ( input.site == combat::DefenderSite::Bunker ) {
		tile_items[ 1 ] |= detail::kCombatTileBunkerBit;
	}
	else if ( input.site == combat::DefenderSite::LandBase ) {
		tile_items[ 1 ] |= detail::kCombatTileBaseBit;
	}

	ChainedCombatResult out{};

	// 1. selection (best_defender)
	combat::BestDefenderInput bd_req{};
	bd_req.attacker = combat::DefenderUnitInput{
		.profile = input.attacker,
		.morale = input.morale,
		.damage = 0,
		.designated = false,
	};
	bd_req.stack = {
		combat::DefenderUnitInput{
			.profile = input.defenders[ 0 ],
			.morale = 3,
			.damage = input.first_damage,
			.designated = false,
		},
		combat::DefenderUnitInput{
			.profile = input.defenders[ 1 ],
			.morale = 2,
			.damage = 0,
			.designated = false,
		},
	};
	bd_req.chain = input.reverse ? std::vector< int >{ 2, 1 } : std::vector< int >{ 1, 2 };
	bd_req.start = input.reverse ? 2 : 1;
	bd_req.site = input.site;
	bd_req.prefer_artillery = false;

	const combat::BestDefenderOutput bd_res = combat::EvaluateBestDefender( bd_req );
	out.selected_slot = bd_res.selected;
	out.visits.reserve( bd_res.visits.size() );
	for ( const auto& v : bd_res.visits ) {
		out.visits.push_back( ChainedCombatVisit{
			.slot = v.vehicle,
			.strengths = v.strengths.value_or( std::array< int, 2 >{ 0, 0 } ),
			.score = v.score.value_or( 0 ),
			.leader = v.leader.value_or( out.selected_slot ),
		} );
	}
	out.selection_roster = roster;
	out.selection_tile_items = tile_items;

	// 2. strength (battle_compute)
	const int def_slot = out.selected_slot;
	combat::TacticalUnitSpec att_spec = att_base_spec;
	att_spec.morale = roster[ 0 ].morale;
	att_spec.altitude = 3;

	combat::TacticalUnitSpec def_spec = combat::MakeDefenderProfileSpec( roster[ static_cast< size_t >( def_slot ) ].profile );
	def_spec.morale = roster[ static_cast< size_t >( def_slot ) ].morale;
	def_spec.altitude = 3;

	combat::TacticalStrengthInput str_req{};
	str_req.attacker = att_spec;
	str_req.defender = def_spec;
	str_req.terrain = combat::TacticalTerrainKind::Clear;
	str_req.bunker = ( input.site == combat::DefenderSite::Bunker );
	str_req.base_population = ( input.site == combat::DefenderSite::LandBase ) ? 4 : 0;
	str_req.rules.port_bonus_percent = 50;
	str_req.allow_artillery_duel = true;
	str_req.allow_air_dogfight = true;

	out.strength = combat::EvaluateTacticalStrength( str_req );

	// 3. weights
	const int max_ahp = 10 * att_spec.reactor;
	const int max_dhp = 10 * def_spec.reactor;
	const int ahp = max_ahp - roster[ 0 ].damage;
	const int dhp = max_dhp - roster[ static_cast< size_t >( def_slot ) ].damage;
	const bool is_psi = ( att_spec.weapon < 0 || def_spec.armor < 0 );
	const int wa = is_psi ? att_spec.reactor : 1;
	const int wd = is_psi ? def_spec.reactor : 1;

	out.hit_points = { ahp, dhp };
	out.damage_weights = { wa, wd };

	// 4. rounds (headless round loop with persistent MSVCRT RNG)
	combat::MsvcrtRng rng{ input.seed };
	int& att_dmg = roster[ 0 ].damage;
	int& def_dmg = roster[ static_cast< size_t >( def_slot ) ].damage;
	int last_damaged_slot = 0;

	while ( att_dmg < max_ahp && def_dmg < max_dhp ) {
		const int a_roll = rng.NextBounded( out.strength.strengths[ 0 ] );
		const int d_roll = rng.NextBounded( out.strength.strengths[ 1 ] );
		if ( a_roll > d_roll ) {
			def_dmg += wd;
			last_damaged_slot = def_slot;
		}
		else {
			att_dmg += wa;
			last_damaged_slot = 0;
		}
		out.round_damage.push_back( { att_dmg, def_dmg } );
	}
	out.casualty_slot = last_damaged_slot;
	out.rounds_seed = rng.state;

	// 5. promotion (promote survivor)
	const int survivor_slot = ( out.casualty_slot == 0 ) ? def_slot : 0;
	const int survivor_design = roster[ static_cast< size_t >( survivor_slot ) ].design;
	const combat::TacticalUnitSpec& surv_spec = ( survivor_slot == 0 ) ? att_spec : def_spec;

	combat::PromoteInput promo_req{};
	promo_req.morale = roster[ static_cast< size_t >( survivor_slot ) ].morale;
	promo_req.social = 0;
	promo_req.faction_morale = 0;
	promo_req.home = combat::PromotionHomeKind::None;
	promo_req.weapon = detail::WeaponKindForSpec( surv_spec );
	promo_req.plan = combat::PromotionPlanKind::Combat;
	promo_req.missile = false;
	promo_req.armor = std::max( 1, surv_spec.armor );
	promo_req.seed = rng.state;

	const combat::PromoteOutput promo_res = combat::EvaluatePromote( promo_req );
	roster[ static_cast< size_t >( survivor_slot ) ].morale = promo_res.morale;
	rng.state = promo_res.seed_after;

	out.survivor_slot = survivor_slot;
	out.promotion_roster = roster;
	out.promotion_seed = rng.state;

	// 6. elimination (battle_kill + roster compaction)
	std::array< int, 2 > combat_totals = { 1, 2 };// faction 1 has 1 combat unit, faction 2 has 2
	const int casualty = out.casualty_slot;
	{
		const auto dead = roster[ static_cast< size_t >( casualty ) ];
		const int dead_next = dead.links[ 0 ];
		const int dead_prev = dead.links[ 1 ];
		if ( dead_prev != -1 ) {
			roster[ static_cast< size_t >( dead_prev ) ].links[ 0 ] = dead_next;
		}
		if ( dead_next != -1 ) {
			roster[ static_cast< size_t >( dead_next ) ].links[ 1 ] = dead_prev;
		}
		combat_totals[ static_cast< size_t >( dead.owner - 1 ) ] -= 1;

		roster.erase( roster.begin() + casualty );
		for ( auto& v : roster ) {
			if ( v.links[ 0 ] > casualty ) --v.links[ 0 ];
			if ( v.links[ 1 ] > casualty ) --v.links[ 1 ];
		}
	}

	bool tile0_occupied = false;
	bool tile1_occupied = false;
	for ( const auto& v : roster ) {
		if ( v.xy[ 0 ] == 2 && v.xy[ 1 ] == 4 ) tile0_occupied = true;
		if ( v.xy[ 0 ] == 4 && v.xy[ 1 ] == 4 ) tile1_occupied = true;
	}
	if ( !tile0_occupied ) tile_items[ 0 ] &= ~detail::kCombatTileVehicleBit;
	if ( !tile1_occupied ) tile_items[ 1 ] &= ~detail::kCombatTileVehicleBit;

	out.elimination_counters = { 1, 0, 0 };
	out.combat_totals = combat_totals;
	out.elimination_tile_items = tile_items;
	out.elimination_roster = roster;

	// 7. monolith (locate victorious design in compacted roster and apply monolith)
	int mono_slot = -1;
	for ( int i = 0; i < static_cast< int >( roster.size() ); ++i ) {
		if ( roster[ static_cast< size_t >( i ) ].design == survivor_design ) {
			mono_slot = i;
			break;
		}
	}
	if ( mono_slot < 0 ) {
		throw std::logic_error( "Victorious design not found after roster compaction" );
	}

	auto& victor = roster[ static_cast< size_t >( mono_slot ) ];
	const combat::TacticalUnitSpec victor_spec = combat::MakeDefenderProfileSpec( victor.profile );
	const combat::PromotionWeaponKind victor_weapon = detail::WeaponKindForSpec( victor_spec );
	const int tile_idx = ( victor.xy[ 0 ] == 2 && victor.xy[ 1 ] == 4 ) ? 0 : 1;

	bool monolith_used = false;
	if ( victor.damage > 0 ) {
		victor.damage = 0;
		monolith_used = true;
	}

	const int eff_before = combat::ComputeEffectiveUnitMorale(
		victor.morale, 0, 0, combat::PromotionHomeKind::None, victor_weapon );
	const bool already_upgraded = ( victor.state & detail::kCombatVehicleMonolithUpgradedBit ) != 0u;
	if ( !already_upgraded && victor.morale < 6 && eff_before < 6 ) {
		++victor.morale;
		victor.state |= detail::kCombatVehicleMonolithUpgradedBit;
		monolith_used = true;
		// Draw monolith check RNG (visited starts false so monolith stays and becomes visited).
		(void)rng.NextRaw();
		tile_items[ static_cast< size_t >( tile_idx ) ] |= detail::kCombatTileMonolithVisitedBit;
	}

	const int eff_after = combat::ComputeEffectiveUnitMorale(
		victor.morale, 0, 0, combat::PromotionHomeKind::None, victor_weapon );
	if ( monolith_used ) {
		const int eff_speed = victor_spec.speed
			+ ( ( eff_after >= 6 && victor_weapon != combat::PromotionWeaponKind::Psi ) ? 1 : 0 );
		victor.movement_spent = eff_speed * 3;
	}

	out.monolith_slot = mono_slot;
	out.monolith_roster = roster;
	out.monolith_tile_items = tile_items;
	out.monolith_seed = rng.state;

	// 8 & 9. effective_morale_slot_0 / slot_1
	for ( size_t i = 0; i < 2; ++i ) {
		const combat::TacticalUnitSpec s = combat::MakeDefenderProfileSpec( roster[ i ].profile );
		out.effective_morale[ i ] = combat::ComputeEffectiveUnitMorale(
			roster[ i ].morale, 0, 0, combat::PromotionHomeKind::None, detail::WeaponKindForSpec( s ) );
	}

	return out;
}

}// namespace game::backend::rules
