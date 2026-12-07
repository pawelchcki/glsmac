#pragma once

#include "game/backend/combat/BestDefenderRules.h"
#include "game/backend/combat/TacticalPromotionRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <numeric>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace game::backend::combat {

// Tactical battle resolution rules for `combat.tactical_resolution.v1`:
// round odds & single round, bombardment caps, collateral sweep & stack
// disposition, post-battle base population loss, difficulty/native/gas
// strength adjustments, AI gas decision, air battle evaluation & rounds,
// casualty elimination & roster compaction, and amphibious order gates.

enum class ResolutionPlan {
	Combat = 0,
	Former = 1,
	Probe = 2,
	Colony = 3,
	Supply = 4,
	Artifact = 5,
};

enum class PsiSource {
	None = 0,
	Weapon = 1,
	Armor = 2,
};

enum class BombardSite {
	Clear = 0,
	Bunker = 1,
	Base = 2,
};

enum class CollateralSite {
	Land = 0,
	Ocean = 1,
	SeaBase = 2,
};

enum class BaseProtection {
	None = 0,
	Perimeter = 1,
	Tachyon = 2,
	Citizens = 3,
};

enum class BaseNextAction {
	Continue = 0,
	BaseKill = 1,
	SpotBase = 2,
};

enum class HumanSide {
	Neither = 0,
	Attacker = 1,
	Defender = 2,
};

enum class GasPolicy {
	Neutral = 0,
	Retaliation = 1,
	Revenge = 2,
	Vendetta = 3,
	Wanton = 4,
};

enum class EliminationLayout {
	AttackerFirst = 0,
	Interleaved = 1,
	AttackerLast = 2,
};

enum class EliminationOperation {
	Unit = 0,
	Stack = 1,
};

enum class EliminationProfile {
	Combat = 0,
	Former = 1,
	Probe = 2,
	Native = 3,
};

enum class AmphibiousGate {
	Destination = 0,
	Origin = 1,
};

enum class AmphibiousFeedback {
	Local = 0,
	Remote = 1,
	Quiet = 2,
};

struct ResolutionUnit {
	CombatTriad triad = CombatTriad::Land;
	ResolutionPlan plan = ResolutionPlan::Combat;
	int reactor = 1;// 1..4
	int damage = 0; // 0 .. 10*reactor - 1
};

struct RoundInput {
	ResolutionUnit attacker{};
	ResolutionUnit defender{};
	int offense = 1;
	int defense = 1;
	PsiSource psi_source = PsiSource::None;
	uint32_t seed = 0;
};

struct RoundOutput {
	std::array< int, 2 > hit_points = { 0, 0 };
	std::array< int, 2 > damage_weights = { 1, 1 };
	std::array< int, 2 > displayed_odds = { 1, 1 };
	std::array< int, 2 > damage_after = { 0, 0 };
	uint32_t rng_state = 0;
};

struct BombardInput {
	ResolutionUnit defender{};
	BombardSite site = BombardSite::Clear;
	std::array< int, 3 > caps = { 50, 50, 100 };// [base/bunker, open land, open nonland]
	int offense = 1;
	int defense = 1;
	uint32_t seed = 0;
};

struct BombardOutput {
	int rolled_damage = 0;
	int minimum_hp = 0;
	int applied_damage = 0;
	int damage_after = 0;
	uint32_t state = 0;
	uint32_t rng_state = 0;
};

struct CollateralInput {
	ResolutionUnit attacker{};
	std::vector< ResolutionUnit > stack;
	int primary = 1;// 1-indexed
	CollateralSite site = CollateralSite::Land;
	PsiSource psi_source = PsiSource::None;
	int owner = 2;// 0 = wild, 2 = faction
};

struct CollateralOutput {
	std::vector< int > visited;
	std::vector< int > damage_after;
	std::vector< uint32_t > state_after;
	int damaged_count = 0;
	std::vector< bool > battle_kill;// true = "battle_kill", false = "keep"
	bool wipe_stack = false;        // true = "wipe", false = "keep"
};

struct BaseAssaultInput {
	int population = 1;
	bool gas = false;
	BaseProtection protection = BaseProtection::None;
	bool objective = false;
	bool occupied = false;
	bool launch_water = false;
	int difficulty = 3;
};

struct BaseAssaultOutput {
	int population_after = 0;
	int intel_for_attacker = 0;
	BaseNextAction next_action = BaseNextAction::Continue;
	uint32_t state = 8u;
};

struct AdjustInput {
	int attacker_owner = 1;// 0 or 1
	int defender_owner = 2;// 0 or 2
	bool former = false;
	bool visible = true;
	HumanSide human = HumanSide::Neither;
	int difficulty = 3;// 0..5
	int turn = 15;
	bool base = false;
	bool hq = false;
	int bases = 2;
	bool gas = false;
	int offense = 255;
	int defense = 129;
};

struct AdjustOutput {
	int after_gas = 0;
	std::array< int, 2 > final_strengths = { 0, 0 };
	std::string modifier;
	int modifier_percent = 0;
	std::vector< int > atrocity_arguments;
};

struct AtrocityDiplomacySummary {
	int atrocities = 0;
	int blemishes = 0;
	int major_atrocities = 0;
	int notice_turns_slot = -1;
	int reputation = 0;
	int sanctions = 0;
	int victim_agenda = 4;
	uint32_t victim_player_flags = 0u;
	uint32_t victim_status = 0x40020u;
};

struct GasDecisionInput {
	bool ability = false;
	GasPolicy policy = GasPolicy::Neutral;
	bool weapon_psi = false;
	bool armor_psi = false;
	bool base = false;
	bool repealed = false;
	bool apply = false;
};

struct GasDecisionOutput {
	int activated = 0;
	int offense = 255;
	uint32_t state = 0u;
	std::vector< int > atrocity_arguments;
	std::optional< AtrocityDiplomacySummary > diplomacy_after;
};

struct AirBattleInput {
	DefenderProfile attacker = DefenderProfile::Jet;
	std::vector< DefenderProfile > defenders;
	DefenderSite site = DefenderSite::Land;
	int damage = 0;// damage on defenders[0]
	int morale = 2;// attacker morale
	uint32_t seed = 0;
};

struct AirBattleOutput {
	int defender_slot = 1;
	int mode = 0;
	std::array< int, 2 > raw_strengths = { 0, 0 };
	std::array< int, 2 > damage_weights = { 1, 1 };
	int evaluation_score = 0;
	std::vector< std::array< int, 2 > > round_damage;
	uint32_t rng_state = 0;
};

struct EliminationInput {
	EliminationOperation operation = EliminationOperation::Unit;
	EliminationLayout layout = EliminationLayout::AttackerFirst;
	std::vector< EliminationProfile > profiles;
	int target = 0;// 0-indexed into profiles
	bool reverse = false;
	int turn = 100;
};

struct EliminationSurvivor {
	int original_slot = 0;
	int faction = 1;
	std::array< int, 2 > xy = { 0, 0 };
	int previous = -1;
	int next = -1;
};

struct EliminationOutput {
	std::vector< int > removal_order;
	std::optional< int > single_kill_result;
	int vehicle_count = 0;
	std::array< int, 3 > counters = { 0, 0, 0 };
	std::array< int, 3 > combat_totals = { 0, 0, 0 };
	std::array< uint32_t, 3 > tile_items = { 2u, 0u, 2u };
	std::array< int, 5 > selected_ids = { -1, -1, -1, -1, -1 };
	std::array< std::vector< int >, 3 > active;
	std::array< std::vector< int >, 3 > lost;
	std::vector< EliminationSurvivor > survivors;
};

struct AmphibiousInput {
	AmphibiousGate gate = AmphibiousGate::Destination;
	int origin_altitude = 3;
	int target_altitude = 0;
	bool source_base = false;
	bool target_base = false;
	TacticalUnitPlan plan = TacticalUnitPlan::Combat;
	bool pods = false;
	AmphibiousFeedback feedback = AmphibiousFeedback::Local;
};

struct AmphibiousOutput {
	bool allow = false;// true = "continue", false = "deny"
	std::optional< std::string > message;
	std::string substitution;
	int source_water = 0;
	int target_water = 0;
	int target_base_slot = -1;
	int triad = 0;
};

inline RoundOutput EvaluateRound( const RoundInput& input ) {
	if ( input.attacker.reactor < 1 || input.attacker.reactor > 4 || input.defender.reactor < 1 || input.defender.reactor > 4 || input.attacker.damage < 0 || input.attacker.damage >= 10 * input.attacker.reactor || input.defender.damage < 0 || input.defender.damage >= 10 * input.defender.reactor || input.offense < 1 || input.defense < 1 ) {
		throw std::out_of_range( "Invalid round input" );
	}

	const int ahp = 10 * input.attacker.reactor - input.attacker.damage;
	const int dhp = 10 * input.defender.reactor - input.defender.damage;
	const bool is_psi = ( input.psi_source != PsiSource::None );
	const int w_att = is_psi ? input.attacker.reactor : 1;
	const int w_def = is_psi ? input.defender.reactor : 1;

	int oa = input.offense * ahp;
	int od = input.defense * dhp;
	for ( int d = 2; d < oa && d < od; ++d ) {
		while ( oa % d == 0 && od % d == 0 ) {
			oa /= d;
			od /= d;
		}
	}
	if ( oa >= 100 && od >= 100 ) {
		while ( oa >= 100 && od >= 100 ) {
			oa /= 10;
			od /= 10;
		}
		if ( oa >= 10 && od >= 10 ) {
			oa /= 5;
			od /= 5;
		}
		if ( oa >= 5 && od >= 5 ) {
			oa /= 2;
			od /= 2;
		}
	}

	MsvcrtRng rng{ input.seed };
	const int a_roll = rng.NextBounded( input.offense );
	const int d_roll = rng.NextBounded( input.defense );
	int ad = input.attacker.damage;
	int dd = input.defender.damage;
	if ( a_roll > d_roll ) {
		dd += w_def;
	}
	else {
		ad += w_att;
	}

	return RoundOutput{
		.hit_points = { ahp, dhp },
		.damage_weights = { w_att, w_def },
		.displayed_odds = { oa, od },
		.damage_after = { ad, dd },
		.rng_state = rng.state,
	};
}

inline BombardOutput EvaluateBombard( const BombardInput& input ) {
	if ( input.defender.reactor < 1 || input.defender.reactor > 4 || input.defender.damage < 0 || input.defender.damage >= 10 * input.defender.reactor || input.offense < 1 || input.defense < 1 ) {
		throw std::out_of_range( "Invalid bombard input" );
	}
	for ( const int c : input.caps ) {
		if ( c < 0 || c > 100 ) {
			throw std::out_of_range( "Invalid bombardment cap" );
		}
	}

	const int max_hp = 10 * input.defender.reactor;
	const int hp = max_hp - input.defender.damage;
	const int cap_pct =
		( input.site == BombardSite::Base || input.site == BombardSite::Bunker ) ? input.caps[ 0 ]
		: ( input.defender.triad == CombatTriad::Land )                          ? input.caps[ 1 ]
																				 : input.caps[ 2 ];

	MsvcrtRng rng{ input.seed };
	const int rolled = rng.NextBounded( input.offense / input.defense + 1 );
	const int min_hp = max_hp - ( max_hp * cap_pct ) / 100;
	const int applied = std::max( 0, std::min( rolled, hp - min_hp ) );

	return BombardOutput{
		.rolled_damage = rolled,
		.minimum_hp = min_hp,
		.applied_damage = applied,
		.damage_after = input.defender.damage + applied,
		.state = ( input.site == BombardSite::Base ) ? 4u : 12u,
		.rng_state = rng.state,
	};
}

inline CollateralOutput EvaluateCollateral( const CollateralInput& input ) {
	const int n = static_cast< int >( input.stack.size() );
	if ( n < 1 || input.primary < 1 || input.primary > n || input.attacker.reactor < 1 || input.attacker.reactor > 4 ) {
		throw std::out_of_range( "Invalid collateral input" );
	}

	CollateralOutput out{};
	out.visited.reserve( static_cast< size_t >( n ) );
	out.damage_after.reserve( static_cast< size_t >( n ) );
	out.state_after.reserve( static_cast< size_t >( n ) );
	out.battle_kill.reserve( static_cast< size_t >( n ) );

	const bool psi_weapon = ( input.psi_source == PsiSource::Weapon );
	bool all_artifact_or_colony = true;

	for ( int i = 0; i < n; ++i ) {
		const auto& u = input.stack[ static_cast< size_t >( i ) ];
		if ( u.reactor < 1 || u.reactor > 4 || u.damage < 0 ) {
			throw std::out_of_range( "Invalid collateral stack unit" );
		}
		out.visited.push_back( i + 1 );
		if ( u.plan != ResolutionPlan::Artifact && u.plan != ResolutionPlan::Colony ) {
			all_artifact_or_colony = false;
		}

		const bool is_primary = ( i + 1 == input.primary );
		const bool drowned = ( input.site == CollateralSite::Ocean && u.triad == CombatTriad::Land );
		const bool takes_damage = drowned || is_primary || u.plan == ResolutionPlan::Combat || u.plan == ResolutionPlan::Former;
		if ( takes_damage ) {
			const int base_dmg = drowned
				? ( ( u.plan == ResolutionPlan::Artifact ) ? 1 : ( 10 * u.reactor ) )
				: u.damage;
			const int delta = 3 * ( psi_weapon ? u.reactor : input.attacker.reactor );
			out.damage_after.push_back( base_dmg + delta );
			out.state_after.push_back( 4u );
			++out.damaged_count;
		}
		else {
			out.damage_after.push_back( u.damage );
			out.state_after.push_back( 0u );
		}
	}

	for ( int i = 0; i < n; ++i ) {
		const auto& u = input.stack[ static_cast< size_t >( i ) ];
		const bool is_primary = ( i + 1 == input.primary );
		const bool dead = out.damage_after[ static_cast< size_t >( i ) ] >= 10 * u.reactor;
		const bool kill = dead || ( input.owner == 0 ) || ( input.site == CollateralSite::Ocean && u.triad == CombatTriad::Land ) || ( is_primary && u.plan == ResolutionPlan::Artifact );
		out.battle_kill.push_back( kill );
	}

	out.wipe_stack = all_artifact_or_colony && ( input.site == CollateralSite::Land ) && ( input.owner != 0 );
	return out;
}

inline BaseAssaultOutput EvaluateBaseAssault( const BaseAssaultInput& input ) {
	if ( input.population < 1 || input.difficulty < 0 || input.difficulty > 5 ) {
		throw std::out_of_range( "Invalid base assault input" );
	}

	int pop = input.population;
	int intel = 0;
	if ( input.protection == BaseProtection::None && !input.launch_water && !input.occupied && input.difficulty > 0 ) {
		if ( pop > 1 || !input.objective ) {
			--pop;
			if ( pop > 0 ) {
				intel = pop;
			}
		}
	}

	BaseNextAction next = BaseNextAction::Continue;
	if ( pop <= 0 ) {
		next = BaseNextAction::BaseKill;
	}
	else if ( input.gas ) {
		pop /= 2;
		if ( input.objective && pop < 1 ) {
			pop = 1;
		}
		next = ( pop <= 0 ) ? BaseNextAction::BaseKill : BaseNextAction::SpotBase;
	}

	return BaseAssaultOutput{
		.population_after = pop,
		.intel_for_attacker = intel,
		.next_action = next,
		.state = 8u,
	};
}

inline AdjustOutput EvaluateAdjust( const AdjustInput& input ) {
	if ( input.offense < 1 || input.defense < 1 || input.difficulty < 0 || input.difficulty > 5 || input.turn < 0 || input.bases < 0 ) {
		throw std::out_of_range( "Invalid adjust input" );
	}

	AdjustOutput out{};
	int off = input.offense;
	int def = input.defense;

	if ( input.gas ) {
		off = off * 150 / 100;
		out.modifier = "nerve_gas";
		out.modifier_percent = 50;
		if ( input.defender_owner != 0 ) {
			out.atrocity_arguments = {
				input.attacker_owner,
				input.defender_owner,
				input.base ? 1 : 0,
				0,
			};
		}
	}
	out.after_gas = off;

	if ( input.human == HumanSide::Defender ) {
		const int max_handicap_diff = ( input.attacker_owner == 0 ) ? 3 : 2;
		if ( input.difficulty < max_handicap_diff ) {
			off = off * ( input.difficulty + 1 ) / 4;
		}
	}
	else if ( input.human == HumanSide::Attacker ) {
		if ( input.difficulty == 0 ) {
			off *= 2;
		}
		else if ( input.difficulty == 1 ) {
			off = off * 3 / 2;
		}
	}

	if ( input.attacker_owner == 0 ) {
		if ( input.human == HumanSide::Neither ) {
			if ( input.former ) {
				off /= 4;
			}
			else {
				off = off * 11 / 16;
			}
		}
		if ( input.turn < 15 ) {
			off /= 3;
		}
		if ( input.base ) {
			if ( input.turn < 50 ) {
				off /= 2;
			}
			if ( input.bases <= 1 || ( input.hq && input.bases <= 3 ) ) {
				off /= 2;
			}
		}
	}

	if ( input.defender_owner == 0 && input.turn < 15 ) {
		def /= 2;
	}

	out.final_strengths = { off, def };
	return out;
}

inline GasDecisionOutput EvaluateGasDecision( const GasDecisionInput& input ) {
	const bool want_gas = input.ability && !input.weapon_psi && !input.armor_psi && ( input.repealed || input.policy == GasPolicy::Retaliation || input.policy == GasPolicy::Wanton );

	GasDecisionOutput out{};
	out.state = want_gas ? 0x80000u : 0u;
	if ( want_gas && input.apply ) {
		out.activated = 1;
		out.offense = 382;
		out.atrocity_arguments = { 1, 2, input.base ? 1 : 0, 0 };
		out.diplomacy_after = AtrocityDiplomacySummary{};
	}
	return out;
}

inline AirBattleOutput EvaluateAirBattle( const AirBattleInput& input ) {
	if ( input.defenders.empty() || input.morale < 0 || input.morale > 6 ) {
		throw std::out_of_range( "Invalid air_battle input" );
	}

	BestDefenderInput bd_in{};
	bd_in.attacker = DefenderUnitInput{
		.profile = input.attacker,
		.morale = input.morale,
		.damage = 0,
		.designated = false,
	};
	bd_in.site = input.site;
	bd_in.start = 1;
	bd_in.prefer_artillery = false;
	for ( size_t i = 0; i < input.defenders.size(); ++i ) {
		const int dmg = ( i == 0 ) ? input.damage : 0;
		bd_in.stack.push_back( DefenderUnitInput{
			.profile = input.defenders[ i ],
			.morale = 2,
			.damage = dmg,
			.designated = false,
		} );
		bd_in.chain.push_back( static_cast< int >( i ) + 1 );
	}

	const auto bd = EvaluateBestDefender( bd_in );
	const int slot = bd.selected;
	std::array< int, 2 > raw_str = { 0, 0 };
	for ( const auto& v : bd.visits ) {
		if ( v.vehicle == slot && v.strengths.has_value() ) {
			raw_str = *v.strengths;
			break;
		}
	}

	const auto att_spec = MakeDefenderProfileSpec( input.attacker );
	const auto def_spec = MakeDefenderProfileSpec( input.defenders[ static_cast< size_t >( slot - 1 ) ] );
	const bool is_psi = ( att_spec.weapon < 0 || def_spec.armor < 0 );
	const int wa = is_psi ? att_spec.reactor : 1;
	const int wd = is_psi ? def_spec.reactor : 1;
	const int mode = ( att_spec.triad == CombatTriad::Air && def_spec.triad == CombatTriad::Air && ( def_spec.abilities & TACTICAL_ABIL_SAM ) != 0 )
		? 26
		: 0;

	const int d_dmg_init = ( slot == 1 ) ? input.damage : 0;
	const int max_ahp = 10 * att_spec.reactor;
	const int max_dhp = 10 * def_spec.reactor;
	const int ahp = max_ahp;
	const int dhp = max_dhp - d_dmg_init;

	const int num = ( raw_str[ 0 ] * ( ahp / wa ) * 8 ) / 10;
	const int den = ( raw_str[ 1 ] * ( dhp / wd ) ) / ( 10 * def_spec.reactor ) + 1;
	const int eval_score = num / den;

	MsvcrtRng rng{ input.seed };
	int ad = 0;
	int dd = d_dmg_init;
	std::vector< std::array< int, 2 > > round_dmg;
	while ( ad < max_ahp && dd < max_dhp ) {
		const int a_roll = rng.NextBounded( raw_str[ 0 ] );
		const int d_roll = rng.NextBounded( raw_str[ 1 ] );
		if ( a_roll > d_roll ) {
			dd += wd;
		}
		else {
			ad += wa;
		}
		round_dmg.push_back( { ad, dd } );
	}

	return AirBattleOutput{
		.defender_slot = slot,
		.mode = mode,
		.raw_strengths = raw_str,
		.damage_weights = { wa, wd },
		.evaluation_score = eval_score,
		.round_damage = std::move( round_dmg ),
		.rng_state = rng.state,
	};
}

inline EliminationOutput EvaluateElimination( const EliminationInput& input ) {
	const int k = static_cast< int >( input.profiles.size() );
	if ( k < 1 || k > 5 || input.target < 0 || input.target >= k || input.turn < 0 ) {
		throw std::out_of_range( "Invalid elimination input" );
	}

	const int def_faction = ( input.profiles[ 0 ] == EliminationProfile::Native ) ? 0 : 2;
	const int total = k + 2;

	struct Veh {
		int orig = 0;
		int faction = 1;
		std::array< int, 2 > xy = { 0, 0 };
		bool is_combat = true;
		int prev = -1;
		int next = -1;
	};

	std::vector< Veh > vehs( static_cast< size_t >( total ) );
	int att_idx = 0;
	int uninv_idx = 0;
	std::vector< int > def_idxs;
	def_idxs.reserve( static_cast< size_t >( k ) );

	if ( input.layout == EliminationLayout::AttackerFirst ) {
		att_idx = 0;
		for ( int i = 1; i <= k; ++i ) def_idxs.push_back( i );
		uninv_idx = k + 1;
	}
	else if ( input.layout == EliminationLayout::Interleaved ) {
		def_idxs.push_back( 0 );
		att_idx = 1;
		for ( int i = 2; i <= k; ++i ) def_idxs.push_back( i );
		uninv_idx = k + 1;
	}
	else {
		uninv_idx = 0;
		for ( int i = 1; i <= k; ++i ) def_idxs.push_back( i );
		att_idx = k + 1;
	}

	vehs[ static_cast< size_t >( att_idx ) ] = Veh{ att_idx, 1, { 0, 0 }, true, -1, -1 };
	vehs[ static_cast< size_t >( uninv_idx ) ] = Veh{ uninv_idx, 1, { 4, 0 }, true, -1, -1 };
	for ( int i = 0; i < k; ++i ) {
		const int idx = def_idxs[ static_cast< size_t >( i ) ];
		const bool combat = ( input.profiles[ static_cast< size_t >( i ) ] == EliminationProfile::Combat || input.profiles[ static_cast< size_t >( i ) ] == EliminationProfile::Native );
		vehs[ static_cast< size_t >( idx ) ] = Veh{ idx, def_faction, { 2, 0 }, combat, -1, -1 };
	}

	std::vector< int > chain = def_idxs;
	if ( input.reverse ) {
		std::reverse( chain.begin(), chain.end() );
	}
	for ( int pos = 0; pos < k; ++pos ) {
		const int idx = chain[ static_cast< size_t >( pos ) ];
		vehs[ static_cast< size_t >( idx ) ].prev = ( pos > 0 ) ? chain[ static_cast< size_t >( pos - 1 ) ] : -1;
		vehs[ static_cast< size_t >( idx ) ].next = ( pos + 1 < k ) ? chain[ static_cast< size_t >( pos + 1 ) ] : -1;
	}

	EliminationOutput out{};
	for ( int f = 0; f < 3; ++f ) {
		out.active[ static_cast< size_t >( f ) ].assign( static_cast< size_t >( total ), 0 );
		out.lost[ static_cast< size_t >( f ) ].assign( static_cast< size_t >( total ), 0 );
	}
	for ( const auto& v : vehs ) {
		out.active[ static_cast< size_t >( v.faction ) ][ static_cast< size_t >( v.orig ) ] += 1;
		if ( v.is_combat ) {
			out.combat_totals[ static_cast< size_t >( v.faction ) ] += 1;
		}
	}

	const int target_idx = def_idxs[ static_cast< size_t >( input.target ) ];
	out.selected_ids = { target_idx, att_idx, uninv_idx, chain.back(), att_idx };

	const auto kill_one = [ & ]( const int vid ) {
		const Veh v = vehs[ static_cast< size_t >( vid ) ];
		out.removal_order.push_back( v.orig );
		if ( v.prev != -1 ) vehs[ static_cast< size_t >( v.prev ) ].next = v.next;
		if ( v.next != -1 ) vehs[ static_cast< size_t >( v.next ) ].prev = v.prev;

		out.active[ static_cast< size_t >( v.faction ) ][ static_cast< size_t >( v.orig ) ] -= 1;
		out.lost[ static_cast< size_t >( v.faction ) ][ static_cast< size_t >( v.orig ) ] += 1;
		if ( v.is_combat ) {
			out.combat_totals[ static_cast< size_t >( v.faction ) ] -= 1;
		}
		out.counters[ 0 ] += 1;
		if ( v.faction == 0 ) {
			out.counters[ 2 ] += ( WildNativeMorale( input.turn ) + 1 ) * 10;
		}

		vehs.erase( vehs.begin() + vid );
		for ( auto& u : vehs ) {
			if ( u.prev > vid ) --u.prev;
			if ( u.next > vid ) --u.next;
		}
		for ( int& slot : out.selected_ids ) {
			if ( slot == vid ) slot = -1;
			else if ( slot > vid )
				--slot;
		}
	};

	if ( input.operation == EliminationOperation::Unit ) {
		kill_one( target_idx );
		out.single_kill_result = 1;
	}
	else {
		int cur = target_idx;
		while ( vehs[ static_cast< size_t >( cur ) ].prev != -1 ) {
			cur = vehs[ static_cast< size_t >( cur ) ].prev;
		}
		while ( cur != -1 ) {
			int nxt = vehs[ static_cast< size_t >( cur ) ].next;
			kill_one( cur );
			if ( nxt > cur ) --nxt;
			cur = nxt;
		}
	}

	bool mid_occupied = false;
	out.vehicle_count = static_cast< int >( vehs.size() );
	out.survivors.reserve( vehs.size() );
	for ( const auto& v : vehs ) {
		if ( v.xy[ 0 ] == 2 && v.xy[ 1 ] == 0 ) {
			mid_occupied = true;
		}
		out.survivors.push_back( EliminationSurvivor{
			.original_slot = v.orig,
			.faction = v.faction,
			.xy = v.xy,
			.previous = v.prev,
			.next = v.next,
		} );
	}
	out.tile_items = { 2u, mid_occupied ? 2u : 0u, 2u };
	return out;
}

inline AmphibiousOutput EvaluateAmphibious( const AmphibiousInput& input ) {
	if ( input.origin_altitude < 0 || input.origin_altitude > 7 || input.target_altitude < 0 || input.target_altitude > 7 ) {
		throw std::out_of_range( "Invalid amphibious altitude" );
	}

	const int src_water = ( input.origin_altitude < 3 ) ? 1 : 0;
	const int tgt_water = ( input.target_altitude < 3 ) ? 1 : 0;
	const int tgt_base_slot = !input.target_base ? -1 : ( input.source_base ? 1 : 0 );

	bool allow = true;
	std::optional< std::string > message;
	if ( input.gate == AmphibiousGate::Destination ) {
		if ( tgt_water == 1 ) {
			if ( input.target_base && input.pods ) {
				allow = true;
			}
			else if ( input.target_base ) {
				allow = false;
				if ( input.feedback == AmphibiousFeedback::Local ) {
					message = "AMPHIBBASE";
				}
			}
			else {
				allow = false;
			}
		}
	}
	else {
		if ( src_water == 1 && input.plan == TacticalUnitPlan::Combat && !input.pods ) {
			allow = false;
			if ( input.feedback == AmphibiousFeedback::Local ) {
				message = input.source_base ? "AMPHIBBASE" : "NOTAMPHIB";
			}
		}
	}

	return AmphibiousOutput{
		.allow = allow,
		.message = message,
		.substitution = message.has_value() ? "amphibious_pods" : "",
		.source_water = src_water,
		.target_water = tgt_water,
		.target_base_slot = tgt_base_slot,
		.triad = 0,
	};
}

}// namespace game::backend::combat
