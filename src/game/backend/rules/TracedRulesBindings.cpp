#include "game/backend/rules/TracedRulesBindings.h"

#include "game/backend/ai/DesignSelector.h"
#include "game/backend/ai/ScoreRules.h"
#include "game/backend/base/BaseCaptureRules.h"
#include "game/backend/base/BaseGrowthLifecycleRules.h"
#include "game/backend/base/BaseProductionQuoteRules.h"
#include "game/backend/base/CommerceRules.h"
#include "game/backend/base/EnergyAllocationRules.h"
#include "game/backend/base/FacilityUpkeepRules.h"
#include "game/backend/base/GarrisonPsychRules.h"
#include "game/backend/base/HurryCostRules.h"
#include "game/backend/base/OrbitalOutputRules.h"
#include "game/backend/base/SpecialistRules.h"
#include "game/backend/combat/ArtilleryRules.h"
#include "game/backend/combat/BaseMoraleRules.h"
#include "game/backend/combat/BestDefenderRules.h"
#include "game/backend/combat/InterceptorRules.h"
#include "game/backend/combat/PlanetaryWeaponRules.h"
#include "game/backend/combat/StrategicPsiRules.h"
#include "game/backend/combat/TacticalPromotionRules.h"
#include "game/backend/combat/TacticalResolutionRules.h"
#include "game/backend/combat/TacticalStrengthRules.h"
#include "game/backend/combat/TerrainDefenseRules.h"
#include "game/backend/council/VoteRules.h"
#include "game/backend/diplomacy/AtrocityRules.h"
#include "game/backend/diplomacy/FrictionRules.h"
#include "game/backend/ecology/EcoDamageRules.h"
#include "game/backend/espionage/MindControlPricing.h"
#include "game/backend/espionage/ProbeMorale.h"
#include "game/backend/faction/SocialEngineeringRules.h"
#include "game/backend/map/MapClimateElevationRules.h"
#include "game/backend/map/MovementStepRules.h"
#include "game/backend/map/SeededBonusPodRules.h"
#include "game/backend/map/TerraformingCostRules.h"
#include "game/backend/map/TileYieldRules.h"
#include "game/backend/map/ZoneOfControl.h"
#include "game/backend/rules/FactionActionScoreRules.h"
#include "game/backend/technology/TechAiValuationRules.h"
#include "game/backend/unit/PrototypeAbilityCost.h"
#include "game/backend/unit/UnitMobilityRules.h"
#include "game/backend/unit/UnitRepairRules.h"

#include "gse/Exception.h"
#include "gse/ExecutionPointer.h"
#include "gse/GSE.h"
#include "gse/callable/Native.h"
#include "gse/context/Context.h"
#include "gse/context/GlobalContext.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Null.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"
#include "gse/value/Undefined.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdint>
#include <exception>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <vector>

namespace game::backend::rules {
namespace {

using Props = gse::value::object_properties_t;
using Elements = gse::value::array_elements_t;

const Props& ExpectOptionsArg( GSE_CALLABLE, const gse::value::function_arguments_t& arguments ) {
	(void)gc_space;
	if ( arguments.size() != 1 ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Expected 1 object argument, found " + std::to_string( arguments.size() ) );
	}
	const auto* val = arguments.at( 0 )->Deref();
	if ( val->type != gse::VT_OBJECT ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Argument 0 must be an Object, found " + val->GetTypeString() );
	}
	return static_cast< const gse::value::Object* >( val )->value;
}

const gse::Value* FindProp( const Props& obj, const std::string& key ) {
	const auto it = obj.find( key );
	if ( it == obj.end() ) {
		return nullptr;
	}
	const auto* val = it->second->Deref();
	if ( val->type == gse::VT_NULL || val->type == gse::VT_UNDEFINED ) {
		return nullptr;
	}
	return val;
}

int GetInt( GSE_CALLABLE, const Props& obj, const std::string& key, int def = 0 ) {
	(void)gc_space;
	const auto* val = FindProp( obj, key );
	if ( !val ) {
		return def;
	}
	if ( val->type != gse::VT_INT ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Property '" + key + "' must be Int, found " + val->GetTypeString() );
	}
	return static_cast< int >( static_cast< const gse::value::Int* >( val )->value );
}

int64_t GetInt64( GSE_CALLABLE, const Props& obj, const std::string& key, int64_t def = 0 ) {
	(void)gc_space;
	const auto* val = FindProp( obj, key );
	if ( !val ) {
		return def;
	}
	if ( val->type != gse::VT_INT ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Property '" + key + "' must be Int, found " + val->GetTypeString() );
	}
	return static_cast< const gse::value::Int* >( val )->value;
}

uint32_t GetUInt32( GSE_CALLABLE, const Props& obj, const std::string& key, uint32_t def = 0u ) {
	return static_cast< uint32_t >( GetInt64( GSE_CALL, obj, key, static_cast< int64_t >( def ) ) );
}

std::optional< int > GetOptInt( GSE_CALLABLE, const Props& obj, const std::string& key ) {
	(void)gc_space;
	const auto* val = FindProp( obj, key );
	if ( !val ) {
		return std::nullopt;
	}
	if ( val->type != gse::VT_INT ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Property '" + key + "' must be Int or null, found " + val->GetTypeString() );
	}
	return static_cast< int >( static_cast< const gse::value::Int* >( val )->value );
}

bool GetBool( GSE_CALLABLE, const Props& obj, const std::string& key, bool def = false ) {
	(void)gc_space;
	const auto* val = FindProp( obj, key );
	if ( !val ) {
		return def;
	}
	if ( val->type == gse::VT_BOOL ) {
		return static_cast< const gse::value::Bool* >( val )->value;
	}
	if ( val->type == gse::VT_INT ) {
		return static_cast< const gse::value::Int* >( val )->value != 0;
	}
	GSE_ERROR( gse::EC.INVALID_CALL, "Property '" + key + "' must be Bool, found " + val->GetTypeString() );
}

const Props* GetObj( GSE_CALLABLE, const Props& obj, const std::string& key ) {
	(void)gc_space;
	const auto* val = FindProp( obj, key );
	if ( !val ) {
		return nullptr;
	}
	if ( val->type != gse::VT_OBJECT ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Property '" + key + "' must be Object, found " + val->GetTypeString() );
	}
	return &static_cast< const gse::value::Object* >( val )->value;
}

const Elements* GetArr( GSE_CALLABLE, const Props& obj, const std::string& key ) {
	(void)gc_space;
	const auto* val = FindProp( obj, key );
	if ( !val ) {
		return nullptr;
	}
	if ( val->type != gse::VT_ARRAY ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Property '" + key + "' must be Array, found " + val->GetTypeString() );
	}
	return &static_cast< const gse::value::Array* >( val )->value;
}

std::vector< int > GetIntVec( GSE_CALLABLE, const Props& obj, const std::string& key ) {
	std::vector< int > out;
	const auto* arr = GetArr( GSE_CALL, obj, key );
	if ( !arr ) {
		return out;
	}
	out.reserve( arr->size() );
	for ( auto* elem : *arr ) {
		const auto* d = elem->Deref();
		if ( d->type != gse::VT_INT ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Array '" + key + "' elements must be Int" );
		}
		out.push_back( static_cast< int >( static_cast< const gse::value::Int* >( d )->value ) );
	}
	return out;
}

std::array< int, 2 > GetIntPair( GSE_CALLABLE, const Props& obj, const std::string& key, std::array< int, 2 > def ) {
	const auto* arr = GetArr( GSE_CALL, obj, key );
	if ( !arr ) {
		return def;
	}
	if ( arr->size() != 2 ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Property '" + key + "' must be an Array of length 2" );
	}
	const auto v0 = GetIntVec( GSE_CALL, obj, key );
	return { v0[ 0 ], v0[ 1 ] };
}

template< size_t N >
std::array< int, N > GetIntArrayFixed( GSE_CALLABLE, const Props& obj, const std::string& key, std::array< int, N > def = {} ) {
	const auto* arr = GetArr( GSE_CALL, obj, key );
	if ( !arr ) {
		return def;
	}
	if ( arr->size() != N ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Property '" + key + "' must be an Array of length " + std::to_string( N ) );
	}
	std::array< int, N > out = def;
	for ( size_t i = 0; i < N; ++i ) {
		const auto* d = arr->at( i )->Deref();
		if ( d->type != gse::VT_INT ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Array '" + key + "' elements must be Int" );
		}
		out[ i ] = static_cast< int >( static_cast< const gse::value::Int* >( d )->value );
	}
	return out;
}

std::string ToLower( std::string s ) {
	for ( char& c : s ) {
		c = static_cast< char >( std::tolower( static_cast< unsigned char >( c ) ) );
	}
	return s;
}

template< typename Enum >
Enum GetEnumInt( GSE_CALLABLE, const Props& obj, const std::string& key, Enum def ) {
	return static_cast< Enum >( GetInt( GSE_CALL, obj, key, static_cast< int >( def ) ) );
}

gse::Value* MakeObj( GSE_CALLABLE, Props props ) {
	return VALUEEXT( gse::value::Object, GSE_CALL, props );
}

template< typename Range >
gse::Value* MakeIntArr( GSE_CALLABLE, const Range& values ) {
	(void)ctx;
	(void)si;
	(void)ep;
	Elements elems;
	elems.reserve( values.size() );
	for ( const auto& v : values ) {
		elems.push_back( VALUE( gse::value::Int, , static_cast< int64_t >( v ) ) );
	}
	return VALUE( gse::value::Array, , elems );
}

template< typename Range >
gse::Value* MakeBoolArr( GSE_CALLABLE, const Range& values ) {
	(void)ctx;
	(void)si;
	(void)ep;
	Elements elems;
	elems.reserve( values.size() );
	for ( const bool v : values ) {
		elems.push_back( VALUE( gse::value::Bool, , v ) );
	}
	return VALUE( gse::value::Array, , elems );
}

gse::Value* MakeStrArr( GSE_CALLABLE, const std::vector< std::string >& values ) {
	(void)ctx;
	(void)si;
	(void)ep;
	Elements elems;
	elems.reserve( values.size() );
	for ( const auto& v : values ) {
		elems.push_back( VALUE( gse::value::String, , v ) );
	}
	return VALUE( gse::value::Array, , elems );
}

gse::Value* MakeOptInt( GSE_CALLABLE, const std::optional< int >& value ) {
	(void)ctx;
	(void)si;
	(void)ep;
	if ( !value.has_value() ) {
		return VALUE( gse::value::Null );
	}
	return VALUE( gse::value::Int, , *value );
}

gse::Value* MakeMoodObj( GSE_CALLABLE, const base::CitizenMood& m ) {
	return MakeObj( GSE_CALL, {
								  { "talents", VALUE( gse::value::Int, , m.talents ) },
								  { "drones", VALUE( gse::value::Int, , m.drones ) },
								  { "superdrones", VALUE( gse::value::Int, , m.superdrones ) },
							  } );
}

gse::Value* MakeAtrocitySummaryObj( GSE_CALLABLE, const std::optional< combat::AtrocityDiplomacySummary >& opt ) {
	if ( !opt.has_value() ) {
		return VALUE( gse::value::Null );
	}
	const auto& s = *opt;
	return MakeObj( GSE_CALL, {
								  { "atrocities", VALUE( gse::value::Int, , s.atrocities ) },
								  { "blemishes", VALUE( gse::value::Int, , s.blemishes ) },
								  { "major_atrocities", VALUE( gse::value::Int, , s.major_atrocities ) },
								  { "notice_turns_slot", VALUE( gse::value::Int, , s.notice_turns_slot ) },
								  { "reputation", VALUE( gse::value::Int, , s.reputation ) },
								  { "sanctions", VALUE( gse::value::Int, , s.sanctions ) },
								  { "victim_agenda", VALUE( gse::value::Int, , s.victim_agenda ) },
								  { "victim_player_flags", VALUE( gse::value::Int, , static_cast< int64_t >( s.victim_player_flags ) ) },
								  { "victim_status", VALUE( gse::value::Int, , static_cast< int64_t >( s.victim_status ) ) },
							  } );
}

// ---------- Combat parsers ----------

combat::CombatTriad ParseTriad( GSE_CALLABLE, const Props& obj, const std::string& key, combat::CombatTriad def = combat::CombatTriad::Land ) {
	(void)gc_space;
	const auto* val = FindProp( obj, key );
	if ( !val ) {
		return def;
	}
	if ( val->type == gse::VT_INT ) {
		return static_cast< combat::CombatTriad >( static_cast< const gse::value::Int* >( val )->value );
	}
	if ( val->type == gse::VT_STRING ) {
		const auto s = ToLower( static_cast< const gse::value::String* >( val )->value );
		if ( s == "land" ) return combat::CombatTriad::Land;
		if ( s == "sea" ) return combat::CombatTriad::Sea;
		if ( s == "air" ) return combat::CombatTriad::Air;
	}
	GSE_ERROR( gse::EC.INVALID_CALL, "Invalid triad for '" + key + "'" );
}

combat::TacticalUnitSpec ParseTacticalUnit( GSE_CALLABLE, const Props& obj ) {
	combat::TacticalUnitSpec u{};
	u.triad = ParseTriad( GSE_CALL, obj, "triad", u.triad );
	u.speed = GetInt( GSE_CALL, obj, "speed", u.speed );
	u.weapon = GetInt( GSE_CALL, obj, "weapon", u.weapon );
	u.armor = GetInt( GSE_CALL, obj, "armor", u.armor );
	u.resonance_weapon = GetBool( GSE_CALL, obj, "resonance_weapon", u.resonance_weapon );
	u.resonance_armor = GetBool( GSE_CALL, obj, "resonance_armor", u.resonance_armor );
	u.reactor = GetInt( GSE_CALL, obj, "reactor", u.reactor );
	u.morale = GetInt( GSE_CALL, obj, "morale", u.morale );
	u.social_morale = GetInt( GSE_CALL, obj, "social_morale", u.social_morale );
	u.faction_psi = GetInt( GSE_CALL, obj, "faction_psi", u.faction_psi );
	u.planet = GetInt( GSE_CALL, obj, "planet", u.planet );
	u.altitude = GetInt( GSE_CALL, obj, "altitude", u.altitude );
	u.abilities = GetUInt32( GSE_CALL, obj, "abilities", u.abilities );
	u.plan = GetEnumInt< combat::TacticalUnitPlan >( GSE_CALL, obj, "plan", u.plan );
	u.is_wild = GetBool( GSE_CALL, obj, "is_wild", u.is_wild );
	return u;
}

combat::ResolutionUnit ParseResolutionUnit( GSE_CALLABLE, const Props& obj ) {
	combat::ResolutionUnit u{};
	u.triad = ParseTriad( GSE_CALL, obj, "triad", u.triad );
	u.plan = GetEnumInt< combat::ResolutionPlan >( GSE_CALL, obj, "plan", u.plan );
	u.reactor = GetInt( GSE_CALL, obj, "reactor", u.reactor );
	u.damage = GetInt( GSE_CALL, obj, "damage", u.damage );
	return u;
}

combat::DefenderUnitInput ParseDefenderUnit( GSE_CALLABLE, const Props& obj ) {
	combat::DefenderUnitInput u{};
	u.profile = GetEnumInt< combat::DefenderProfile >( GSE_CALL, obj, "profile", u.profile );
	u.morale = GetInt( GSE_CALL, obj, "morale", u.morale );
	u.damage = GetInt( GSE_CALL, obj, "damage", u.damage );
	u.designated = GetBool( GSE_CALL, obj, "designated", u.designated );
	return u;
}

// ============================================================================
// Domain 1: Combat & Tactical Combat
// ============================================================================

gse::Value* BuildCombatBindings( GSE_CALLABLE ) {
	Props api = {
		{ "strategic_psi", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
	combat::StrategicPsiInput in{};
	in.faction = GetInt( GSE_CALL, o, "faction", in.faction );
	in.faction_psi_percent = GetInt( GSE_CALL, o, "faction_psi_percent", in.faction_psi_percent );
	in.enemy_best_weapon = GetInt( GSE_CALL, o, "enemy_best_weapon", in.enemy_best_weapon );
	in.enemy_best_armor = GetInt( GSE_CALL, o, "enemy_best_armor", in.enemy_best_armor );
	in.land_psi_offense = GetInt( GSE_CALL, o, "land_psi_offense", in.land_psi_offense );
	in.land_psi_defense = GetInt( GSE_CALL, o, "land_psi_defense", in.land_psi_defense );
	in.dream_twister_owner = GetOptInt( GSE_CALL, o, "dream_twister_owner" );
	in.neural_amplifier_owner = GetOptInt( GSE_CALL, o, "neural_amplifier_owner" );
	try {
		const auto r = combat::EvaluateStrategicPsi( in );
		return MakeObj( GSE_CALL, {
									  { "weapon_score", VALUE( gse::value::Int, , r.weapon_score ) },
									  { "armor_score", VALUE( gse::value::Int, , r.armor_score ) },
								  } );
	}
	catch ( const std::exception& e ) {
		GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
	}
} )
}// namespace
,
	{ "terrain_defense", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
combat::TerrainDefenseInput in{};
in.altitude = GetInt( GSE_CALL, o, "altitude", in.altitude );
in.rockiness = GetInt( GSE_CALL, o, "rockiness", in.rockiness );
in.surface = GetEnumInt< combat::TerrainSurface >( GSE_CALL, o, "surface", in.surface );
in.feature = GetEnumInt< combat::TerrainFeature >( GSE_CALL, o, "feature", in.feature );
in.pholus_owner = GetInt( GSE_CALL, o, "pholus_owner", in.pholus_owner );
if ( const auto* def = GetObj( GSE_CALL, o, "defender" ) ) {
	in.defender.triad = ParseTriad( GSE_CALL, *def, "triad", in.defender.triad );
	in.defender.is_native = GetBool( GSE_CALL, *def, "is_native", false );
	in.defender.faction = GetInt( GSE_CALL, *def, "faction", 0 );
}
if ( const auto* att = GetObj( GSE_CALL, o, "attacker" ) ) {
	in.has_attacker = true;
	in.attacker.triad = ParseTriad( GSE_CALL, *att, "triad", in.attacker.triad );
	in.attacker.is_native = GetBool( GSE_CALL, *att, "is_native", false );
	in.attacker.faction = GetInt( GSE_CALL, *att, "faction", 0 );
}
in.has_attacker = GetBool( GSE_CALL, o, "has_attacker", in.has_attacker );
try {
	const auto r = combat::EvaluateTerrainDefense( in );
	return MakeObj( GSE_CALL, {
								  { "factor_half_units", VALUE( gse::value::Int, , r.factor_half_units ) },
								  { "terrain_label", VALUE( gse::value::Int, , static_cast< int >( r.terrain_label ) ) },
							  } );
}
catch ( const std::exception& e ) {
	GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
}
}// namespace game::backend::rules
 )
 }
 ,
	 { "base_morale", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::BaseMoraleInput in{};
 in.pending_morale = GetInt( GSE_CALL, o, "pending_morale", in.pending_morale );
 in.faction_psi = GetInt( GSE_CALL, o, "faction_psi", in.faction_psi );
 in.facilities = GetUInt32( GSE_CALL, o, "facilities", in.facilities );
 in.owned_projects = GetUInt32( GSE_CALL, o, "owned_projects", in.owned_projects );
 try {
	 const auto r = combat::EvaluateBaseMoraleModifiers( in );
	 return MakeObj( GSE_CALL, {
								   { "conventional_land", VALUE( gse::value::Int, , r.conventional_land ) },
								   { "conventional_sea", VALUE( gse::value::Int, , r.conventional_sea ) },
								   { "conventional_air", VALUE( gse::value::Int, , r.conventional_air ) },
								   { "breeding_modifier", VALUE( gse::value::Int, , r.breeding_modifier ) },
								   { "native_lifecycle_modifier", VALUE( gse::value::Int, , r.native_lifecycle_modifier ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "artillery_strengths", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::ArtilleryStrengthInput in{};
 in.mode = GetEnumInt< combat::ArtilleryMode >( GSE_CALL, o, "mode", in.mode );
 if ( const auto* att = GetObj( GSE_CALL, o, "attacker" ) ) {
	 in.attacker.triad = ParseTriad( GSE_CALL, *att, "triad", in.attacker.triad );
	 in.attacker.altitude = GetInt( GSE_CALL, *att, "altitude", in.attacker.altitude );
	 in.attacker.weapon = GetInt( GSE_CALL, *att, "weapon", in.attacker.weapon );
	 in.attacker.armor = GetInt( GSE_CALL, *att, "armor", in.attacker.armor );
	 in.attacker.morale = GetInt( GSE_CALL, *att, "morale", in.attacker.morale );
 }
 if ( const auto* def = GetObj( GSE_CALL, o, "defender" ) ) {
	 in.defender.triad = ParseTriad( GSE_CALL, *def, "triad", in.defender.triad );
	 in.defender.altitude = GetInt( GSE_CALL, *def, "altitude", in.defender.altitude );
	 in.defender.weapon = GetInt( GSE_CALL, *def, "weapon", in.defender.weapon );
	 in.defender.armor = GetInt( GSE_CALL, *def, "armor", in.defender.armor );
	 in.defender.morale = GetInt( GSE_CALL, *def, "morale", in.defender.morale );
 }
 in.bunker = GetBool( GSE_CALL, o, "bunker", in.bunker );
 in.sensor = GetEnumInt< combat::SensorPlacement >( GSE_CALL, o, "sensor", in.sensor );
 in.altitude_percent = GetInt( GSE_CALL, o, "altitude_percent", in.altitude_percent );
 in.land_guns_percent = GetInt( GSE_CALL, o, "land_guns_percent", in.land_guns_percent );
 in.sensor_percent = GetInt( GSE_CALL, o, "sensor_percent", in.sensor_percent );
 try {
	 const auto r = combat::EvaluateArtilleryStrengths( in );
	 Elements am, dm;
	 for ( const auto& m : r.attacker_modifiers ) {
		 am.push_back( MakeObj( GSE_CALL, {
											  { "label", VALUE( gse::value::Int, , static_cast< int >( m.label ) ) },
											  { "percent", VALUE( gse::value::Int, , m.percent ) },
										  } ) );
	 }
	 for ( const auto& m : r.defender_modifiers ) {
		 dm.push_back( MakeObj( GSE_CALL, {
											  { "label", VALUE( gse::value::Int, , static_cast< int >( m.label ) ) },
											  { "percent", VALUE( gse::value::Int, , m.percent ) },
										  } ) );
	 }
	 std::optional< int > tlabel;
	 if ( r.terrain_label.has_value() ) {
		 tlabel = static_cast< int >( *r.terrain_label );
	 }
	 return MakeObj( GSE_CALL, {
								   { "strengths", MakeIntArr( GSE_CALL, r.strengths ) },
								   { "morale", MakeIntArr( GSE_CALL, r.morale ) },
								   { "attacker_modifiers", VALUE( gse::value::Array, , am ) },
								   { "defender_modifiers", VALUE( gse::value::Array, , dm ) },
								   { "battle_state", MakeIntArr( GSE_CALL, r.battle_state ) },
								   { "terrain_label", MakeOptInt( GSE_CALL, tlabel ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "interceptor_dispatch", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::InterceptorDispatchInput in{};
 in.map_width = GetInt( GSE_CALL, o, "map_width", in.map_width );
 in.map_height = GetInt( GSE_CALL, o, "map_height", in.map_height );
 in.defending_faction = GetInt( GSE_CALL, o, "defending_faction", in.defending_faction );
 in.flat = GetBool( GSE_CALL, o, "flat", in.flat );
 in.target = GetIntPair( GSE_CALL, o, "target", in.target );
 if ( const auto* units = GetArr( GSE_CALL, o, "units" ) ) {
	 for ( auto* elem : *units ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) {
			 GSE_ERROR( gse::EC.INVALID_CALL, "units elements must be Object" );
		 }
		 const auto& uo = static_cast< const gse::value::Object* >( d )->value;
		 combat::InterceptorUnitInput u{};
		 u.position = GetIntPair( GSE_CALL, uo, "position", u.position );
		 u.site = GetEnumInt< combat::StationSite >( GSE_CALL, uo, "site", u.site );
		 u.owner = GetInt( GSE_CALL, uo, "owner", u.owner );
		 u.triad = ParseTriad( GSE_CALL, uo, "triad", u.triad );
		 u.air_superiority = GetBool( GSE_CALL, uo, "air_superiority", u.air_superiority );
		 u.carrier_deck = GetBool( GSE_CALL, uo, "carrier_deck", u.carrier_deck );
		 u.offense = GetInt( GSE_CALL, uo, "offense", u.offense );
		 u.reactor = GetInt( GSE_CALL, uo, "reactor", u.reactor );
		 u.damage = GetInt( GSE_CALL, uo, "damage", u.damage );
		 u.state = GetUInt32( GSE_CALL, uo, "state", u.state );
		 u.order = GetInt( GSE_CALL, uo, "order", u.order );
		 in.units.push_back( u );
	 }
 }
 try {
	 const auto r = combat::EvaluateInterceptorDispatch( in );
	 Elements units_out, tiles_out;
	 for ( const auto& u : r.units ) {
		 units_out.push_back( MakeObj( GSE_CALL, {
													 { "position", MakeIntArr( GSE_CALL, u.position ) },
													 { "state", VALUE( gse::value::Int, , static_cast< int64_t >( u.state ) ) },
													 { "damage", VALUE( gse::value::Int, , u.damage ) },
													 { "order", VALUE( gse::value::Int, , u.order ) },
													 { "previous", VALUE( gse::value::Int, , u.previous ) },
													 { "next", VALUE( gse::value::Int, , u.next ) },
												 } ) );
	 }
	 for ( const auto& t : r.tiles ) {
		 tiles_out.push_back( MakeObj( GSE_CALL, {
													 { "position", MakeIntArr( GSE_CALL, t.position ) },
													 { "items", VALUE( gse::value::Int, , static_cast< int64_t >( t.items ) ) },
													 { "occupant", VALUE( gse::value::Int, , t.occupant ) },
												 } ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "dispatched", VALUE( gse::value::Int, , r.dispatched ) },
								   { "lift", MakeObj( GSE_CALL, {
																	{ "position", MakeIntArr( GSE_CALL, r.lift.position ) },
																	{ "vehicle", VALUE( gse::value::Int, , r.lift.vehicle ) },
																} ) },
								   { "units", VALUE( gse::value::Array, , units_out ) },
								   { "tiles", VALUE( gse::value::Array, , tiles_out ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "tactical_strength", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::TacticalStrengthInput in{};
 if ( const auto* att = GetObj( GSE_CALL, o, "attacker" ) ) {
	 in.attacker = ParseTacticalUnit( GSE_CALL, *att );
 }
 if ( const auto* def = GetObj( GSE_CALL, o, "defender" ) ) {
	 in.defender = ParseTacticalUnit( GSE_CALL, *def );
 }
 in.terrain = GetEnumInt< combat::TacticalTerrainKind >( GSE_CALL, o, "terrain", in.terrain );
 in.bunker = GetBool( GSE_CALL, o, "bunker", in.bunker );
 in.sensor = GetBool( GSE_CALL, o, "sensor", in.sensor );
 in.base_population = GetInt( GSE_CALL, o, "base_population", in.base_population );
 in.facilities = GetUInt32( GSE_CALL, o, "facilities", in.facilities );
 in.project = GetEnumInt< combat::TacticalProject >( GSE_CALL, o, "project", in.project );
 in.fanatic = GetBool( GSE_CALL, o, "fanatic", in.fanatic );
 in.turn = GetInt( GSE_CALL, o, "turn", in.turn );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.mode = GetEnumInt< combat::TacticalCombatMode >( GSE_CALL, o, "mode", in.mode );
 in.allow_artillery_duel = GetBool( GSE_CALL, o, "allow_artillery_duel", in.allow_artillery_duel );
 in.allow_air_dogfight = GetBool( GSE_CALL, o, "allow_air_dogfight", in.allow_air_dogfight );
 if ( const auto* rc = GetObj( GSE_CALL, o, "rules" ) ) {
	 in.rules.psi_land_offense = GetInt( GSE_CALL, *rc, "psi_land_offense", in.rules.psi_land_offense );
	 in.rules.psi_land_defense = GetInt( GSE_CALL, *rc, "psi_land_defense", in.rules.psi_land_defense );
	 in.rules.psi_nonland_offense = GetInt( GSE_CALL, *rc, "psi_nonland_offense", in.rules.psi_nonland_offense );
	 in.rules.psi_nonland_defense = GetInt( GSE_CALL, *rc, "psi_nonland_defense", in.rules.psi_nonland_defense );
	 in.rules.mobile_open_percent = GetInt( GSE_CALL, *rc, "mobile_open_percent", in.rules.mobile_open_percent );
	 in.rules.infantry_base_percent = GetInt( GSE_CALL, *rc, "infantry_base_percent", in.rules.infantry_base_percent );
	 in.rules.base_intrinsic_percent = GetInt( GSE_CALL, *rc, "base_intrinsic_percent", in.rules.base_intrinsic_percent );
	 in.rules.fanatic_percent = GetInt( GSE_CALL, *rc, "fanatic_percent", in.rules.fanatic_percent );
	 in.rules.jammer_percent = GetInt( GSE_CALL, *rc, "jammer_percent", in.rules.jammer_percent );
	 in.rules.trance_percent = GetInt( GSE_CALL, *rc, "trance_percent", in.rules.trance_percent );
	 in.rules.empath_percent = GetInt( GSE_CALL, *rc, "empath_percent", in.rules.empath_percent );
	 in.rules.aaa_percent = GetInt( GSE_CALL, *rc, "aaa_percent", in.rules.aaa_percent );
	 in.rules.air_superiority_percent = GetInt( GSE_CALL, *rc, "air_superiority_percent", in.rules.air_superiority_percent );
	 in.rules.ground_strike_penalty_percent = GetInt( GSE_CALL, *rc, "ground_strike_penalty_percent", in.rules.ground_strike_penalty_percent );
	 in.rules.sensor_percent = GetInt( GSE_CALL, *rc, "sensor_percent", in.rules.sensor_percent );
	 in.rules.planet_per_level_percent = GetInt( GSE_CALL, *rc, "planet_per_level_percent", in.rules.planet_per_level_percent );
	 in.rules.port_bonus_percent = GetInt( GSE_CALL, *rc, "port_bonus_percent", in.rules.port_bonus_percent );
	 in.rules.elevation_percent = GetInt( GSE_CALL, *rc, "elevation_percent", in.rules.elevation_percent );
 }
 try {
	 const auto r = combat::EvaluateTacticalStrength( in );
	 Elements am, dm;
	 for ( const auto& m : r.attacker_modifiers ) {
		 am.push_back( MakeObj( GSE_CALL, {
											  { "label", VALUE( gse::value::String, , std::string( combat::TacticalModifierLabelName( m.label ) ) ) },
											  { "percent", VALUE( gse::value::Int, , m.percent ) },
										  } ) );
	 }
	 for ( const auto& m : r.defender_modifiers ) {
		 dm.push_back( MakeObj( GSE_CALL, {
											  { "label", VALUE( gse::value::String, , std::string( combat::TacticalModifierLabelName( m.label ) ) ) },
											  { "percent", VALUE( gse::value::Int, , m.percent ) },
										  } ) );
	 }
	 std::optional< int > tlabel;
	 if ( r.terrain_label.has_value() ) {
		 tlabel = static_cast< int >( *r.terrain_label );
	 }
	 return MakeObj( GSE_CALL, {
								   { "strengths", MakeIntArr( GSE_CALL, r.strengths ) },
								   { "morale", MakeIntArr( GSE_CALL, r.morale ) },
								   { "attacker_modifiers", VALUE( gse::value::Array, , am ) },
								   { "defender_modifiers", VALUE( gse::value::Array, , dm ) },
								   { "battle_state", MakeIntArr( GSE_CALL, r.battle_state ) },
								   { "terrain_label", MakeOptInt( GSE_CALL, tlabel ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "best_defender", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::BestDefenderInput in{};
 if ( const auto* att = GetObj( GSE_CALL, o, "attacker" ) ) {
	 in.attacker = ParseDefenderUnit( GSE_CALL, *att );
 }
 if ( const auto* stack = GetArr( GSE_CALL, o, "stack" ) ) {
	 for ( auto* elem : *stack ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) {
			 GSE_ERROR( gse::EC.INVALID_CALL, "stack elements must be Object" );
		 }
		 in.stack.push_back( ParseDefenderUnit( GSE_CALL, static_cast< const gse::value::Object* >( d )->value ) );
	 }
 }
 in.chain = GetIntVec( GSE_CALL, o, "chain" );
 if ( in.chain.empty() ) {
	 for ( size_t i = 0; i < in.stack.size(); ++i ) {
		 in.chain.push_back( static_cast< int >( i ) + 1 );
	 }
 }
 in.start = GetInt( GSE_CALL, o, "start", in.start );
 in.site = GetEnumInt< combat::DefenderSite >( GSE_CALL, o, "site", in.site );
 in.prefer_artillery = GetBool( GSE_CALL, o, "prefer_artillery", in.prefer_artillery );
 try {
	 const auto r = combat::EvaluateBestDefender( in );
	 Elements visits;
	 for ( const auto& v : r.visits ) {
		 gse::Value* strengths_val = v.strengths.has_value()
			 ? MakeIntArr( GSE_CALL, *v.strengths )
			 : static_cast< gse::Value* >( VALUE( gse::value::Null ) );
		 visits.push_back( MakeObj( GSE_CALL, {
												  { "vehicle", VALUE( gse::value::Int, , v.vehicle ) },
												  { "strengths", strengths_val },
												  { "score", MakeOptInt( GSE_CALL, v.score ) },
												  { "leader", MakeOptInt( GSE_CALL, v.leader ) },
											  } ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "selected", VALUE( gse::value::Int, , r.selected ) },
								   { "visits", VALUE( gse::value::Array, , visits ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "promote", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::PromoteInput in{};
 in.morale = GetInt( GSE_CALL, o, "morale", in.morale );
 in.social = GetInt( GSE_CALL, o, "social", in.social );
 in.faction_morale = GetInt( GSE_CALL, o, "faction_morale", in.faction_morale );
 in.home = GetEnumInt< combat::PromotionHomeKind >( GSE_CALL, o, "home", in.home );
 in.weapon = GetEnumInt< combat::PromotionWeaponKind >( GSE_CALL, o, "weapon", in.weapon );
 in.plan = GetEnumInt< combat::PromotionPlanKind >( GSE_CALL, o, "plan", in.plan );
 in.missile = GetBool( GSE_CALL, o, "missile", in.missile );
 in.armor = GetInt( GSE_CALL, o, "armor", in.armor );
 in.command_nexus = GetEnumInt< combat::PromotionProjectOwner >( GSE_CALL, o, "command_nexus", in.command_nexus );
 in.citizens_defense = GetEnumInt< combat::PromotionProjectOwner >( GSE_CALL, o, "citizens_defense", in.citizens_defense );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 try {
	 const auto r = combat::EvaluatePromote( in );
	 return MakeObj( GSE_CALL, {
								   { "morale", VALUE( gse::value::Int, , r.morale ) },
								   { "effective_before", VALUE( gse::value::Int, , r.effective_before ) },
								   { "effective_after", VALUE( gse::value::Int, , r.effective_after ) },
								   { "damage", VALUE( gse::value::Int, , r.damage ) },
								   { "movement_spent", VALUE( gse::value::Int, , r.movement_spent ) },
								   { "state", VALUE( gse::value::Int, , static_cast< int64_t >( r.state ) ) },
								   { "seed_after", VALUE( gse::value::Int, , static_cast< int64_t >( r.seed_after ) ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "monolith", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::MonolithInput in{};
 in.morale = GetInt( GSE_CALL, o, "morale", in.morale );
 in.social = GetInt( GSE_CALL, o, "social", in.social );
 in.faction_morale = GetInt( GSE_CALL, o, "faction_morale", in.faction_morale );
 in.home = GetEnumInt< combat::PromotionHomeKind >( GSE_CALL, o, "home", in.home );
 in.weapon = GetEnumInt< combat::PromotionWeaponKind >( GSE_CALL, o, "weapon", in.weapon );
 in.already_upgraded = GetBool( GSE_CALL, o, "already_upgraded", in.already_upgraded );
 in.damage = GetInt( GSE_CALL, o, "damage", in.damage );
 in.visited = GetBool( GSE_CALL, o, "visited", in.visited );
 in.turn = GetInt( GSE_CALL, o, "turn", in.turn );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 try {
	 const auto r = combat::EvaluateMonolith( in );
	 return MakeObj( GSE_CALL, {
								   { "morale", VALUE( gse::value::Int, , r.morale ) },
								   { "effective_before", VALUE( gse::value::Int, , r.effective_before ) },
								   { "effective_after", VALUE( gse::value::Int, , r.effective_after ) },
								   { "damage", VALUE( gse::value::Int, , r.damage ) },
								   { "movement_spent", VALUE( gse::value::Int, , r.movement_spent ) },
								   { "state", VALUE( gse::value::Int, , static_cast< int64_t >( r.state ) ) },
								   { "tile_items", VALUE( gse::value::Int, , static_cast< int64_t >( r.tile_items ) ) },
								   { "owner_view_items", VALUE( gse::value::Int, , static_cast< int64_t >( r.owner_view_items ) ) },
								   { "seed_after", VALUE( gse::value::Int, , static_cast< int64_t >( r.seed_after ) ) },
								   { "want_before", VALUE( gse::value::Int, , r.want_before ) },
								   { "want_after", VALUE( gse::value::Int, , r.want_after ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "retreat", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::RetreatInput in{};
 in.attacker = GetEnumInt< combat::RetreatChassis >( GSE_CALL, o, "attacker", in.attacker );
 in.defender = GetEnumInt< combat::RetreatChassis >( GSE_CALL, o, "defender", in.defender );
 in.reactor = GetInt( GSE_CALL, o, "reactor", in.reactor );
 in.damage = GetInt( GSE_CALL, o, "damage", in.damage );
 in.weapon = GetEnumInt< combat::PromotionWeaponKind >( GSE_CALL, o, "weapon", in.weapon );
 in.hold = GetBool( GSE_CALL, o, "hold", in.hold );
 in.state_40 = GetBool( GSE_CALL, o, "state_40", in.state_40 );
 in.jammer = GetBool( GSE_CALL, o, "jammer", in.jammer );
 in.wave = GetBool( GSE_CALL, o, "wave", in.wave );
 in.terrain = GetEnumInt< combat::RetreatTerrain >( GSE_CALL, o, "terrain", in.terrain );
 in.stack_size = GetInt( GSE_CALL, o, "stack_size", in.stack_size );
 in.combat_type = GetInt( GSE_CALL, o, "combat_type", in.combat_type );
 try {
	 const auto r = combat::EvaluateRetreat( in );
	 return MakeObj( GSE_CALL, {
								   { "attacker_speed", VALUE( gse::value::Int, , r.attacker_speed ) },
								   { "defender_speed", VALUE( gse::value::Int, , r.defender_speed ) },
								   { "withdrawal_damage_countdown", VALUE( gse::value::Int, , r.withdrawal_damage_countdown ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "withdrawal", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::WithdrawalInput in{};
 in.defender = GetEnumInt< combat::RetreatChassis >( GSE_CALL, o, "defender", in.defender );
 in.damage = GetInt( GSE_CALL, o, "damage", in.damage );
 in.offense_strength = GetInt( GSE_CALL, o, "offense_strength", in.offense_strength );
 in.defense_strength = GetInt( GSE_CALL, o, "defense_strength", in.defense_strength );
 in.obstacle = GetEnumInt< combat::WithdrawalObstacle >( GSE_CALL, o, "obstacle", in.obstacle );
 in.blocked = GetInt( GSE_CALL, o, "blocked", in.blocked );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 try {
	 const auto r = combat::EvaluateWithdrawal( in );
	 Elements rounds, units, tiles;
	 for ( const auto& rd : r.rounds ) {
		 rounds.push_back( MakeIntArr( GSE_CALL, rd ) );
	 }
	 for ( const auto& u : r.units ) {
		 units.push_back( MakeObj( GSE_CALL, {
												 { "position", MakeIntArr( GSE_CALL, u.position ) },
												 { "links", MakeIntArr( GSE_CALL, u.links ) },
												 { "damage", VALUE( gse::value::Int, , u.damage ) },
											 } ) );
	 }
	 for ( const auto& t : r.occupied_tiles ) {
		 tiles.push_back( MakeIntArr( GSE_CALL, t ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "checkpoint", VALUE( gse::value::Int, , static_cast< int >( r.checkpoint ) ) },
								   { "initial_countdown", VALUE( gse::value::Int, , r.initial_countdown ) },
								   { "defender_moved", VALUE( gse::value::Int, , r.defender_moved ) },
								   { "rounds", VALUE( gse::value::Array, , rounds ) },
								   { "units", VALUE( gse::value::Array, , units ) },
								   { "occupied_tiles", VALUE( gse::value::Array, , tiles ) },
								   { "seed_after", VALUE( gse::value::Int, , static_cast< int64_t >( r.seed_after ) ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "stack_order", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::StackOrderInput in{};
 in.order = GetIntVec( GSE_CALL, o, "order" );
 in.selected = GetInt( GSE_CALL, o, "selected", in.selected );
 try {
	 const auto r = combat::EvaluateStackOrder( in );
	 Elements units;
	 for ( const auto& u : r.units ) {
		 units.push_back( MakeObj( GSE_CALL, {
												 { "position", MakeIntArr( GSE_CALL, u.position ) },
												 { "links", MakeIntArr( GSE_CALL, u.links ) },
												 { "morale", VALUE( gse::value::Int, , u.morale ) },
											 } ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "lift", MakeIntArr( GSE_CALL, r.lift ) },
								   { "tile_items", VALUE( gse::value::Int, , static_cast< int64_t >( r.tile_items ) ) },
								   { "tile_owner", VALUE( gse::value::Int, , r.tile_owner ) },
								   { "units", VALUE( gse::value::Array, , units ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "round", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::RoundInput in{};
 if ( const auto* a = GetObj( GSE_CALL, o, "attacker" ) ) in.attacker = ParseResolutionUnit( GSE_CALL, *a );
 if ( const auto* d = GetObj( GSE_CALL, o, "defender" ) ) in.defender = ParseResolutionUnit( GSE_CALL, *d );
 in.offense = GetInt( GSE_CALL, o, "offense", in.offense );
 in.defense = GetInt( GSE_CALL, o, "defense", in.defense );
 in.psi_source = GetEnumInt< combat::PsiSource >( GSE_CALL, o, "psi_source", in.psi_source );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 try {
	 const auto r = combat::EvaluateRound( in );
	 return MakeObj( GSE_CALL, {
								   { "hit_points", MakeIntArr( GSE_CALL, r.hit_points ) },
								   { "damage_weights", MakeIntArr( GSE_CALL, r.damage_weights ) },
								   { "displayed_odds", MakeIntArr( GSE_CALL, r.displayed_odds ) },
								   { "damage_after", MakeIntArr( GSE_CALL, r.damage_after ) },
								   { "rng_state", VALUE( gse::value::Int, , static_cast< int64_t >( r.rng_state ) ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "bombard", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::BombardInput in{};
 if ( const auto* d = GetObj( GSE_CALL, o, "defender" ) ) in.defender = ParseResolutionUnit( GSE_CALL, *d );
 in.site = GetEnumInt< combat::BombardSite >( GSE_CALL, o, "site", in.site );
 in.caps = GetIntArrayFixed< 3 >( GSE_CALL, o, "caps", in.caps );
 in.offense = GetInt( GSE_CALL, o, "offense", in.offense );
 in.defense = GetInt( GSE_CALL, o, "defense", in.defense );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 try {
	 const auto r = combat::EvaluateBombard( in );
	 return MakeObj( GSE_CALL, {
								   { "rolled_damage", VALUE( gse::value::Int, , r.rolled_damage ) },
								   { "minimum_hp", VALUE( gse::value::Int, , r.minimum_hp ) },
								   { "applied_damage", VALUE( gse::value::Int, , r.applied_damage ) },
								   { "damage_after", VALUE( gse::value::Int, , r.damage_after ) },
								   { "state", VALUE( gse::value::Int, , static_cast< int64_t >( r.state ) ) },
								   { "rng_state", VALUE( gse::value::Int, , static_cast< int64_t >( r.rng_state ) ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "collateral", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::CollateralInput in{};
 if ( const auto* a = GetObj( GSE_CALL, o, "attacker" ) ) in.attacker = ParseResolutionUnit( GSE_CALL, *a );
 if ( const auto* st = GetArr( GSE_CALL, o, "stack" ) ) {
	 for ( auto* elem : *st ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) {
			 GSE_ERROR( gse::EC.INVALID_CALL, "stack elements must be Object" );
		 }
		 in.stack.push_back( ParseResolutionUnit( GSE_CALL, static_cast< const gse::value::Object* >( d )->value ) );
	 }
 }
 in.primary = GetInt( GSE_CALL, o, "primary", in.primary );
 in.site = GetEnumInt< combat::CollateralSite >( GSE_CALL, o, "site", in.site );
 in.psi_source = GetEnumInt< combat::PsiSource >( GSE_CALL, o, "psi_source", in.psi_source );
 in.owner = GetInt( GSE_CALL, o, "owner", in.owner );
 try {
	 const auto r = combat::EvaluateCollateral( in );
	 return MakeObj( GSE_CALL, {
								   { "visited", MakeIntArr( GSE_CALL, r.visited ) },
								   { "damage_after", MakeIntArr( GSE_CALL, r.damage_after ) },
								   { "state_after", MakeIntArr( GSE_CALL, r.state_after ) },
								   { "damaged_count", VALUE( gse::value::Int, , r.damaged_count ) },
								   { "battle_kill", MakeBoolArr( GSE_CALL, r.battle_kill ) },
								   { "wipe_stack", VALUE( gse::value::Bool, , r.wipe_stack ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "base_assault", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::BaseAssaultInput in{};
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.gas = GetBool( GSE_CALL, o, "gas", in.gas );
 in.protection = GetEnumInt< combat::BaseProtection >( GSE_CALL, o, "protection", in.protection );
 in.objective = GetBool( GSE_CALL, o, "objective", in.objective );
 in.occupied = GetBool( GSE_CALL, o, "occupied", in.occupied );
 in.launch_water = GetBool( GSE_CALL, o, "launch_water", in.launch_water );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 try {
	 const auto r = combat::EvaluateBaseAssault( in );
	 return MakeObj( GSE_CALL, {
								   { "population_after", VALUE( gse::value::Int, , r.population_after ) },
								   { "intel_for_attacker", VALUE( gse::value::Int, , r.intel_for_attacker ) },
								   { "next_action", VALUE( gse::value::Int, , static_cast< int >( r.next_action ) ) },
								   { "state", VALUE( gse::value::Int, , static_cast< int64_t >( r.state ) ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "adjust", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::AdjustInput in{};
 in.attacker_owner = GetInt( GSE_CALL, o, "attacker_owner", in.attacker_owner );
 in.defender_owner = GetInt( GSE_CALL, o, "defender_owner", in.defender_owner );
 in.former = GetBool( GSE_CALL, o, "former", in.former );
 in.visible = GetBool( GSE_CALL, o, "visible", in.visible );
 in.human = GetEnumInt< combat::HumanSide >( GSE_CALL, o, "human", in.human );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.turn = GetInt( GSE_CALL, o, "turn", in.turn );
 in.base = GetBool( GSE_CALL, o, "base", in.base );
 in.hq = GetBool( GSE_CALL, o, "hq", in.hq );
 in.bases = GetInt( GSE_CALL, o, "bases", in.bases );
 in.gas = GetBool( GSE_CALL, o, "gas", in.gas );
 in.offense = GetInt( GSE_CALL, o, "offense", in.offense );
 in.defense = GetInt( GSE_CALL, o, "defense", in.defense );
 try {
	 const auto r = combat::EvaluateAdjust( in );
	 return MakeObj( GSE_CALL, {
								   { "after_gas", VALUE( gse::value::Int, , r.after_gas ) },
								   { "final_strengths", MakeIntArr( GSE_CALL, r.final_strengths ) },
								   { "modifier", VALUE( gse::value::String, , r.modifier ) },
								   { "modifier_percent", VALUE( gse::value::Int, , r.modifier_percent ) },
								   { "atrocity_arguments", MakeIntArr( GSE_CALL, r.atrocity_arguments ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "gas_decision", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::GasDecisionInput in{};
 in.ability = GetBool( GSE_CALL, o, "ability", in.ability );
 in.policy = GetEnumInt< combat::GasPolicy >( GSE_CALL, o, "policy", in.policy );
 in.weapon_psi = GetBool( GSE_CALL, o, "weapon_psi", in.weapon_psi );
 in.armor_psi = GetBool( GSE_CALL, o, "armor_psi", in.armor_psi );
 in.base = GetBool( GSE_CALL, o, "base", in.base );
 in.repealed = GetBool( GSE_CALL, o, "repealed", in.repealed );
 in.apply = GetBool( GSE_CALL, o, "apply", in.apply );
 const auto r = combat::EvaluateGasDecision( in );
 return MakeObj( GSE_CALL, {
							   { "activated", VALUE( gse::value::Int, , r.activated ) },
							   { "offense", VALUE( gse::value::Int, , r.offense ) },
							   { "state", VALUE( gse::value::Int, , static_cast< int64_t >( r.state ) ) },
							   { "atrocity_arguments", MakeIntArr( GSE_CALL, r.atrocity_arguments ) },
							   { "diplomacy_after", MakeAtrocitySummaryObj( GSE_CALL, r.diplomacy_after ) },
						   } );
 } )
 }
 ,
	 { "air_battle", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::AirBattleInput in{};
 in.attacker = GetEnumInt< combat::DefenderProfile >( GSE_CALL, o, "attacker", in.attacker );
 for ( const int p : GetIntVec( GSE_CALL, o, "defenders" ) ) {
	 in.defenders.push_back( static_cast< combat::DefenderProfile >( p ) );
 }
 in.site = GetEnumInt< combat::DefenderSite >( GSE_CALL, o, "site", in.site );
 in.damage = GetInt( GSE_CALL, o, "damage", in.damage );
 in.morale = GetInt( GSE_CALL, o, "morale", in.morale );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 try {
	 const auto r = combat::EvaluateAirBattle( in );
	 Elements rounds;
	 for ( const auto& rd : r.round_damage ) {
		 rounds.push_back( MakeIntArr( GSE_CALL, rd ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "defender_slot", VALUE( gse::value::Int, , r.defender_slot ) },
								   { "mode", VALUE( gse::value::Int, , r.mode ) },
								   { "raw_strengths", MakeIntArr( GSE_CALL, r.raw_strengths ) },
								   { "damage_weights", MakeIntArr( GSE_CALL, r.damage_weights ) },
								   { "evaluation_score", VALUE( gse::value::Int, , r.evaluation_score ) },
								   { "round_damage", VALUE( gse::value::Array, , rounds ) },
								   { "rng_state", VALUE( gse::value::Int, , static_cast< int64_t >( r.rng_state ) ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "elimination", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::EliminationInput in{};
 in.operation = GetEnumInt< combat::EliminationOperation >( GSE_CALL, o, "operation", in.operation );
 in.layout = GetEnumInt< combat::EliminationLayout >( GSE_CALL, o, "layout", in.layout );
 for ( const int p : GetIntVec( GSE_CALL, o, "profiles" ) ) {
	 in.profiles.push_back( static_cast< combat::EliminationProfile >( p ) );
 }
 in.target = GetInt( GSE_CALL, o, "target", in.target );
 in.reverse = GetBool( GSE_CALL, o, "reverse", in.reverse );
 in.turn = GetInt( GSE_CALL, o, "turn", in.turn );
 try {
	 const auto r = combat::EvaluateElimination( in );
	 Elements active, lost, survivors;
	 for ( const auto& v : r.active ) active.push_back( MakeIntArr( GSE_CALL, v ) );
	 for ( const auto& v : r.lost ) lost.push_back( MakeIntArr( GSE_CALL, v ) );
	 for ( const auto& s : r.survivors ) {
		 survivors.push_back( MakeObj( GSE_CALL, {
													 { "original_slot", VALUE( gse::value::Int, , s.original_slot ) },
													 { "faction", VALUE( gse::value::Int, , s.faction ) },
													 { "xy", MakeIntArr( GSE_CALL, s.xy ) },
													 { "previous", VALUE( gse::value::Int, , s.previous ) },
													 { "next", VALUE( gse::value::Int, , s.next ) },
												 } ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "removal_order", MakeIntArr( GSE_CALL, r.removal_order ) },
								   { "single_kill_result", MakeOptInt( GSE_CALL, r.single_kill_result ) },
								   { "vehicle_count", VALUE( gse::value::Int, , r.vehicle_count ) },
								   { "counters", MakeIntArr( GSE_CALL, r.counters ) },
								   { "combat_totals", MakeIntArr( GSE_CALL, r.combat_totals ) },
								   { "tile_items", MakeIntArr( GSE_CALL, r.tile_items ) },
								   { "selected_ids", MakeIntArr( GSE_CALL, r.selected_ids ) },
								   { "active", VALUE( gse::value::Array, , active ) },
								   { "lost", VALUE( gse::value::Array, , lost ) },
								   { "survivors", VALUE( gse::value::Array, , survivors ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "amphibious", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::AmphibiousInput in{};
 in.gate = GetEnumInt< combat::AmphibiousGate >( GSE_CALL, o, "gate", in.gate );
 in.origin_altitude = GetInt( GSE_CALL, o, "origin_altitude", in.origin_altitude );
 in.target_altitude = GetInt( GSE_CALL, o, "target_altitude", in.target_altitude );
 in.source_base = GetBool( GSE_CALL, o, "source_base", in.source_base );
 in.target_base = GetBool( GSE_CALL, o, "target_base", in.target_base );
 in.plan = GetEnumInt< combat::TacticalUnitPlan >( GSE_CALL, o, "plan", in.plan );
 in.pods = GetBool( GSE_CALL, o, "pods", in.pods );
 in.feedback = GetEnumInt< combat::AmphibiousFeedback >( GSE_CALL, o, "feedback", in.feedback );
 try {
	 const auto r = combat::EvaluateAmphibious( in );
	 if ( r.message.has_value() ) {
		 return MakeObj( GSE_CALL, {
									   { "allow", VALUE( gse::value::Bool, , r.allow ) },
									   { "message", VALUE( gse::value::String, , *r.message ) },
									   { "substitution", VALUE( gse::value::String, , r.substitution ) },
									   { "source_water", VALUE( gse::value::Int, , r.source_water ) },
									   { "target_water", VALUE( gse::value::Int, , r.target_water ) },
									   { "target_base_slot", VALUE( gse::value::Int, , r.target_base_slot ) },
									   { "triad", VALUE( gse::value::Int, , r.triad ) },
								   } );
	 }
	 return MakeObj( GSE_CALL, {
								   { "allow", VALUE( gse::value::Bool, , r.allow ) },
								   { "message", VALUE( gse::value::Null ) },
								   { "substitution", VALUE( gse::value::String, , r.substitution ) },
								   { "source_water", VALUE( gse::value::Int, , r.source_water ) },
								   { "target_water", VALUE( gse::value::Int, , r.target_water ) },
								   { "target_base_slot", VALUE( gse::value::Int, , r.target_base_slot ) },
								   { "triad", VALUE( gse::value::Int, , r.triad ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "planetary_interception", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::InterceptionInput in{};
 in.pods = GetInt( GSE_CALL, o, "pods", in.pods );
 in.used = GetInt( GSE_CALL, o, "used", in.used );
 in.flechette = GetEnumInt< combat::FlechettePlacement >( GSE_CALL, o, "flechette", in.flechette );
 in.owner = GetInt( GSE_CALL, o, "owner", in.owner );
 in.center = GetIntPair( GSE_CALL, o, "center", in.center );
 in.wrap = GetBool( GSE_CALL, o, "wrap", in.wrap );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 try {
	 const auto r = combat::EvaluateInterception( in );
	 Elements attempts;
	 for ( const auto& a : r.attempts ) {
		 attempts.push_back( MakeObj( GSE_CALL, {
													{ "source", VALUE( gse::value::Int, , static_cast< int >( a.source ) ) },
													{ "remainder", MakeOptInt( GSE_CALL, a.remainder ) },
												} ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "attempts", VALUE( gse::value::Array, , attempts ) },
								   { "intercepted", VALUE( gse::value::Bool, , r.intercepted ) },
								   { "pods_after", VALUE( gse::value::Int, , r.pods_after ) },
								   { "used_after", VALUE( gse::value::Int, , r.used_after ) },
								   { "rng_state", VALUE( gse::value::Int, , static_cast< int64_t >( r.rng_state ) ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "planetary_blast", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::BlastInput in{};
 in.reactor = GetInt( GSE_CALL, o, "reactor", in.reactor );
 in.plan = GetEnumInt< combat::BlastPlan >( GSE_CALL, o, "plan", in.plan );
 in.center = GetIntPair( GSE_CALL, o, "center", in.center );
 in.wrap = GetBool( GSE_CALL, o, "wrap", in.wrap );
 in.occupant = GetEnumInt< combat::BlastOccupant >( GSE_CALL, o, "occupant", in.occupant );
 in.owner = GetInt( GSE_CALL, o, "owner", in.owner );
 in.offset = GetIntPair( GSE_CALL, o, "offset", in.offset );
 try {
	 const auto r = combat::EvaluateBlast( in );
	 Elements visited;
	 for ( const auto& xy : r.tiles_visited ) {
		 visited.push_back( MakeIntArr( GSE_CALL, xy ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "radius", VALUE( gse::value::Int, , r.radius ) },
								   { "search_positions", VALUE( gse::value::Int, , r.search_positions ) },
								   { "tiles_visited", VALUE( gse::value::Array, , visited ) },
								   { "base_victim", VALUE( gse::value::Int, , r.base_victim ) },
								   { "unit_victim", VALUE( gse::value::Int, , r.unit_victim ) },
								   { "next_action", VALUE( gse::value::Int, , static_cast< int >( r.next_action ) ) },
								   { "target_slot", MakeOptInt( GSE_CALL, r.target_slot ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "planetary_atrocity", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::PlanetaryAtrocityInput in{};
 in.base_owner = GetInt( GSE_CALL, o, "base_owner", in.base_owner );
 in.unit_owner = GetInt( GSE_CALL, o, "unit_owner", in.unit_owner );
 in.prior_major = GetInt( GSE_CALL, o, "prior_major", in.prior_major );
 in.repealed = GetBool( GSE_CALL, o, "repealed", in.repealed );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 try {
	 const auto r = combat::EvaluatePlanetaryAtrocity( in );
	 return MakeObj( GSE_CALL, {
								   { "dispatched_arguments", MakeIntArr( GSE_CALL, r.dispatched_arguments ) },
								   { "diplomacy_after", MakeAtrocitySummaryObj( GSE_CALL, r.diplomacy_after ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
	 { "planetary_crater", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 combat::CraterInput in{};
 in.level = GetInt( GSE_CALL, o, "level", in.level );
 in.surrounding = GetInt( GSE_CALL, o, "surrounding", in.surrounding );
 in.steps = GetInt( GSE_CALL, o, "steps", in.steps );
 in.center = GetIntPair( GSE_CALL, o, "center", in.center );
 in.wrap = GetBool( GSE_CALL, o, "wrap", in.wrap );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 try {
	 const auto r = combat::EvaluateCrater( in );
	 Elements passes, tiles;
	 for ( const auto& p : r.passes ) {
		 passes.push_back( MakeObj( GSE_CALL, {
												  { "level", VALUE( gse::value::Int, , p.level ) },
												  { "contour", VALUE( gse::value::Int, , p.contour ) },
												  { "seed", VALUE( gse::value::Int, , static_cast< int64_t >( p.seed ) ) },
											  } ) );
	 }
	 for ( const auto& t : r.changed_tiles ) {
		 Props tp = { { "xy", MakeIntArr( GSE_CALL, t.xy ) } };
		 if ( t.level.has_value() ) tp.emplace( "level", VALUE( gse::value::Int, , *t.level ) );
		 if ( t.contour.has_value() ) tp.emplace( "contour", VALUE( gse::value::Int, , *t.contour ) );
		 if ( t.rocky.has_value() ) tp.emplace( "rocky", VALUE( gse::value::Int, , *t.rocky ) );
		 if ( t.items.has_value() ) tp.emplace( "items", VALUE( gse::value::Int, , static_cast< int64_t >( *t.items ) ) );
		 if ( t.landmark.has_value() ) tp.emplace( "landmark", VALUE( gse::value::Int, , static_cast< int64_t >( *t.landmark ) ) );
		 tiles.push_back( MakeObj( GSE_CALL, tp ) );
	 }
	 return MakeObj( GSE_CALL, {
								   { "passes", VALUE( gse::value::Array, , passes ) },
								   { "changed_tiles", VALUE( gse::value::Array, , tiles ) },
								   { "map_flags", VALUE( gse::value::Int, , static_cast< int64_t >( r.map_flags ) ) },
								   { "planet_busting_active", VALUE( gse::value::Int, , r.planet_busting_active ) },
								   { "seed", VALUE( gse::value::Int, , static_cast< int64_t >( r.seed ) ) },
							   } );
 }
 catch ( const std::exception& e ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
 }
 } )
 }
 ,
 }
 ;
 return MakeObj( GSE_CALL, api );
 }

 // ============================================================================
 // Domain 2: Economy, Social Engineering & Base Lifecycle
 // ============================================================================

 gse::Value* BuildEconomyBindings( GSE_CALLABLE ) {
	 Props api = {
		 { "hurry_quote", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
	 base::HurryQuoteInput in{};
	 in.item = GetInt( GSE_CALL, o, "item", in.item );
	 in.cost_rows = GetInt( GSE_CALL, o, "cost_rows", in.cost_rows );
	 in.minerals = GetInt( GSE_CALL, o, "minerals", in.minerals );
	 in.industry = GetInt( GSE_CALL, o, "industry", in.industry );
	 in.map_size_level = GetInt( GSE_CALL, o, "map_size_level", in.map_size_level );
	 in.faction_id = GetInt( GSE_CALL, o, "faction_id", in.faction_id );
	 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
	 in.early_threshold = GetInt( GSE_CALL, o, "early_threshold", in.early_threshold );
	 in.faction_hurry_percent = GetInt( GSE_CALL, o, "faction_hurry_percent", in.faction_hurry_percent );
	 in.voice_built = GetBool( GSE_CALL, o, "voice_built", in.voice_built );
	 in.credits = GetInt64( GSE_CALL, o, "credits", in.credits );
	 in.payment_kind = GetEnumInt< base::HurryPaymentKind >( GSE_CALL, o, "payment_kind", in.payment_kind );
	 in.partial_payment = GetInt64( GSE_CALL, o, "partial_payment", in.partial_payment );
	 in.mineral_rule_factor = GetInt( GSE_CALL, o, "mineral_rule_factor", in.mineral_rule_factor );
	 try {
		 const auto r = base::EvaluateBaseHurry( in );
		 return MakeObj( GSE_CALL, {
									   { "full_cost_energy", VALUE( gse::value::Int, , r.full_cost_energy ) },
									   { "target_minerals", VALUE( gse::value::Int, , r.target_minerals ) },
									   { "accumulated_minerals", VALUE( gse::value::Int, , r.accumulated_minerals ) },
									   { "energy_credits", VALUE( gse::value::Int, , r.energy_credits ) },
									   { "partial_hurry_flag", VALUE( gse::value::Bool, , r.partial_hurry_flag ) },
								   } );
	 }
	 catch ( const std::exception& e ) {
		 GSE_ERROR( gse::EC.INVALID_CALL, e.what() );
	 }
 } )
 }
 ,
	 { "social_engineering", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 faction::StockSocialInput in{};
 if ( const auto* fval = FindProp( o, "faction" ) ) {
	 if ( fval->type == gse::VT_STRING ) {
		 const auto parsed = faction::ParseStockFactionId( ToLower( static_cast< const gse::value::String* >( fval )->value ) );
		 if ( !parsed.has_value() ) {
			 GSE_ERROR( gse::EC.INVALID_CALL, "Unknown stock faction key" );
		 }
		 in.faction = *parsed;
	 }
	 else if ( fval->type == gse::VT_INT ) {
		 const int id = static_cast< int >( static_cast< const gse::value::Int* >( fval )->value );
		 if ( id < 0 || id >= faction::kStockFactionCount ) {
			 GSE_ERROR( gse::EC.INVALID_CALL, "Stock faction index out of range" );
		 }
		 in.faction = static_cast< faction::StockFactionId >( id );
	 }
	 else {
		 GSE_ERROR( gse::EC.INVALID_CALL, "faction must be String or Int" );
	 }
 }
 in.current = GetIntArrayFixed< 4 >( GSE_CALL, o, "current", in.current );
 in.proposed = GetIntArrayFixed< 4 >( GSE_CALL, o, "proposed", in.proposed );
 for ( int c = 0; c < 4; ++c ) {
	 if ( in.current[ c ] < 0 || in.current[ c ] > 3 || in.proposed[ c ] < 0 || in.proposed[ c ] > 3 ) {
		 GSE_ERROR( gse::EC.INVALID_CALL, "Social model index must be 0..3" );
	 }
 }
 in.human = GetBool( GSE_CALL, o, "human", in.human );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 const auto r = faction::EvaluateStockSocial( in );
 return MakeObj( GSE_CALL, {
							   { "innate_ratings", MakeIntArr( GSE_CALL, r.innate_ratings ) },
							   { "ratings", MakeIntArr( GSE_CALL, r.ratings ) },
							   { "upheaval_credits", VALUE( gse::value::Int, , r.upheaval_credits ) },
						   } );
 } )
 }
 ,
	 { "energy_allocation", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::BaseEnergyInput in{};
 in.map_width = GetInt( GSE_CALL, o, "map_width", in.map_width );
 in.flat = GetBool( GSE_CALL, o, "flat", in.flat );
 in.base_x = GetInt( GSE_CALL, o, "base_x", in.base_x );
 in.base_y = GetInt( GSE_CALL, o, "base_y", in.base_y );
 in.has_hq = GetBool( GSE_CALL, o, "has_hq", in.has_hq );
 in.hq_x = GetInt( GSE_CALL, o, "hq_x", in.hq_x );
 in.hq_y = GetInt( GSE_CALL, o, "hq_y", in.hq_y );
 in.faction_id = GetInt( GSE_CALL, o, "faction_id", in.faction_id );
 in.efficiency = GetInt( GSE_CALL, o, "efficiency", in.efficiency );
 in.intake = GetInt( GSE_CALL, o, "intake", in.intake );
 in.convoy_in = GetInt( GSE_CALL, o, "convoy_in", in.convoy_in );
 in.convoy_out = GetInt( GSE_CALL, o, "convoy_out", in.convoy_out );
 in.psych_tenths = GetInt( GSE_CALL, o, "psych_tenths", in.psych_tenths );
 in.labs_tenths = GetInt( GSE_CALL, o, "labs_tenths", in.labs_tenths );
 if ( const auto* f = GetObj( GSE_CALL, o, "facilities" ) ) {
	 in.facilities.childrens_creche = GetBool( GSE_CALL, *f, "childrens_creche", false );
	 in.facilities.energy_bank = GetBool( GSE_CALL, *f, "energy_bank", false );
	 in.facilities.network_node = GetBool( GSE_CALL, *f, "network_node", false );
	 in.facilities.biology_lab = GetBool( GSE_CALL, *f, "biology_lab", false );
	 in.facilities.hologram_theatre = GetBool( GSE_CALL, *f, "hologram_theatre", false );
	 in.facilities.tree_farm = GetBool( GSE_CALL, *f, "tree_farm", false );
	 in.facilities.hybrid_forest = GetBool( GSE_CALL, *f, "hybrid_forest", false );
	 in.facilities.fusion_lab = GetBool( GSE_CALL, *f, "fusion_lab", false );
	 in.facilities.quantum_lab = GetBool( GSE_CALL, *f, "quantum_lab", false );
	 in.facilities.research_hospital = GetBool( GSE_CALL, *f, "research_hospital", false );
	 in.facilities.nanohospital = GetBool( GSE_CALL, *f, "nanohospital", false );
 }
 const auto r = base::EvaluateBaseEnergyAllocation( in );
 const auto wrap_triplet = [ & ]( const base::EnergyTriplet& t ) {
	 return MakeObj( GSE_CALL, {
								   { "economy", VALUE( gse::value::Int, , t.economy ) },
								   { "psych", VALUE( gse::value::Int, , t.psych ) },
								   { "labs", VALUE( gse::value::Int, , t.labs ) },
							   } );
 };
 return MakeObj( GSE_CALL, {
							   { "intake", VALUE( gse::value::Int, , r.intake ) },
							   { "consumption", VALUE( gse::value::Int, , r.consumption ) },
							   { "inefficiency", VALUE( gse::value::Int, , r.inefficiency ) },
							   { "surplus", VALUE( gse::value::Int, , r.surplus ) },
							   { "allocation", wrap_triplet( r.allocation ) },
							   { "with_facilities", wrap_triplet( r.with_facilities ) },
							   { "final_output", wrap_triplet( r.final_output ) },
						   } );
 } )
 }
 ,
	 { "eco_damage", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 ecology::BaseEcoDamageInput in{};
 in.minerals = GetInt( GSE_CALL, o, "minerals", in.minerals );
 in.clean_mineral_modifier = GetInt( GSE_CALL, o, "clean_mineral_modifier", in.clean_mineral_modifier );
 in.planet = GetInt( GSE_CALL, o, "planet", in.planet );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.native_life = GetInt( GSE_CALL, o, "native_life", in.native_life );
 in.tech_ranking = GetInt( GSE_CALL, o, "tech_ranking", in.tech_ranking );
 in.transcendent_techs = GetInt( GSE_CALL, o, "transcendent_techs", in.transcendent_techs );
 in.convoy_in = GetInt( GSE_CALL, o, "convoy_in", in.convoy_in );
 in.convoy_out = GetInt( GSE_CALL, o, "convoy_out", in.convoy_out );
 in.unit_upkeep = GetInt( GSE_CALL, o, "unit_upkeep", in.unit_upkeep );
 if ( const auto* f = GetObj( GSE_CALL, o, "facilities" ) ) {
	 in.facilities.tree_farm = GetBool( GSE_CALL, *f, "tree_farm", false );
	 in.facilities.hybrid_forest = GetBool( GSE_CALL, *f, "hybrid_forest", false );
	 in.facilities.robotic_assembly_plant = GetBool( GSE_CALL, *f, "robotic_assembly_plant", false );
	 in.facilities.nanoreplicator = GetBool( GSE_CALL, *f, "nanoreplicator", false );
	 in.facilities.quantum_converter = GetBool( GSE_CALL, *f, "quantum_converter", false );
	 in.facilities.genejack_factory = GetBool( GSE_CALL, *f, "genejack_factory", false );
	 in.facilities.centauri_preserve = GetBool( GSE_CALL, *f, "centauri_preserve", false );
	 in.facilities.temple_of_planet = GetBool( GSE_CALL, *f, "temple_of_planet", false );
 }
 std::vector< ecology::EcoTile > tiles;
 if ( const auto* tarr = GetArr( GSE_CALL, o, "tiles" ) ) {
	 for ( auto* elem : *tarr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) {
			 GSE_ERROR( gse::EC.INVALID_CALL, "tiles elements must be Object" );
		 }
		 const auto& to = static_cast< const gse::value::Object* >( d )->value;
		 tiles.push_back( ecology::EcoTile{
			 .slot = GetInt( GSE_CALL, to, "slot", 0 ),
			 .worked = GetBool( GSE_CALL, to, "worked", false ),
			 .items = GetUInt32( GSE_CALL, to, "items", 0u ),
		 } );
	 }
 }
 in.tiles = tiles;
 const auto r = ecology::EvaluateBaseEcoDamage( in );
 return MakeObj( GSE_CALL, {
							   { "terraform_weight", VALUE( gse::value::Int, , r.terraform_weight ) },
							   { "mineral_intake", VALUE( gse::value::Int, , r.mineral_intake ) },
							   { "mineral_consumption", VALUE( gse::value::Int, , r.mineral_consumption ) },
							   { "mineral_inefficiency", VALUE( gse::value::Int, , r.mineral_inefficiency ) },
							   { "mineral_surplus", VALUE( gse::value::Int, , r.mineral_surplus ) },
							   { "final_mineral_surplus", VALUE( gse::value::Int, , r.final_mineral_surplus ) },
							   { "eco_damage", VALUE( gse::value::Int, , r.eco_damage ) },
						   } );
 } )
 }
 ,
	 { "garrison_psych", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::GarrisonPsychInput in{};
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.support = GetInt( GSE_CALL, o, "support", in.support );
 in.police = GetInt( GSE_CALL, o, "police", in.police );
 in.talent = GetInt( GSE_CALL, o, "talent", in.talent );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.psych = GetInt( GSE_CALL, o, "psych", in.psych );
 in.faction_base_count = GetInt( GSE_CALL, o, "faction_base_count", in.faction_base_count );
 if ( const auto* f = GetObj( GSE_CALL, o, "facilities" ) ) {
	 in.facilities.recreation_commons = GetBool( GSE_CALL, *f, "recreation_commons", false );
	 in.facilities.hologram_theatre = GetBool( GSE_CALL, *f, "hologram_theatre", false );
	 in.facilities.paradise_garden = GetBool( GSE_CALL, *f, "paradise_garden", false );
	 in.facilities.research_hospital = GetBool( GSE_CALL, *f, "research_hospital", false );
	 in.facilities.punishment_sphere = GetBool( GSE_CALL, *f, "punishment_sphere", false );
	 in.facilities.brood_pit = GetBool( GSE_CALL, *f, "brood_pit", false );
 }
 std::vector< base::GarrisonUnitKind > units;
 for ( const int k : GetIntVec( GSE_CALL, o, "units" ) ) {
	 units.push_back( static_cast< base::GarrisonUnitKind >( k ) );
 }
 in.units = units;
 const auto r = base::EvaluateGarrisonSupportAndPsych( in );
 Elements rows;
 for ( const auto& m : r.psych_rows ) {
	 rows.push_back( MakeMoodObj( GSE_CALL, m ) );
 }
 return MakeObj( GSE_CALL, {
							   { "support_eligible_units", VALUE( gse::value::Int, , r.support_eligible_units ) },
							   { "charged_units", VALUE( gse::value::Int, , r.charged_units ) },
							   { "upkeep_minerals", VALUE( gse::value::Int, , r.upkeep_minerals ) },
							   { "pacifism_units", VALUE( gse::value::Int, , r.pacifism_units ) },
							   { "vehicle_state_flags", MakeIntArr( GSE_CALL, r.vehicle_state_flags ) },
							   { "psych_rows", VALUE( gse::value::Array, , rows ) },
							   { "final_mood", MakeMoodObj( GSE_CALL, r.final_mood ) },
						   } );
 } )
 }
 ,
	 { "orbital_output", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::OrbitalOutputInput in{};
 in.owner = GetInt( GSE_CALL, o, "owner", in.owner );
 in.base_slot = GetInt( GSE_CALL, o, "base_slot", in.base_slot );
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.aerospace_complex = GetBool( GSE_CALL, o, "aerospace_complex", in.aerospace_complex );
 in.space_elevator = GetEnumInt< base::OrbitalProjectHost >( GSE_CALL, o, "space_elevator", in.space_elevator );
 in.cloudbase_academy = GetEnumInt< base::OrbitalProjectHost >( GSE_CALL, o, "cloudbase_academy", in.cloudbase_academy );
 if ( const auto* s = GetObj( GSE_CALL, o, "satellites" ) ) {
	 in.satellites.nutrient = GetInt( GSE_CALL, *s, "nutrient", 0 );
	 in.satellites.mineral = GetInt( GSE_CALL, *s, "mineral", 0 );
	 in.satellites.energy = GetInt( GSE_CALL, *s, "energy", 0 );
	 in.satellites.defense = GetInt( GSE_CALL, *s, "defense", 0 );
 }
 const auto r = base::EvaluateOrbitalOutput( in );
 return MakeObj( GSE_CALL, {
							   { "nutrient", VALUE( gse::value::Int, , r.nutrient ) },
							   { "mineral", VALUE( gse::value::Int, , r.mineral ) },
							   { "energy", VALUE( gse::value::Int, , r.energy ) },
							   { "fourth_intake_row", VALUE( gse::value::Int, , r.fourth_intake_row ) },
						   } );
 } )
 }
 ,
	 { "specialist_role_output", NATIVE_CALL(){ if ( arguments.size() != 1 ){ GSE_ERROR( gse::EC.INVALID_CALL, "Expected 1 argument (role name or index)" );
 }
 const auto* arg = arguments.at( 0 )->Deref();
 int idx = -1;
 if ( arg->type == gse::VT_INT ) {
	 idx = static_cast< int >( static_cast< const gse::value::Int* >( arg )->value );
 }
 else if ( arg->type == gse::VT_STRING ) {
	 const auto name = ToLower( static_cast< const gse::value::String* >( arg )->value );
	 if ( name == "technician" ) idx = 0;
	 else if ( name == "doctor" )
		 idx = 1;
	 else if ( name == "librarian" )
		 idx = 2;
	 else if ( name == "engineer" )
		 idx = 3;
	 else if ( name == "empath" )
		 idx = 4;
	 else if ( name == "thinker" )
		 idx = 5;
	 else if ( name == "transcend" )
		 idx = 6;
 }
 else {
	 GSE_ERROR( gse::EC.INVALID_CALL, "specialist_role_output expects String or Int" );
 }
 if ( idx < 0 || idx >= base::kSpecialistRoleCount ) {
	 return MakeObj( GSE_CALL, {
								   { "economy", VALUE( gse::value::Int, , 0 ) },
								   { "psych", VALUE( gse::value::Int, , 0 ) },
								   { "labs", VALUE( gse::value::Int, , 0 ) },
								   { "prereq_tech", VALUE( gse::value::Int, , -1 ) },
								   { "retire_tech", VALUE( gse::value::Int, , -1 ) },
							   } );
 }
 const auto& def = base::kStockSpecialistRoles[ static_cast< size_t >( idx ) ];
 return MakeObj( GSE_CALL, {
							   { "economy", VALUE( gse::value::Int, , def.economy ) },
							   { "psych", VALUE( gse::value::Int, , def.psych ) },
							   { "labs", VALUE( gse::value::Int, , def.labs ) },
							   { "prereq_tech", VALUE( gse::value::Int, , def.prereq_tech ) },
							   { "retire_tech", VALUE( gse::value::Int, , def.retire_tech ) },
						   } );
 } )
 }
 ,
	 { "specialists", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::SpecialistEvaluationInput in{};
 if ( const auto* kt = GetObj( GSE_CALL, o, "known_techs" ) ) {
	 in.known_techs.fusion_power = GetBool( GSE_CALL, *kt, "fusion_power", false );
	 in.known_techs.planetary_networks = GetBool( GSE_CALL, *kt, "planetary_networks", false );
	 in.known_techs.mind_machine_interface = GetBool( GSE_CALL, *kt, "mind_machine_interface", false );
	 in.known_techs.centauri_meditation = GetBool( GSE_CALL, *kt, "centauri_meditation", false );
	 in.known_techs.secrets_of_alpha_centauri = GetBool( GSE_CALL, *kt, "secrets_of_alpha_centauri", false );
 }
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.minimum_size = GetInt( GSE_CALL, o, "minimum_size", in.minimum_size );
 std::vector< base::SpecialistRole > jobs;
 for ( const int j : GetIntVec( GSE_CALL, o, "jobs" ) ) {
	 if ( j < 0 || j >= base::kSpecialistRoleCount ) {
		 GSE_ERROR( gse::EC.INVALID_CALL, "Invalid specialist role index" );
	 }
	 jobs.push_back( static_cast< base::SpecialistRole >( j ) );
 }
 in.jobs = jobs;
 in.overflow = GetInt( GSE_CALL, o, "overflow", in.overflow );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.social_talent = GetInt( GSE_CALL, o, "social_talent", in.social_talent );
 in.edited_slot = GetOptInt( GSE_CALL, o, "edited_slot" );
 const auto r = base::EvaluateBaseSpecialists( in );
 std::vector< int > offered, assigned;
 for ( const auto j : r.offered_jobs ) offered.push_back( static_cast< int >( j ) );
 for ( const auto j : r.assigned_jobs ) assigned.push_back( static_cast< int >( j ) );
 Elements rows;
 for ( const auto& m : r.psych_rows ) rows.push_back( MakeMoodObj( GSE_CALL, m ) );
 return MakeObj( GSE_CALL, {
							   { "best_job", VALUE( gse::value::Int, , static_cast< int >( r.best_job ) ) },
							   { "offered_jobs", MakeIntArr( GSE_CALL, offered ) },
							   { "assigned_jobs", MakeIntArr( GSE_CALL, assigned ) },
							   { "specialist_income", MakeObj( GSE_CALL, {
																			 { "economy", VALUE( gse::value::Int, , r.specialist_income.economy ) },
																			 { "psych", VALUE( gse::value::Int, , r.specialist_income.psych ) },
																			 { "labs", VALUE( gse::value::Int, , r.specialist_income.labs ) },
																		 } ) },
							   { "psych_rows", VALUE( gse::value::Array, , rows ) },
							   { "final_mood", MakeMoodObj( GSE_CALL, r.final_mood ) },
							   { "qualifies_for_golden_age", VALUE( gse::value::Bool, , r.qualifies_for_golden_age ) },
						   } );
 } )
 }
 ,
	 { "ranked_commerce", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 std::vector< base::CommerceBaseEntry > bases;
 if ( const auto* barr = GetArr( GSE_CALL, o, "bases" ) ) {
	 for ( auto* elem : *barr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "bases elements must be Object" );
		 const auto& bo = static_cast< const gse::value::Object* >( d )->value;
		 bases.push_back( base::CommerceBaseEntry{
			 .owner = GetInt( GSE_CALL, bo, "owner", 1 ),
			 .gross_energy = GetInt( GSE_CALL, bo, "gross_energy", 0 ),
		 } );
	 }
 }
 std::vector< base::CommerceFactionState > factions;
 if ( const auto* farr = GetArr( GSE_CALL, o, "factions" ) ) {
	 for ( auto* elem : *farr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "factions elements must be Object" );
		 const auto& fo = static_cast< const gse::value::Object* >( d )->value;
		 factions.push_back( base::CommerceFactionState{
			 .slot = GetInt( GSE_CALL, fo, "slot", 1 ),
			 .rule_commerce = GetInt( GSE_CALL, fo, "rule_commerce", 0 ),
			 .pending_economy = GetInt( GSE_CALL, fo, "pending_economy", 0 ),
			 .owned_commerce_techs = GetInt( GSE_CALL, fo, "owned_commerce_techs", 0 ),
			 .sanction_turns = GetInt( GSE_CALL, fo, "sanction_turns", 0 ),
			 .alien = GetBool( GSE_CALL, fo, "alien", false ),
		 } );
	 }
 }
 std::vector< base::CommerceRelationEntry > rels;
 if ( const auto* rarr = GetArr( GSE_CALL, o, "relations" ) ) {
	 for ( auto* elem : *rarr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "relations elements must be Object" );
		 const auto& ro = static_cast< const gse::value::Object* >( d )->value;
		 rels.push_back( base::CommerceRelationEntry{
			 .peer = GetInt( GSE_CALL, ro, "peer", 1 ),
			 .forward = GetEnumInt< base::DiplomaticStatus >( GSE_CALL, ro, "forward", base::DiplomaticStatus::None ),
			 .reverse = GetEnumInt< base::DiplomaticStatus >( GSE_CALL, ro, "reverse", base::DiplomaticStatus::None ),
			 .atrocity_victim = GetBool( GSE_CALL, ro, "atrocity_victim", false ),
		 } );
	 }
 }
 base::RankedCommerceInput in{};
 in.bases = bases;
 in.current_base = GetInt( GSE_CALL, o, "current_base", 0 );
 if ( in.current_base < 0 || static_cast< size_t >( in.current_base ) >= bases.size() ) {
	 GSE_ERROR( gse::EC.INVALID_CALL, "current_base out of range" );
 }
 in.convoy_energy = GetInt( GSE_CALL, o, "convoy_energy", 0 );
 in.commerce_tech_count = GetInt( GSE_CALL, o, "commerce_tech_count", 0 );
 in.factions = factions;
 in.relations = rels;
 in.governor = GetInt( GSE_CALL, o, "governor", -1 );
 in.trade_passes = GetInt( GSE_CALL, o, "trade_passes", 0 );
 in.trade_repeals = GetInt( GSE_CALL, o, "trade_repeals", 0 );
 in.empath_guild_base = GetInt( GSE_CALL, o, "empath_guild_base", -1 );
 in.planetary_energy_grid_base = GetInt( GSE_CALL, o, "planetary_energy_grid_base", -1 );
 const auto r = base::EvaluateRankedCommerce( in );
 Elements lookups;
 for ( const auto& p : r.partner_lookups ) {
	 lookups.push_back( MakeObj( GSE_CALL, {
											   { "faction", VALUE( gse::value::Int, , p.faction ) },
											   { "base", VALUE( gse::value::Int, , p.base ) },
										   } ) );
 }
 return MakeObj( GSE_CALL, {
							   { "effective_commerce", MakeIntArr( GSE_CALL, r.effective_commerce ) },
							   { "current_rank", VALUE( gse::value::Int, , r.current_rank ) },
							   { "partner_lookups", VALUE( gse::value::Array, , lookups ) },
							   { "import_energy", MakeIntArr( GSE_CALL, r.import_energy ) },
							   { "export_energy", MakeIntArr( GSE_CALL, r.export_energy ) },
							   { "energy_intake_after_trade", VALUE( gse::value::Int, , r.energy_intake_after_trade ) },
						   } );
 } )
 }
 ,
	 { "base_capture", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 const auto other_pops = GetIntVec( GSE_CALL, o, "other_base_pops" );
 const auto facs = GetIntVec( GSE_CALL, o, "facilities" );
 base::BaseCaptureInput in{};
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.other_base_pops = other_pops;
 in.defender_credits = GetInt( GSE_CALL, o, "defender_credits", in.defender_credits );
 in.captor_credits = GetInt( GSE_CALL, o, "captor_credits", in.captor_credits );
 in.market_reserve = GetInt( GSE_CALL, o, "market_reserve", in.market_reserve );
 in.market_deadline = GetInt( GSE_CALL, o, "market_deadline", in.market_deadline );
 in.facilities = facs;
 in.rng_seed = GetUInt32( GSE_CALL, o, "rng_seed", in.rng_seed );
 in.visible = GetBool( GSE_CALL, o, "visible", in.visible );
 in.probe = GetBool( GSE_CALL, o, "probe", in.probe );
 in.recapture = GetBool( GSE_CALL, o, "recapture", in.recapture );
 in.objective = GetEnumInt< base::CaptureObjectiveMode >( GSE_CALL, o, "objective", in.objective );
 in.host_project = GetBool( GSE_CALL, o, "host_project", in.host_project );
 in.protected_home = GetBool( GSE_CALL, o, "protected_home", in.protected_home );
 in.shared_techs = GetInt( GSE_CALL, o, "shared_techs", in.shared_techs );
 in.defender_only_techs = GetInt( GSE_CALL, o, "defender_only_techs", in.defender_only_techs );
 in.spoils_of_war = GetBool( GSE_CALL, o, "spoils_of_war", in.spoils_of_war );
 in.faction_techsteal = GetBool( GSE_CALL, o, "faction_techsteal", in.faction_techsteal );
 in.follow_acquisition = GetBool( GSE_CALL, o, "follow_acquisition", in.follow_acquisition );
 in.current_turn = GetInt( GSE_CALL, o, "current_turn", in.current_turn );
 const auto r = base::EvaluateBaseCapture( in );
 Elements bases_out;
 for ( const auto& b : r.bases ) {
	 bases_out.push_back( MakeObj( GSE_CALL, {
												 { "x", VALUE( gse::value::Int, , b.x ) },
												 { "y", VALUE( gse::value::Int, , b.y ) },
												 { "owner", VALUE( gse::value::Int, , b.owner ) },
												 { "former_owner", VALUE( gse::value::Int, , b.former_owner ) },
												 { "population", VALUE( gse::value::Int, , b.population ) },
												 { "assimilation_turns", VALUE( gse::value::Int, , b.assimilation_turns ) },
												 { "nerve_staple_turns", VALUE( gse::value::Int, , b.nerve_staple_turns ) },
												 { "facilities", MakeIntArr( GSE_CALL, b.facilities ) },
											 } ) );
 }
 gse::Value* picker = r.tech_picker.has_value() ? MakeObj( GSE_CALL, {
																		 { "captor", VALUE( gse::value::Int, , r.tech_picker->captor ) },
																		 { "mode", VALUE( gse::value::Int, , r.tech_picker->mode ) },
																		 { "source", VALUE( gse::value::Int, , r.tech_picker->source ) },
																	 } )
												: static_cast< gse::Value* >( VALUE( gse::value::Null ) );
 gse::Value* acq = r.acquisition.has_value() ? MakeObj( GSE_CALL, {
																	  { "captor", VALUE( gse::value::Int, , r.acquisition->captor ) },
																	  { "selected", VALUE( gse::value::Int, , r.acquisition->selected ) },
																	  { "source", VALUE( gse::value::Int, , r.acquisition->source ) },
																	  { "tech_77_owners", VALUE( gse::value::Int, , r.acquisition->tech_77_owners ) },
																	  { "tech_77_source", VALUE( gse::value::Int, , r.acquisition->tech_77_source ) },
																  } )
											 : static_cast< gse::Value* >( VALUE( gse::value::Null ) );
 return MakeObj( GSE_CALL, {
							   { "energy_quote", VALUE( gse::value::Int, , r.energy_quote ) },
							   { "defender_credits", VALUE( gse::value::Int, , r.defender_credits ) },
							   { "captor_credits", VALUE( gse::value::Int, , r.captor_credits ) },
							   { "market_reserve", VALUE( gse::value::Int, , r.market_reserve ) },
							   { "market_deadline", VALUE( gse::value::Int, , r.market_deadline ) },
							   { "captor_bases", VALUE( gse::value::Int, , r.captor_bases ) },
							   { "defender_bases", VALUE( gse::value::Int, , r.defender_bases ) },
							   { "genome_project_base", VALUE( gse::value::Int, , r.genome_project_base ) },
							   { "merchant_exchange_base", VALUE( gse::value::Int, , r.merchant_exchange_base ) },
							   { "captor_research", VALUE( gse::value::Int, , r.captor_research ) },
							   { "tech_picker", picker },
							   { "acquisition", acq },
							   { "bases", VALUE( gse::value::Array, , bases_out ) },
						   } );
 } )
 }
 ,
	 { "growth_lifecycle", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::GrowthLifecycleInput in{};
 in.social_growth = GetInt( GSE_CALL, o, "social_growth", in.social_growth );
 in.creche = GetBool( GSE_CALL, o, "creche", in.creche );
 in.golden_age = GetBool( GSE_CALL, o, "golden_age", in.golden_age );
 in.hab_complex = GetBool( GSE_CALL, o, "hab_complex", in.hab_complex );
 in.hab_dome = GetBool( GSE_CALL, o, "hab_dome", in.hab_dome );
 in.objective = GetBool( GSE_CALL, o, "objective", in.objective );
 in.cloning_vats = GetEnumInt< base::GrowthProjectHost >( GSE_CALL, o, "cloning_vats", in.cloning_vats );
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.nutrient_storage = GetInt( GSE_CALL, o, "nutrient_storage", in.nutrient_storage );
 in.nutrient_intake = GetInt( GSE_CALL, o, "nutrient_intake", in.nutrient_intake );
 const auto r = base::EvaluateBaseGrowthLifecycle( in );
 Elements events;
 for ( const auto& ev : r.events ) {
	 events.push_back( MakeObj( GSE_CALL, {
											  { "event", VALUE( gse::value::String, , ev.event ) },
											  { "population", VALUE( gse::value::Int, , ev.population ) },
											  { "storage", VALUE( gse::value::Int, , ev.storage ) },
										  } ) );
 }
 return MakeObj( GSE_CALL, {
							   { "checkpoint", VALUE( gse::value::String, , r.checkpoint ) },
							   { "consumption", VALUE( gse::value::Int, , r.consumption ) },
							   { "effective_growth", VALUE( gse::value::Int, , r.effective_growth ) },
							   { "events", VALUE( gse::value::Array, , events ) },
							   { "final_surplus", VALUE( gse::value::Int, , r.final_surplus ) },
							   { "nutrient_cost_factor", VALUE( gse::value::Int, , r.nutrient_cost_factor ) },
							   { "population", VALUE( gse::value::Int, , r.population ) },
							   { "popup_requests", MakeStrArr( GSE_CALL, r.popup_requests ) },
							   { "storage", VALUE( gse::value::Int, , r.storage ) },
							   { "storage_after_nutrients", VALUE( gse::value::Int, , r.storage_after_nutrients ) },
							   { "surplus", VALUE( gse::value::Int, , r.surplus ) },
							   { "threshold", MakeOptInt( GSE_CALL, r.threshold ) },
						   } );
 } )
 }
 ,
	 { "happiness_transition", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::HappinessTransitionInput in{};
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.talents = GetInt( GSE_CALL, o, "talents", in.talents );
 in.drones = GetInt( GSE_CALL, o, "drones", in.drones );
 in.prior_age = GetBool( GSE_CALL, o, "prior_age", in.prior_age );
 in.prior_riot = GetBool( GSE_CALL, o, "prior_riot", in.prior_riot );
 in.staple_turns = GetInt( GSE_CALL, o, "staple_turns", in.staple_turns );
 in.telepathic_matrix = GetEnumInt< base::GrowthProjectHost >( GSE_CALL, o, "telepathic_matrix", in.telepathic_matrix );
 const auto r = base::EvaluateHappinessTransition( in );
 return MakeObj( GSE_CALL, {
							   { "golden_age", VALUE( gse::value::Bool, , r.golden_age ) },
							   { "drone_riot", VALUE( gse::value::Bool, , r.drone_riot ) },
							   { "popup_requests", MakeStrArr( GSE_CALL, r.popup_requests ) },
							   { "riot_handler_entered", VALUE( gse::value::Bool, , r.riot_handler_entered ) },
						   } );
 } )
 }
 ,
	 { "stockpile_energy", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::StockpileEnergyInput in{};
 in.mineral_surplus = GetInt( GSE_CALL, o, "mineral_surplus", in.mineral_surplus );
 in.prior_economy = GetInt( GSE_CALL, o, "prior_economy", in.prior_economy );
 in.queued = GetBool( GSE_CALL, o, "queued", in.queued );
 in.was_queued = GetBool( GSE_CALL, o, "was_queued", in.was_queued );
 in.energy_grid = GetEnumInt< base::GrowthProjectHost >( GSE_CALL, o, "energy_grid", in.energy_grid );
 return VALUE( gse::value::Int, , base::EvaluateStockpileEnergyEconomy( in ) );
 } )
 }
 ,
	 { "colony_pod_cost", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::ColonyPodCostInput in{};
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.nutrient_storage = GetInt( GSE_CALL, o, "nutrient_storage", in.nutrient_storage );
 in.objective = GetBool( GSE_CALL, o, "objective", in.objective );
 in.colony_plan = GetBool( GSE_CALL, o, "colony_plan", in.colony_plan );
 const auto r = base::EvaluateColonyPodPopulationCost( in );
 return MakeObj( GSE_CALL, {
							   { "population", VALUE( gse::value::Int, , r.population ) },
							   { "storage", VALUE( gse::value::Int, , r.storage ) },
							   { "base_removal_requested", VALUE( gse::value::Bool, , r.base_removal_requested ) },
						   } );
 } )
 }
 ,
	 { "nutrient_growth_decision", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::NutrientGrowthDecisionInput in{};
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.hab_complex = GetBool( GSE_CALL, o, "hab_complex", in.hab_complex );
 in.habitation_dome = GetBool( GSE_CALL, o, "habitation_dome", in.habitation_dome );
 in.hab_limit = GetInt( GSE_CALL, o, "hab_limit", in.hab_limit );
 in.dome_limit = GetInt( GSE_CALL, o, "dome_limit", in.dome_limit );
 in.population_rule = GetInt( GSE_CALL, o, "population_rule", in.population_rule );
 in.ascetic_virtues = GetEnumInt< base::GrowthDecisionProjectSite >( GSE_CALL, o, "ascetic_virtues", in.ascetic_virtues );
 in.cloning_vats = GetEnumInt< base::GrowthDecisionProjectSite >( GSE_CALL, o, "cloning_vats", in.cloning_vats );
 in.creche = GetBool( GSE_CALL, o, "creche", in.creche );
 in.growth = GetInt( GSE_CALL, o, "growth", in.growth );
 in.state = GetEnumInt< base::BaseMoodState >( GSE_CALL, o, "state", in.state );
 in.intake = GetInt( GSE_CALL, o, "intake", in.intake );
 in.stock = GetInt( GSE_CALL, o, "stock", in.stock );
 const auto r = base::EvaluateNutrientGrowthDecision( in );
 return MakeObj( GSE_CALL, {
							   { "required_facility_id", VALUE( gse::value::Int, , r.required_facility_id ) },
							   { "population_goal", VALUE( gse::value::Int, , r.population_goal ) },
							   { "after_nutrient", MakeObj( GSE_CALL, {
																		  { "intake", VALUE( gse::value::Int, , r.after_nutrient.intake ) },
																		  { "consumption", VALUE( gse::value::Int, , r.after_nutrient.consumption ) },
																		  { "surplus", VALUE( gse::value::Int, , r.after_nutrient.surplus ) },
																		  { "growth_rating", VALUE( gse::value::Int, , r.after_nutrient.growth_rating ) },
																		  { "stock", VALUE( gse::value::Int, , r.after_nutrient.stock ) },
																	  } ) },
							   { "growth", MakeObj( GSE_CALL, {
																  { "checkpoint", VALUE( gse::value::String, , r.growth.checkpoint ) },
																  { "population", VALUE( gse::value::Int, , r.growth.population ) },
																  { "stock", VALUE( gse::value::Int, , r.growth.stock ) },
																  { "recalculation_base_id", VALUE( gse::value::Int, , r.growth.recalculation_base_id ) },
															  } ) },
						   } );
 } )
 }
 ,
	 { "production_quote", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 base::BaseProductionQuoteInput in{};
 in.unit_id = GetInt( GSE_CALL, o, "unit_id", in.unit_id );
 in.base_id = GetInt( GSE_CALL, o, "base_id", in.base_id );
 in.stored_rows = GetInt( GSE_CALL, o, "stored_rows", in.stored_rows );
 in.plan = GetInt( GSE_CALL, o, "plan", in.plan );
 in.offense = GetInt( GSE_CALL, o, "offense", in.offense );
 in.brood_pit = GetBool( GSE_CALL, o, "brood_pit", in.brood_pit );
 in.prototyped = GetBool( GSE_CALL, o, "prototyped", in.prototyped );
 in.free_prototypes = GetBool( GSE_CALL, o, "free_prototypes", in.free_prototypes );
 in.skunkworks = GetBool( GSE_CALL, o, "skunkworks", in.skunkworks );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.triad = GetInt( GSE_CALL, o, "triad", in.triad );
 in.reactor = GetInt( GSE_CALL, o, "reactor", in.reactor );
 in.component_cost = GetInt( GSE_CALL, o, "component_cost", in.component_cost );
 in.surcharge_percent = GetInt( GSE_CALL, o, "surcharge_percent", in.surcharge_percent );
 const auto r = base::EvaluateBaseProductionQuote( in );
 return MakeObj( GSE_CALL, {
							   { "production_rows", VALUE( gse::value::Int, , r.production_rows ) },
							   { "has_prototype_surcharge", VALUE( gse::value::Bool, , r.has_prototype_surcharge ) },
						   } );
 } )
 }
 ,
	 { "facility_upkeep", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 std::vector< base::UpkeepFacilitySpec > facs;
 if ( const auto* farr = GetArr( GSE_CALL, o, "facilities" ) ) {
	 for ( auto* elem : *farr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "facilities elements must be Object" );
		 const auto& fo = static_cast< const gse::value::Object* >( d )->value;
		 facs.push_back( base::UpkeepFacilitySpec{
			 .id = GetInt( GSE_CALL, fo, "id", 1 ),
			 .upkeep = GetInt( GSE_CALL, fo, "upkeep", 0 ),
			 .cost_rows = GetInt( GSE_CALL, fo, "cost_rows", 1 ),
		 } );
	 }
 }
 std::vector< base::UpkeepBonusRule > bonuses;
 if ( const auto* barr = GetArr( GSE_CALL, o, "bonuses" ) ) {
	 for ( auto* elem : *barr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "bonuses elements must be Object" );
		 const auto& bo = static_cast< const gse::value::Object* >( d )->value;
		 bonuses.push_back( base::UpkeepBonusRule{
			 .kind = GetEnumInt< base::UpkeepBonusKind >( GSE_CALL, bo, "kind", base::UpkeepBonusKind::StartingFacility ),
			 .facility = GetInt( GSE_CALL, bo, "facility", 0 ),
		 } );
	 }
 }
 base::FacilityUpkeepInput in{};
 in.owner = GetInt( GSE_CALL, o, "owner", in.owner );
 in.base_id = GetInt( GSE_CALL, o, "base_id", in.base_id );
 in.facilities = facs;
 in.bonuses = bonuses;
 in.has_prerequisite = GetBool( GSE_CALL, o, "has_prerequisite", in.has_prerequisite );
 in.best_reactor = GetInt( GSE_CALL, o, "best_reactor", in.best_reactor );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.project = GetEnumInt< base::UpkeepProjectSite >( GSE_CALL, o, "project", in.project );
 in.carry = GetBool( GSE_CALL, o, "carry", in.carry );
 in.credits = GetInt( GSE_CALL, o, "credits", in.credits );
 in.current_item = GetInt( GSE_CALL, o, "current_item", in.current_item );
 in.industry = GetInt( GSE_CALL, o, "industry", in.industry );
 in.initial_maintenance_total = GetInt( GSE_CALL, o, "initial_maintenance_total", in.initial_maintenance_total );
 const auto r = base::EvaluateFacilityUpkeep( in );
 return MakeObj( GSE_CALL, {
							   { "facility_quotes", MakeIntArr( GSE_CALL, r.facility_quotes ) },
							   { "credits", VALUE( gse::value::Int, , r.credits ) },
							   { "maintenance_total", VALUE( gse::value::Int, , r.maintenance_total ) },
							   { "carry", VALUE( gse::value::Bool, , r.carry ) },
							   { "installed", MakeIntArr( GSE_CALL, r.installed ) },
							   { "checkpoint", VALUE( gse::value::String, , r.checkpoint ) },
						   } );
 } )
 }
 ,
	 { "facility_availability", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 const auto installed = GetIntVec( GSE_CALL, o, "installed" );
 const auto queue = GetIntVec( GSE_CALL, o, "queue" );
 base::FacilityAvailabilityInput in{};
 in.facility = GetInt( GSE_CALL, o, "facility", in.facility );
 in.prerequisite = GetEnumInt< base::FacilityPrereqStatus >( GSE_CALL, o, "prerequisite", in.prerequisite );
 in.installed = installed;
 in.queue = queue;
 in.queue_count = GetInt( GSE_CALL, o, "queue_count", static_cast< int >( queue.size() ) );
 in.site = GetEnumInt< base::FacilitySiteKind >( GSE_CALL, o, "site", in.site );
 in.expansion = GetBool( GSE_CALL, o, "expansion", in.expansion );
 in.alien = GetBool( GSE_CALL, o, "alien", in.alien );
 in.project = GetEnumInt< base::FacilityProjectGrant >( GSE_CALL, o, "project", in.project );
 in.host = GetEnumInt< base::FacilityProjectHost >( GSE_CALL, o, "host", in.host );
 const auto r = base::EvaluateFacilityAvailability( in );
 return MakeObj( GSE_CALL, {
							   { "available", VALUE( gse::value::Bool, , r.available ) },
							   { "checkpoint", VALUE( gse::value::String, , r.checkpoint ) },
						   } );
 } )
 }
 ,
 }
 ;
 return MakeObj( GSE_CALL, api );
 }

 // ============================================================================
 // Domain 3: World, Map, Terraforming & Units
 // ============================================================================

 map::MovementTileState ParseMoveTile( GSE_CALLABLE, const Props& o ) {
	 map::MovementTileState t{};
	 t.altitude = GetInt( GSE_CALL, o, "altitude", t.altitude );
	 t.rockiness = GetInt( GSE_CALL, o, "rockiness", t.rockiness );
	 t.has_base = GetBool( GSE_CALL, o, "has_base", t.has_base );
	 t.has_road = GetBool( GSE_CALL, o, "has_road", t.has_road );
	 t.has_tube = GetBool( GSE_CALL, o, "has_tube", t.has_tube );
	 t.has_fungus = GetBool( GSE_CALL, o, "has_fungus", t.has_fungus );
	 t.has_river = GetBool( GSE_CALL, o, "has_river", t.has_river );
	 t.has_forest = GetBool( GSE_CALL, o, "has_forest", t.has_forest );
	 return t;
 }

 gse::Value* WrapRepairSnap( GSE_CALLABLE, const unit::UnitRepairSnapshot& s ) {
	 return MakeObj( GSE_CALL, {
								   { "damage", VALUE( gse::value::Int, , s.damage ) },
								   { "flags", VALUE( gse::value::Int, , s.flags ) },
								   { "iterations", VALUE( gse::value::Int, , s.iterations ) },
								   { "moves_spent", VALUE( gse::value::Int, , s.moves_spent ) },
								   { "order", VALUE( gse::value::Int, , s.order ) },
								   { "owner", VALUE( gse::value::Int, , s.owner ) },
								   { "state", VALUE( gse::value::Int, , s.state ) },
							   } );
 }

 gse::Value* WrapClimateState( GSE_CALLABLE, const map::TileClimateState& s ) {
	 return MakeObj( GSE_CALL, {
								   { "climate", VALUE( gse::value::Int, , static_cast< int >( s.climate ) ) },
								   { "rocky_flags", VALUE( gse::value::Int, , static_cast< int >( s.rocky_flags ) ) },
								   { "region", VALUE( gse::value::Int, , static_cast< int >( s.region ) ) },
								   { "landmarks", VALUE( gse::value::Int, , static_cast< int64_t >( s.landmarks ) ) },
								   { "draw_state", VALUE( gse::value::Int, , static_cast< int64_t >( s.draw_state ) ) },
							   } );
 }

 gse::Value* BuildWorldBindings( GSE_CALLABLE ) {
	 Props api = {
		 { "tile_yields", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
	 const auto techs = GetIntVec( GSE_CALL, o, "techs" );
	 map::TileYieldQuery q{};
	 q.altitude = GetInt( GSE_CALL, o, "altitude", q.altitude );
	 q.rainfall = GetInt( GSE_CALL, o, "rainfall", q.rainfall );
	 q.rockiness = GetInt( GSE_CALL, o, "rockiness", q.rockiness );
	 q.surface = GetEnumInt< map::TileSurface >( GSE_CALL, o, "surface", q.surface );
	 q.bonus = GetEnumInt< map::TileBonus >( GSE_CALL, o, "bonus", q.bonus );
	 q.river = GetBool( GSE_CALL, o, "river", q.river );
	 q.landmark = GetEnumInt< map::TileLandmark >( GSE_CALL, o, "landmark", q.landmark );
	 q.landmark_code = GetInt( GSE_CALL, o, "landmark_code", q.landmark_code );
	 q.landmark_disabled = GetBool( GSE_CALL, o, "landmark_disabled", q.landmark_disabled );
	 q.techs = techs;
	 q.planet = GetInt( GSE_CALL, o, "planet", q.planet );
	 q.economy = GetInt( GSE_CALL, o, "economy", q.economy );
	 q.facilities = GetEnumInt< map::ContextBaseFacilities >( GSE_CALL, o, "facilities", q.facilities );
	 q.mirror_neighbors = GetInt( GSE_CALL, o, "mirror_neighbors", q.mirror_neighbors );
	 q.manifold_project = GetBool( GSE_CALL, o, "manifold_project", q.manifold_project );
	 const auto r = map::EvaluateTileYields( q );
	 const auto wrap_triple = [ & ]( const map::ResourceTriple& t ) {
		 return MakeObj( GSE_CALL, {
									   { "nutrients", VALUE( gse::value::Int, , t.nutrients ) },
									   { "minerals", VALUE( gse::value::Int, , t.minerals ) },
									   { "energy", VALUE( gse::value::Int, , t.energy ) },
								   } );
	 };
	 return MakeObj( GSE_CALL, {
								   { "bonus_type", VALUE( gse::value::Int, , r.bonus_type ) },
								   { "fungus_potential", wrap_triple( r.fungus_potential ) },
								   { "yields", wrap_triple( r.yields ) },
								   { "reduction", wrap_triple( r.reduction ) },
								   { "base_energy_cache", VALUE( gse::value::Int, , r.base_energy_cache ) },
							   } );
 } )
 }
 ,
	 { "former_work", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 map::FormerWorkQuery q{};
 q.action = GetInt( GSE_CALL, o, "action", q.action );
 q.altitude = GetInt( GSE_CALL, o, "altitude", q.altitude );
 q.rockiness = GetInt( GSE_CALL, o, "rockiness", q.rockiness );
 q.has_farm = GetBool( GSE_CALL, o, "has_farm", q.has_farm );
 q.has_road = GetBool( GSE_CALL, o, "has_road", q.has_road );
 q.has_river = GetBool( GSE_CALL, o, "has_river", q.has_river );
 q.has_forest = GetBool( GSE_CALL, o, "has_forest", q.has_forest );
 q.has_fungus = GetBool( GSE_CALL, o, "has_fungus", q.has_fungus );
 q.rule_turns = GetInt( GSE_CALL, o, "rule_turns", q.rule_turns );
 q.advanced_rule_turns = GetInt( GSE_CALL, o, "advanced_rule_turns", q.advanced_rule_turns );
 q.super_former = GetBool( GSE_CALL, o, "super_former", q.super_former );
 q.fungicidal = GetBool( GSE_CALL, o, "fungicidal", q.fungicidal );
 q.weather_paradigm = GetBool( GSE_CALL, o, "weather_paradigm", q.weather_paradigm );
 q.xenoempathy_dome = GetBool( GSE_CALL, o, "xenoempathy_dome", q.xenoempathy_dome );
 q.moves_spent = GetInt( GSE_CALL, o, "moves_spent", q.moves_spent );
 q.work_done = GetInt( GSE_CALL, o, "work_done", q.work_done );
 q.speed_subunits = GetInt( GSE_CALL, o, "speed_subunits", q.speed_subunits );
 const auto r = map::EstimateFormerWork( q );
 return MakeObj( GSE_CALL, {
							   { "contribution_points", VALUE( gse::value::Int, , r.contribution_points ) },
							   { "remaining_turns", VALUE( gse::value::Int, , r.remaining_turns ) },
						   } );
 } )
 }
 ,
	 { "elevation_fee", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 std::vector< map::ElevationFeeBase > bases;
 if ( const auto* barr = GetArr( GSE_CALL, o, "bases" ) ) {
	 for ( auto* elem : *barr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "bases elements must be Object" );
		 const auto& bo = static_cast< const gse::value::Object* >( d )->value;
		 bases.push_back( map::ElevationFeeBase{
			 .x = GetInt( GSE_CALL, bo, "x", 0 ),
			 .y = GetInt( GSE_CALL, bo, "y", 0 ),
			 .owner = GetInt( GSE_CALL, bo, "owner", 1 ),
			 .population = GetInt( GSE_CALL, bo, "population", 1 ),
		 } );
	 }
 }
 map::ElevationFeeQuery q{};
 q.target_x = GetInt( GSE_CALL, o, "target_x", q.target_x );
 q.target_y = GetInt( GSE_CALL, o, "target_y", q.target_y );
 q.map_width = GetInt( GSE_CALL, o, "map_width", q.map_width );
 q.altitude = GetInt( GSE_CALL, o, "altitude", q.altitude );
 q.fungus = GetBool( GSE_CALL, o, "fungus", q.fungus );
 q.flat_map = GetBool( GSE_CALL, o, "flat_map", q.flat_map );
 q.actor_faction = GetInt( GSE_CALL, o, "actor_faction", q.actor_faction );
 q.doctrine_air_known = GetBool( GSE_CALL, o, "doctrine_air_known", q.doctrine_air_known );
 q.discount = GetBool( GSE_CALL, o, "discount", q.discount );
 q.pact_with_foreign = GetBool( GSE_CALL, o, "pact_with_foreign", q.pact_with_foreign );
 q.bases = bases;
 const auto r = map::QuoteElevationFee( q );
 return MakeObj( GSE_CALL, {
							   { "energy_credits", VALUE( gse::value::Int, , r.energy_credits ) },
							   { "final_base_search_distance", VALUE( gse::value::Int, , r.final_base_search_distance ) },
						   } );
 } )
 }
 ,
	 { "prototype_cost", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 unit::PrototypeComponents c{};
 c.chassis_cost = GetInt( GSE_CALL, o, "chassis_cost", c.chassis_cost );
 c.triad = GetInt( GSE_CALL, o, "triad", c.triad );
 c.missile = GetBool( GSE_CALL, o, "missile", c.missile );
 c.offense = GetInt( GSE_CALL, o, "offense", c.offense );
 c.weapon_mode = GetInt( GSE_CALL, o, "weapon_mode", c.weapon_mode );
 c.weapon_cost = GetInt( GSE_CALL, o, "weapon_cost", c.weapon_cost );
 c.armor_cost = GetInt( GSE_CALL, o, "armor_cost", c.armor_cost );
 c.reactor = GetInt( GSE_CALL, o, "reactor", c.reactor );
 std::vector< unit::AbilityCostEntry > abils;
 if ( const auto* aarr = GetArr( GSE_CALL, o, "abilities" ) ) {
	 for ( auto* elem : *aarr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "abilities elements must be Object" );
		 const auto& ao = static_cast< const gse::value::Object* >( d )->value;
		 abils.push_back( unit::AbilityCostEntry{
			 .slot = GetInt( GSE_CALL, ao, "slot", 0 ),
			 .cost_code = GetInt( GSE_CALL, ao, "cost_code", 0 ),
			 .land_surcharge = GetBool( GSE_CALL, ao, "land_surcharge", false ),
		 } );
	 }
 }
 return VALUE( gse::value::Int, , unit::PrototypeAbilityCost( c, abils ) );
 } )
 }
 ,
	 { "upgrade_quote", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 const auto parse_design = [ & ]( const Props& d ) {
	 unit::UpgradeDesignStats s{};
	 s.design_id = GetInt( GSE_CALL, d, "design_id", s.design_id );
	 s.chassis_speed = GetInt( GSE_CALL, d, "chassis_speed", s.chassis_speed );
	 s.weapon_cost = GetInt( GSE_CALL, d, "weapon_cost", s.weapon_cost );
	 s.armor_cost = GetInt( GSE_CALL, d, "armor_cost", s.armor_cost );
	 s.stored_rows = GetInt( GSE_CALL, d, "stored_rows", s.stored_rows );
	 s.prototyped = GetBool( GSE_CALL, d, "prototyped", s.prototyped );
	 return s;
 };
 unit::UpgradeDesignStats src{}, dst{};
 if ( const auto* so = GetObj( GSE_CALL, o, "source" ) ) src = parse_design( *so );
 if ( const auto* to = GetObj( GSE_CALL, o, "target" ) ) dst = parse_design( *to );
 const bool nano = GetBool( GSE_CALL, o, "owns_nano_factory", false );
 return VALUE( gse::value::Int, , unit::UpgradeEnergyQuote( src, dst, nano ) );
 } )
 }
 ,
	 { "movement_step_cost", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 map::MovementStepQuery q{};
 if ( const auto* s = GetObj( GSE_CALL, o, "source" ) ) q.source = ParseMoveTile( GSE_CALL, *s );
 if ( const auto* d = GetObj( GSE_CALL, o, "destination" ) ) q.destination = ParseMoveTile( GSE_CALL, *d );
 q.is_diagonal = GetBool( GSE_CALL, o, "is_diagonal", q.is_diagonal );
 q.chassis = GetInt( GSE_CALL, o, "chassis", q.chassis );
 q.chassis_speed = GetInt( GSE_CALL, o, "chassis_speed", q.chassis_speed );
 q.unit_slot = GetInt( GSE_CALL, o, "unit_slot", q.unit_slot );
 q.offense = GetInt( GSE_CALL, o, "offense", q.offense );
 q.plan = GetInt( GSE_CALL, o, "plan", q.plan );
 q.faction = GetInt( GSE_CALL, o, "faction", q.faction );
 q.planet = GetInt( GSE_CALL, o, "planet", q.planet );
 q.xeno_owner = GetInt( GSE_CALL, o, "xeno_owner", q.xeno_owner );
 q.antigrav = GetBool( GSE_CALL, o, "antigrav", q.antigrav );
 q.toggle = GetBool( GSE_CALL, o, "toggle", q.toggle );
 q.road_rate = GetInt( GSE_CALL, o, "road_rate", q.road_rate );
 return VALUE( gse::value::Int, , map::MovementStepCost( q ) );
 } )
 }
 ,
	 { "unit_speed", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 unit::SpeedInput in{};
 in.design = GetInt( GSE_CALL, o, "design", in.design );
 in.faction = GetInt( GSE_CALL, o, "faction", in.faction );
 in.chassis = GetInt( GSE_CALL, o, "chassis", in.chassis );
 in.chassis_speed = GetInt( GSE_CALL, o, "chassis_speed", in.chassis_speed );
 in.reactor = GetInt( GSE_CALL, o, "reactor", in.reactor );
 in.damage = GetInt( GSE_CALL, o, "damage", in.damage );
 in.morale = GetInt( GSE_CALL, o, "morale", in.morale );
 in.road_rate = GetInt( GSE_CALL, o, "road_rate", in.road_rate );
 in.has_air_superiority = GetBool( GSE_CALL, o, "has_air_superiority", in.has_air_superiority );
 in.has_antigrav = GetBool( GSE_CALL, o, "has_antigrav", in.has_antigrav );
 in.has_fuel_nanocells = GetBool( GSE_CALL, o, "has_fuel_nanocells", in.has_fuel_nanocells );
 in.has_heavy_transport = GetBool( GSE_CALL, o, "has_heavy_transport", in.has_heavy_transport );
 in.has_slow = GetBool( GSE_CALL, o, "has_slow", in.has_slow );
 in.transport_mode = GetBool( GSE_CALL, o, "transport_mode", in.transport_mode );
 in.psi_offense = GetBool( GSE_CALL, o, "psi_offense", in.psi_offense );
 in.cloudbase_owner = GetInt( GSE_CALL, o, "cloudbase_owner", in.cloudbase_owner );
 in.maritime_owner = GetInt( GSE_CALL, o, "maritime_owner", in.maritime_owner );
 const auto r = unit::EvaluateUnitSpeed( in );
 return MakeObj( GSE_CALL, {
							   { "prototype_subunits", VALUE( gse::value::Int, , r.prototype_subunits ) },
							   { "vehicle_subunits", VALUE( gse::value::Int, , r.vehicle_subunits ) },
							   { "vehicle_without_elite_subunits", VALUE( gse::value::Int, , r.vehicle_without_elite_subunits ) },
						   } );
 } )
 }
 ,
	 { "transport_capacity", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 unit::TransportCapacityInput in{};
 in.chassis = GetInt( GSE_CALL, o, "chassis", in.chassis );
 in.chassis_cargo = GetInt( GSE_CALL, o, "chassis_cargo", in.chassis_cargo );
 in.reactor = GetInt( GSE_CALL, o, "reactor", in.reactor );
 in.has_heavy_transport = GetBool( GSE_CALL, o, "has_heavy_transport", in.has_heavy_transport );
 in.has_slow = GetBool( GSE_CALL, o, "has_slow", in.has_slow );
 return VALUE( gse::value::Int, , unit::DesignTransportCapacity( in ) );
 } )
 }
 ,
	 { "vehicle_cargo", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 unit::VehicleCargoInput in{};
 in.design = GetInt( GSE_CALL, o, "design", in.design );
 in.stored_capacity = GetInt( GSE_CALL, o, "stored_capacity", in.stored_capacity );
 in.morale = GetInt( GSE_CALL, o, "morale", in.morale );
 in.psi_offense = GetBool( GSE_CALL, o, "psi_offense", in.psi_offense );
 return VALUE( gse::value::Int, , unit::VehicleCargoCapacity( in ) );
 } )
 }
 ,
	 { "drop_range", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 unit::DropRangeInput in{};
 in.faction = GetInt( GSE_CALL, o, "faction", in.faction );
 in.width = GetInt( GSE_CALL, o, "width", in.width );
 in.height = GetInt( GSE_CALL, o, "height", in.height );
 in.ordinary_range = GetInt( GSE_CALL, o, "ordinary_range", in.ordinary_range );
 in.orbital_tech = GetInt( GSE_CALL, o, "orbital_tech", in.orbital_tech );
 in.tech_owners = GetUInt32( GSE_CALL, o, "tech_owners", in.tech_owners );
 in.elevator_owner = GetInt( GSE_CALL, o, "elevator_owner", in.elevator_owner );
 return VALUE( gse::value::Int, , unit::EvaluateDropRange( in ) );
 } )
 }
 ,
	 { "air_fuel", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 unit::AirFuelInput in{};
 in.chassis = GetInt( GSE_CALL, o, "chassis", in.chassis );
 in.range_turns = GetInt( GSE_CALL, o, "range_turns", in.range_turns );
 in.movement_turns = GetInt( GSE_CALL, o, "movement_turns", in.movement_turns );
 in.moves_spent = GetInt( GSE_CALL, o, "moves_spent", in.moves_spent );
 in.site = GetEnumInt< unit::AirRefuelSite >( GSE_CALL, o, "site", in.site );
 in.reactor = GetInt( GSE_CALL, o, "reactor", in.reactor );
 in.damage = GetInt( GSE_CALL, o, "damage", in.damage );
 in.chassis_speed = GetInt( GSE_CALL, o, "chassis_speed", in.chassis_speed );
 in.road_rate = GetInt( GSE_CALL, o, "road_rate", in.road_rate );
 const auto r = unit::EvaluateAirFuel( in );
 return MakeObj( GSE_CALL, {
							   { "turn_upkeep", MakeObj( GSE_CALL, {
																	   { "checkpoint", VALUE( gse::value::Int, , static_cast< int >( r.turn_upkeep.checkpoint ) ) },
																	   { "damage", VALUE( gse::value::Int, , r.turn_upkeep.damage ) },
																	   { "movement_turns", VALUE( gse::value::Int, , r.turn_upkeep.movement_turns ) },
																	   { "state_flags", VALUE( gse::value::Int, , r.turn_upkeep.state_flags ) },
																   } ) },
							   { "order_arrival", MakeObj( GSE_CALL, {
																		 { "checkpoint", VALUE( gse::value::Int, , static_cast< int >( r.order_arrival.checkpoint ) ) },
																		 { "damage", VALUE( gse::value::Int, , r.order_arrival.damage ) },
																		 { "movement_turns", VALUE( gse::value::Int, , r.order_arrival.movement_turns ) },
																		 { "state_flags", VALUE( gse::value::Int, , r.order_arrival.state_flags ) },
																	 } ) },
						   } );
 } )
 }
 ,
	 { "unit_repair", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 unit::RepairPhaseInput in{};
 in.unit = GetEnumInt< unit::RepairUnitKind >( GSE_CALL, o, "unit", in.unit );
 in.reactor = GetInt( GSE_CALL, o, "reactor", in.reactor );
 in.damage = GetInt( GSE_CALL, o, "damage", in.damage );
 in.sentry = GetBool( GSE_CALL, o, "sentry", in.sentry );
 in.site = GetEnumInt< unit::RepairSiteKind >( GSE_CALL, o, "site", in.site );
 in.friendly = GetBool( GSE_CALL, o, "friendly", in.friendly );
 in.facility = GetEnumInt< unit::RepairFacilityKind >( GSE_CALL, o, "facility", in.facility );
 in.project = GetEnumInt< unit::RepairProjectKind >( GSE_CALL, o, "project", in.project );
 in.host = GetEnumInt< unit::ProjectHostKind >( GSE_CALL, o, "host", in.host );
 in.moved = GetBool( GSE_CALL, o, "moved", in.moved );
 const auto r = unit::EvaluateRepairPhase( in );
 return MakeObj( GSE_CALL, {
							   { "odp_deployed", VALUE( gse::value::Int, , r.odp_deployed ) },
							   { "unit", WrapRepairSnap( GSE_CALL, r.unit ) },
							   { "rival", WrapRepairSnap( GSE_CALL, r.rival ) },
						   } );
 } )
 }
 ,
	 { "monolith_encounter", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 unit::MonolithEncounterInput in{};
 in.unit = GetEnumInt< unit::RepairUnitKind >( GSE_CALL, o, "unit", in.unit );
 in.reactor = GetInt( GSE_CALL, o, "reactor", in.reactor );
 in.damage = GetInt( GSE_CALL, o, "damage", in.damage );
 in.sentry = GetBool( GSE_CALL, o, "sentry", in.sentry );
 in.prior_upgrade = GetBool( GSE_CALL, o, "prior_upgrade", in.prior_upgrade );
 in.multiplayer_active = GetBool( GSE_CALL, o, "multiplayer_active", in.multiplayer_active );
 const auto r = unit::EvaluateMonolithEncounter( in );
 return MakeObj( GSE_CALL, {
							   { "checkpoint", VALUE( gse::value::Int, , static_cast< int >( r.checkpoint ) ) },
							   { "unit", WrapRepairSnap( GSE_CALL, r.unit ) },
							   { "rival", WrapRepairSnap( GSE_CALL, r.rival ) },
						   } );
 } )
 }
 ,
	 { "tile_elevation", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 map::TileElevationInput in{};
 in.x = GetInt( GSE_CALL, o, "x", in.x );
 in.y = GetInt( GSE_CALL, o, "y", in.y );
 in.climate = static_cast< uint8_t >( GetInt( GSE_CALL, o, "climate", 0 ) & 0xFF );
 in.contour = static_cast< uint8_t >( GetInt( GSE_CALL, o, "contour", 0 ) & 0xFF );
 in.sea_level = GetInt( GSE_CALL, o, "sea_level", in.sea_level );
 const auto r = map::EvaluateTileElevation( in );
 return MakeObj( GSE_CALL, {
							   { "altitude", VALUE( gse::value::Int, , r.altitude ) },
							   { "contour", VALUE( gse::value::Int, , r.contour ) },
							   { "ocean", VALUE( gse::value::Int, , r.ocean ) },
							   { "elevation_m", VALUE( gse::value::Int, , r.elevation_m ) },
						   } );
 } )
 }
 ,
	 { "tile_climate_edit", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 map::TileClimateEditInput in{};
 in.x = GetInt( GSE_CALL, o, "x", in.x );
 in.y = GetInt( GSE_CALL, o, "y", in.y );
 if ( const auto* init = GetObj( GSE_CALL, o, "initial" ) ) {
	 in.initial.climate = static_cast< uint8_t >( GetInt( GSE_CALL, *init, "climate", 0 ) & 0xFF );
	 in.initial.rocky_flags = static_cast< uint8_t >( GetInt( GSE_CALL, *init, "rocky_flags", 0 ) & 0xFF );
	 in.initial.region = static_cast< uint8_t >( GetInt( GSE_CALL, *init, "region", 0 ) & 0xFF );
	 in.initial.landmarks = GetUInt32( GSE_CALL, *init, "landmarks", 0u );
	 in.initial.draw_state = GetUInt32( GSE_CALL, *init, "draw_state", 0u );
 }
 in.rain_to = static_cast< uint8_t >( GetInt( GSE_CALL, o, "rain_to", 0 ) & 0xFF );
 in.rock_to = static_cast< uint8_t >( GetInt( GSE_CALL, o, "rock_to", 0 ) & 0xFF );
 in.region_to = static_cast< uint8_t >( GetInt( GSE_CALL, o, "region_to", 0 ) & 0xFF );
 const auto r = map::EvaluateTileClimateEditSequence( in );
 return MakeObj( GSE_CALL, {
							   { "after_climate_set", WrapClimateState( GSE_CALL, r.after_climate_set ) },
							   { "after_rocky_set", WrapClimateState( GSE_CALL, r.after_rocky_set ) },
							   { "after_region_set", WrapClimateState( GSE_CALL, r.after_region_set ) },
							   { "region_at", VALUE( gse::value::Int, , r.region_at ) },
						   } );
 } )
 }
 ,
	 { "seeded_bonus_pod", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 map::SeededBonusPodInput in{};
 in.x = GetInt( GSE_CALL, o, "x", in.x );
 in.y = GetInt( GSE_CALL, o, "y", in.y );
 in.altitude = GetInt( GSE_CALL, o, "altitude", in.altitude );
 in.items = GetUInt32( GSE_CALL, o, "items", in.items );
 in.map_seed = GetUInt32( GSE_CALL, o, "map_seed", in.map_seed );
 in.no_scattering = GetBool( GSE_CALL, o, "no_scattering", in.no_scattering );
 const auto r = map::EvaluateSeededBonusAndPod( in );
 return MakeObj( GSE_CALL, {
							   { "bonus_type", VALUE( gse::value::Int, , r.bonus_type ) },
							   { "pod_code", VALUE( gse::value::Int, , r.pod_code ) },
						   } );
 } )
 }
 ,
	 { "zone_of_control", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 map::ZocQueryInput in{};
 in.width = GetInt( GSE_CALL, o, "width", in.width );
 in.height = GetInt( GSE_CALL, o, "height", in.height );
 in.flat = GetBool( GSE_CALL, o, "flat", in.flat );
 in.multiplayer = GetBool( GSE_CALL, o, "multiplayer", in.multiplayer );
 in.x = GetInt( GSE_CALL, o, "x", in.x );
 in.y = GetInt( GSE_CALL, o, "y", in.y );
 in.altitude = GetInt( GSE_CALL, o, "altitude", in.altitude );
 in.base_owner = GetOptInt( GSE_CALL, o, "base_owner" );
 in.observer = GetInt( GSE_CALL, o, "observer", in.observer );
 const auto rels = GetIntVec( GSE_CALL, o, "relations" );
 for ( size_t i = 0; i < std::min< size_t >( rels.size(), 8 ); ++i ) {
	 in.relations[ i ] = static_cast< map::ZocRelation >( rels[ i ] );
 }
 std::vector< map::ZocOccupant > occs;
 if ( const auto* oarr = GetArr( GSE_CALL, o, "occupants" ) ) {
	 for ( auto* elem : *oarr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "occupants elements must be Object" );
		 const auto& oo = static_cast< const gse::value::Object* >( d )->value;
		 map::ZocOccupant occ{};
		 occ.x = GetInt( GSE_CALL, oo, "x", 0 );
		 occ.y = GetInt( GSE_CALL, oo, "y", 0 );
		 occ.altitude = GetInt( GSE_CALL, oo, "altitude", 3 );
		 occ.owner = GetInt( GSE_CALL, oo, "owner", 0 );
		 occ.has_base = GetBool( GSE_CALL, oo, "has_base", false );
		 if ( const auto* sarr = GetArr( GSE_CALL, oo, "stack" ) ) {
			 for ( auto* ve : *sarr ) {
				 const auto* vd = ve->Deref();
				 if ( vd->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "stack elements must be Object" );
				 const auto& vo = static_cast< const gse::value::Object* >( vd )->value;
				 occ.stack.push_back( map::ZocVehicle{
					 .invisible = GetBool( GSE_CALL, vo, "invisible", false ),
					 .visible_to = static_cast< uint8_t >( GetInt( GSE_CALL, vo, "visible_to", 0 ) & 0xFF ),
				 } );
			 }
		 }
		 occs.push_back( std::move( occ ) );
	 }
 }
 const auto r = map::EvaluateZoneOfControl( in, occs );
 return MakeObj( GSE_CALL, {
							   { "zoc_any", VALUE( gse::value::Int, , r.zoc_any ) },
							   { "zoc_veh", VALUE( gse::value::Int, , r.zoc_veh ) },
							   { "zoc_sea", VALUE( gse::value::Int, , r.zoc_sea ) },
							   { "zoc_move", VALUE( gse::value::Int, , r.zoc_move ) },
						   } );
 } )
 }
 ,
 }
 ;
 return MakeObj( GSE_CALL, api );
 }

 // ============================================================================
 // Domain 4: Diplomacy, Espionage, Council, AI & Scoring
 // ============================================================================

 ai::KnownTechSet ParseKnownTechSet( GSE_CALLABLE, const Props& o, const std::string& key ) {
	 ai::KnownTechSet known{};
	 known.fill( false );
	 for ( const int tid : GetIntVec( GSE_CALL, o, key ) ) {
		 if ( tid >= 0 && tid < ai::kDesignTechCount ) {
			 known[ static_cast< size_t >( tid ) ] = true;
		 }
	 }
	 return known;
 }

 gse::Value* BuildDiplomacyBindings( GSE_CALLABLE ) {
	 Props api = {
		 { "probe_morale_rates", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
	 espionage::ProbeMoraleRatesInput in{};
	 in.actor = GetInt( GSE_CALL, o, "actor", in.actor );
	 in.target = GetInt( GSE_CALL, o, "target", in.target );
	 in.unit_morale = GetInt( GSE_CALL, o, "unit_morale", in.unit_morale );
	 in.actor_probe = GetInt( GSE_CALL, o, "actor_probe", in.actor_probe );
	 in.target_probe = GetInt( GSE_CALL, o, "target_probe", in.target_probe );
	 in.telepathic_matrix = GetEnumInt< espionage::TelepathicMatrixHost >( GSE_CALL, o, "telepathic_matrix", in.telepathic_matrix );
	 in.target_base = GetEnumInt< espionage::TargetBaseProfile >( GSE_CALL, o, "target_base", in.target_base );
	 in.algorithmic_enhancement = GetBool( GSE_CALL, o, "algorithmic_enhancement", in.algorithmic_enhancement );
	 in.hunter_seeker = GetBool( GSE_CALL, o, "hunter_seeker", in.hunter_seeker );
	 in.risk = GetInt( GSE_CALL, o, "risk", in.risk );
	 std::vector< espionage::ProbeTechEntry > techs;
	 if ( const auto* tarr = GetArr( GSE_CALL, o, "technologies" ) ) {
		 for ( auto* elem : *tarr ) {
			 const auto* d = elem->Deref();
			 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "technologies elements must be Object" );
			 const auto& to = static_cast< const gse::value::Object* >( d )->value;
			 espionage::ProbeTechEntry t{};
			 t.id = GetInt( GSE_CALL, to, "id", 0 );
			 t.improves_probe = GetBool( GSE_CALL, to, "improves_probe", false );
			 t.owners = static_cast< uint8_t >( GetInt( GSE_CALL, to, "owners", 0 ) & 0xFF );
			 t.prerequisites = GetIntPair( GSE_CALL, to, "prerequisites", t.prerequisites );
			 techs.push_back( t );
		 }
	 }
	 const auto r = espionage::ComputeProbeMoraleAndRates( in, techs );
	 return MakeObj( GSE_CALL, {
								   { "effective_morale", VALUE( gse::value::Int, , r.effective_morale ) },
								   { "rate_return", VALUE( gse::value::Int, , r.rate_return ) },
								   { "rate_text", VALUE( gse::value::String, , r.rate_text ) },
								   { "parse_gender", VALUE( gse::value::Int, , r.parse_gender ) },
								   { "parse_plurality", VALUE( gse::value::Int, , r.parse_plurality ) },
							   } );
 } )
 }
 ,
	 { "probe_success", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 ProbeSuccessInput in{};
 in.target_faction = GetInt( GSE_CALL, o, "target_faction", in.target_faction );
 in.morale = GetInt( GSE_CALL, o, "morale", in.morale );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.probe_rating = GetInt( GSE_CALL, o, "probe_rating", in.probe_rating );
 in.base = GetEnumInt< ProbeTargetBaseKind >( GSE_CALL, o, "base", in.base );
 in.enhanced = GetBool( GSE_CALL, o, "enhanced", in.enhanced );
 in.hunter_seeker = GetBool( GSE_CALL, o, "hunter_seeker", in.hunter_seeker );
 const auto r = EvaluateProbeSuccess( in );
 return MakeObj( GSE_CALL, {
							   { "returned", VALUE( gse::value::Int, , r.returned ) },
							   { "dialog_odds", VALUE( gse::value::String, , r.dialog_odds ) },
							   { "parse_gender", VALUE( gse::value::Int, , r.parse_gender ) },
							   { "parse_plural", VALUE( gse::value::Int, , r.parse_plural ) },
						   } );
 } )
 }
 ,
	 { "mind_control_quote", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 espionage::MindControlPricingInput in{};
 in.map_width = GetInt( GSE_CALL, o, "map_width", in.map_width );
 in.flat_map = GetBool( GSE_CALL, o, "flat_map", in.flat_map );
 in.hq_x = GetOptInt( GSE_CALL, o, "hq_x" );
 in.hq_y = GetOptInt( GSE_CALL, o, "hq_y" );
 in.base_x = GetInt( GSE_CALL, o, "base_x", in.base_x );
 in.base_y = GetInt( GSE_CALL, o, "base_y", in.base_y );
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.has_genejack = GetBool( GSE_CALL, o, "has_genejack", in.has_genejack );
 in.has_creche = GetBool( GSE_CALL, o, "has_creche", in.has_creche );
 in.has_punishment = GetBool( GSE_CALL, o, "has_punishment", in.has_punishment );
 in.stapled = GetBool( GSE_CALL, o, "stapled", in.stapled );
 in.former_buyer = GetBool( GSE_CALL, o, "former_buyer", in.former_buyer );
 in.state = GetEnumInt< espionage::BaseMoodState >( GSE_CALL, o, "state", in.state );
 in.relations = GetEnumInt< espionage::BuyerRelation >( GSE_CALL, o, "relations", in.relations );
 in.grievance = GetEnumInt< espionage::TargetGrievance >( GSE_CALL, o, "grievance", in.grievance );
 in.humans = GetEnumInt< espionage::HumanParticipation >( GSE_CALL, o, "humans", in.humans );
 in.target_difficulty = GetInt( GSE_CALL, o, "target_difficulty", in.target_difficulty );
 in.target_credits = GetInt( GSE_CALL, o, "target_credits", in.target_credits );
 in.target_market_cost = GetInt( GSE_CALL, o, "target_market_cost", in.target_market_cost );
 in.buyer_mind_control_total = GetInt( GSE_CALL, o, "buyer_mind_control_total", in.buyer_mind_control_total );
 in.buyer_commerce_bonus = GetInt( GSE_CALL, o, "buyer_commerce_bonus", in.buyer_commerce_bonus );
 in.target_commerce_bonus = GetInt( GSE_CALL, o, "target_commerce_bonus", in.target_commerce_bonus );
 std::vector< espionage::GarrisonUnit > garrison;
 if ( const auto* garr = GetArr( GSE_CALL, o, "garrison" ) ) {
	 for ( auto* elem : *garr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "garrison elements must be Object" );
		 const auto& go = static_cast< const gse::value::Object* >( d )->value;
		 garrison.push_back( espionage::GarrisonUnit{
			 .plan = GetEnumInt< espionage::GarrisonPlan >( GSE_CALL, go, "plan", espionage::GarrisonPlan::Combat ),
			 .encrypted = GetBool( GSE_CALL, go, "encrypted", false ),
		 } );
	 }
 }
 const auto r = espionage::QuoteBaseMindControl( in, garrison );
 return MakeObj( GSE_CALL, {
							   { "mind_control", VALUE( gse::value::Int, , r.mind_control ) },
							   { "corner_market", VALUE( gse::value::Int, , r.corner_market ) },
						   } );
 } )
 }
 ,
	 { "world_mind_control_cost", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 WorldBaseMindControlInput in{};
 in.population = GetInt( GSE_CALL, o, "population", in.population );
 in.energy = GetInt( GSE_CALL, o, "energy", in.energy );
 in.prior_control = GetInt( GSE_CALL, o, "prior_control", in.prior_control );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.human_attacker = GetBool( GSE_CALL, o, "human_attacker", in.human_attacker );
 in.hq = GetEnumInt< MindControlHqLocation >( GSE_CALL, o, "hq", in.hq );
 in.garrison = GetEnumInt< MindControlGarrisonKind >( GSE_CALL, o, "garrison", in.garrison );
 in.has_creche = GetBool( GSE_CALL, o, "has_creche", in.has_creche );
 in.has_genejack = GetBool( GSE_CALL, o, "has_genejack", in.has_genejack );
 in.has_punishment = GetBool( GSE_CALL, o, "has_punishment", in.has_punishment );
 in.stapled = GetBool( GSE_CALL, o, "stapled", in.stapled );
 in.former_owner = GetBool( GSE_CALL, o, "former_owner", in.former_owner );
 in.state = GetEnumInt< MindControlBaseState >( GSE_CALL, o, "state", in.state );
 in.pact = GetBool( GSE_CALL, o, "pact", in.pact );
 in.grievance = GetEnumInt< MindControlGrievance >( GSE_CALL, o, "grievance", in.grievance );
 return VALUE( gse::value::Int, , EvaluateWorldBaseMindControlCost( in ) );
 } )
 }
 ,
	 { "council_standings", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 council::CouncilWorldInput in{};
 if ( const auto* barr = GetArr( GSE_CALL, o, "bases" ) ) {
	 for ( auto* elem : *barr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "bases elements must be Object" );
		 const auto& bo = static_cast< const gse::value::Object* >( d )->value;
		 in.bases.push_back( council::CouncilBase{
			 .owner = GetInt( GSE_CALL, bo, "owner", 0 ),
			 .population = GetInt( GSE_CALL, bo, "population", 0 ),
		 } );
	 }
 }
 in.empath_guild_base = GetInt( GSE_CALL, o, "empath_guild_base", in.empath_guild_base );
 in.clinical_immortality_base = GetInt( GSE_CALL, o, "clinical_immortality_base", in.clinical_immortality_base );
 in.expansion = GetBool( GSE_CALL, o, "expansion", in.expansion );
 for ( const int f : GetIntVec( GSE_CALL, o, "alien_factions" ) ) {
	 if ( f >= 1 && f <= 7 ) in.is_alien[ static_cast< size_t >( f ) ] = true;
 }
 const auto living = GetIntVec( GSE_CALL, o, "living_factions" );
 if ( living.empty() ) {
	 for ( int f = 1; f <= 7; ++f ) in.is_living[ static_cast< size_t >( f ) ] = true;
 }
 else {
	 for ( const int f : living ) {
		 if ( f >= 1 && f <= 7 ) in.is_living[ static_cast< size_t >( f ) ] = true;
	 }
 }
 if ( const auto* vm = GetArr( GSE_CALL, o, "vote_multipliers" ) ) {
	 for ( auto* elem : *vm ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "vote_multipliers elements must be Object" );
		 const auto& mo = static_cast< const gse::value::Object* >( d )->value;
		 const int f = GetInt( GSE_CALL, mo, "faction", 0 );
		 const int mult = GetInt( GSE_CALL, mo, "multiplier", -1 );
		 if ( f >= 1 && f <= 7 ) {
			 in.vote_multipliers[ static_cast< size_t >( f ) ].push_back( mult );
		 }
	 }
 }
 const auto standings = council::EvaluateCouncilStandings( in );
 Elements out;
 for ( const auto& s : standings ) {
	 out.push_back( MakeObj( GSE_CALL, {
										   { "faction", VALUE( gse::value::Int, , s.faction ) },
										   { "votes", VALUE( gse::value::Int, , s.votes ) },
										   { "eligible", VALUE( gse::value::Bool, , s.eligible ) },
									   } ) );
 }
 return VALUE( gse::value::Array, , out );
 } )
 }
 ,
	 { "world_council_votes", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 WorldCouncilVotesInput in{};
 in.faction = GetInt( GSE_CALL, o, "faction", in.faction );
 if ( const auto* barr = GetArr( GSE_CALL, o, "bases" ) ) {
	 for ( auto* elem : *barr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "bases elements must be Object" );
		 const auto& bo = static_cast< const gse::value::Object* >( d )->value;
		 in.bases.push_back( council::CouncilBase{
			 .owner = GetInt( GSE_CALL, bo, "owner", 0 ),
			 .population = GetInt( GSE_CALL, bo, "population", 0 ),
		 } );
	 }
 }
 in.guild_base = GetInt( GSE_CALL, o, "guild_base", in.guild_base );
 in.immortality_base = GetInt( GSE_CALL, o, "immortality_base", in.immortality_base );
 in.expansion = GetBool( GSE_CALL, o, "expansion", in.expansion );
 in.alien = GetBool( GSE_CALL, o, "alien", in.alien );
 in.vote_bonus = GetInt( GSE_CALL, o, "vote_bonus", in.vote_bonus );
 return VALUE( gse::value::Int, , EvaluateWorldCouncilVotes( in ) );
 } )
 }
 ,
	 { "friction_sequence", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 diplomacy::FrictionSequenceInput in{};
 in.owner = GetInt( GSE_CALL, o, "owner", in.owner );
 in.partner = GetInt( GSE_CALL, o, "partner", in.partner );
 in.cache_owner = GetInt( GSE_CALL, o, "cache_owner", in.cache_owner );
 in.cache_partner = GetInt( GSE_CALL, o, "cache_partner", in.cache_partner );
 in.friction = GetInt( GSE_CALL, o, "friction", in.friction );
 in.cached = GetInt( GSE_CALL, o, "cached", in.cached );
 in.status = GetUInt32( GSE_CALL, o, "status", in.status );
 in.reverse_status = GetUInt32( GSE_CALL, o, "reverse_status", in.reverse_status );
 const auto deltas = GetIntVec( GSE_CALL, o, "deltas" );
 const auto cps = diplomacy::EvaluateFrictionSequence( in, deltas );
 Elements out;
 for ( const auto& c : cps ) {
	 out.push_back( MakeObj( GSE_CALL, {
										   { "friction", VALUE( gse::value::Int, , c.friction ) },
										   { "cached", VALUE( gse::value::Int, , c.cached ) },
										   { "mood", VALUE( gse::value::Int, , c.mood ) },
										   { "patience", VALUE( gse::value::Int, , c.patience ) },
										   { "reverse_patience", VALUE( gse::value::Int, , c.reverse_patience ) },
									   } ) );
 }
 return VALUE( gse::value::Array, , out );
 } )
 }
 ,
	 { "two_party_atrocity", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 diplomacy::TwoPartyAtrocityInput in{};
 in.actor = GetInt( GSE_CALL, o, "actor", in.actor );
 in.victim = GetInt( GSE_CALL, o, "victim", in.victim );
 in.actor_human = GetBool( GSE_CALL, o, "actor_human", in.actor_human );
 in.event = GetEnumInt< diplomacy::AtrocityEventKind >( GSE_CALL, o, "event", in.event );
 in.skip_initial_check = GetBool( GSE_CALL, o, "skip_initial_check", in.skip_initial_check );
 in.skip_species_check = GetBool( GSE_CALL, o, "skip_species_check", in.skip_species_check );
 in.repeals = GetInt( GSE_CALL, o, "repeals", in.repeals );
 in.reinstatements = GetInt( GSE_CALL, o, "reinstatements", in.reinstatements );
 in.sunspots = GetInt( GSE_CALL, o, "sunspots", in.sunspots );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.actor_status = GetUInt32( GSE_CALL, o, "actor_status", in.actor_status );
 in.victim_status = GetUInt32( GSE_CALL, o, "victim_status", in.victim_status );
 in.victim_agenda = GetUInt32( GSE_CALL, o, "victim_agenda", in.victim_agenda );
 in.atrocities = GetInt( GSE_CALL, o, "atrocities", in.atrocities );
 in.major_atrocities = GetInt( GSE_CALL, o, "major_atrocities", in.major_atrocities );
 in.blemishes = GetInt( GSE_CALL, o, "blemishes", in.blemishes );
 in.gifts = GetInt( GSE_CALL, o, "gifts", in.gifts );
 in.sanctions = GetInt( GSE_CALL, o, "sanctions", in.sanctions );
 const auto r = diplomacy::EvaluateTwoPartyAtrocity( in );
 return MakeObj( GSE_CALL, {
							   { "atrocities", VALUE( gse::value::Int, , r.atrocities ) },
							   { "major_atrocities", VALUE( gse::value::Int, , r.major_atrocities ) },
							   { "blemishes", VALUE( gse::value::Int, , r.blemishes ) },
							   { "sanctions", VALUE( gse::value::Int, , r.sanctions ) },
							   { "victim_status", VALUE( gse::value::Int, , static_cast< int64_t >( r.victim_status ) ) },
							   { "victim_agenda", VALUE( gse::value::Int, , static_cast< int64_t >( r.victim_agenda ) ) },
							   { "victim_player_flags", VALUE( gse::value::Int, , static_cast< int64_t >( r.victim_player_flags ) ) },
							   { "notice_turns_slot", VALUE( gse::value::Int, , r.notice_turns_slot ) },
							   { "reputation", VALUE( gse::value::Int, , r.reputation ) },
						   } );
 } )
 }
 ,
	 { "select_weapon", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 std::vector< ai::WeaponComponent > comps;
 if ( const auto* carr = GetArr( GSE_CALL, o, "components" ) ) {
	 for ( auto* elem : *carr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "components elements must be Object" );
		 const auto& co = static_cast< const gse::value::Object* >( d )->value;
		 comps.push_back( ai::WeaponComponent{
			 .slot = GetInt( GSE_CALL, co, "slot", 0 ),
			 .tech = GetInt( GSE_CALL, co, "tech", -2 ),
			 .offense = GetInt( GSE_CALL, co, "offense", 0 ),
			 .mode = GetInt( GSE_CALL, co, "mode", 0 ),
			 .cost = GetInt( GSE_CALL, co, "cost", 0 ),
			 .present = true,
		 } );
	 }
 }
 const auto known = ParseKnownTechSet( GSE_CALL, o, "known_techs" );
 const int budget = GetInt( GSE_CALL, o, "budget", 0 );
 const bool restrict_modes = GetBool( GSE_CALL, o, "restrict_modes", false );
 return VALUE( gse::value::Int, , ai::SelectWeaponForBudget( comps, known, budget, restrict_modes ) );
 } )
 }
 ,
	 { "select_armor", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 std::vector< ai::ArmorComponent > comps;
 if ( const auto* carr = GetArr( GSE_CALL, o, "components" ) ) {
	 for ( auto* elem : *carr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "components elements must be Object" );
		 const auto& co = static_cast< const gse::value::Object* >( d )->value;
		 comps.push_back( ai::ArmorComponent{
			 .slot = GetInt( GSE_CALL, co, "slot", 0 ),
			 .tech = GetInt( GSE_CALL, co, "tech", -2 ),
			 .defense = GetInt( GSE_CALL, co, "defense", 0 ),
			 .cost = GetInt( GSE_CALL, co, "cost", 0 ),
			 .present = true,
		 } );
	 }
 }
 const auto known = ParseKnownTechSet( GSE_CALL, o, "known_techs" );
 const int budget = GetInt( GSE_CALL, o, "budget", 0 );
 const bool expansion = GetBool( GSE_CALL, o, "expansion", true );
 return VALUE( gse::value::Int, , ai::SelectArmorForBudget( comps, known, budget, expansion ) );
 } )
 }
 ,
	 { "pick_chassis", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 std::vector< ai::ChassisComponent > comps;
 if ( const auto* carr = GetArr( GSE_CALL, o, "components" ) ) {
	 for ( auto* elem : *carr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "components elements must be Object" );
		 const auto& co = static_cast< const gse::value::Object* >( d )->value;
		 comps.push_back( ai::ChassisComponent{
			 .slot = GetInt( GSE_CALL, co, "slot", 0 ),
			 .tech = GetInt( GSE_CALL, co, "tech", -2 ),
			 .triad = GetInt( GSE_CALL, co, "triad", 0 ),
			 .speed = GetInt( GSE_CALL, co, "speed", 0 ),
			 .range = GetInt( GSE_CALL, co, "range", 0 ),
			 .missile = GetBool( GSE_CALL, co, "missile", false ),
			 .present = true,
		 } );
	 }
 }
 const auto known = ParseKnownTechSet( GSE_CALL, o, "known_techs" );
 const int triad = GetInt( GSE_CALL, o, "triad", 0 );
 const int speed_request = GetInt( GSE_CALL, o, "speed_request", 0 );
 return VALUE( gse::value::Int, , ai::PickDesignChassis( comps, known, triad, speed_request ) );
 } )
 }
 ,
	 { "select_reactor", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 std::vector< ai::ReactorComponent > comps;
 if ( const auto* carr = GetArr( GSE_CALL, o, "components" ) ) {
	 for ( auto* elem : *carr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "components elements must be Object" );
		 const auto& co = static_cast< const gse::value::Object* >( d )->value;
		 comps.push_back( ai::ReactorComponent{
			 .slot = GetInt( GSE_CALL, co, "slot", 0 ),
			 .tech = GetInt( GSE_CALL, co, "tech", -2 ),
			 .present = true,
		 } );
	 }
 }
 const auto known = ParseKnownTechSet( GSE_CALL, o, "known_techs" );
 return VALUE( gse::value::Int, , ai::SelectBestReactorLevel( comps, known ) );
 } )
 }
 ,
	 { "tech_valuation", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 technology::TechValuationInput in{};
 in.faction = GetInt( GSE_CALL, o, "faction", in.faction );
 in.tech = GetInt( GSE_CALL, o, "tech", in.tech );
 in.weights = GetIntArrayFixed< 4 >( GSE_CALL, o, "weights", in.weights );
 in.priorities = GetIntArrayFixed< 4 >( GSE_CALL, o, "priorities", in.priorities );
 in.human = GetBool( GSE_CALL, o, "human", in.human );
 in.blind = GetBool( GSE_CALL, o, "blind", in.blind );
 in.owners = static_cast< uint8_t >( GetInt( GSE_CALL, o, "owners", 0 ) & 0xFF );
 in.vendettas = static_cast< uint8_t >( GetInt( GSE_CALL, o, "vendettas", 0 ) & 0xFF );
 in.tech_flags = GetUInt32( GSE_CALL, o, "tech_flags", in.tech_flags );
 in.turn = GetInt( GSE_CALL, o, "turn", in.turn );
 in.regional_bases = GetInt( GSE_CALL, o, "regional_bases", in.regional_bases );
 in.psi_rule = GetInt( GSE_CALL, o, "psi_rule", in.psi_rule );
 in.population_rule = GetInt( GSE_CALL, o, "population_rule", in.population_rule );
 const auto r = technology::EvaluateTechValuation( in );
 return MakeObj( GSE_CALL, {
							   { "components", MakeIntArr( GSE_CALL, r.components ) },
							   { "research_value", VALUE( gse::value::Int, , r.research_value ) },
							   { "trade_value", VALUE( gse::value::Int, , r.trade_value ) },
						   } );
 } )
 }
 ,
	 { "select_research_tech", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 technology::TechSelectionInput in{};
 in.faction = GetInt( GSE_CALL, o, "faction", in.faction );
 in.human = GetBool( GSE_CALL, o, "human", in.human );
 in.blind = GetBool( GSE_CALL, o, "blind", in.blind );
 in.expansion = GetBool( GSE_CALL, o, "expansion", in.expansion );
 in.priorities = GetIntArrayFixed< 4 >( GSE_CALL, o, "priorities", in.priorities );
 in.former_tech = GetInt( GSE_CALL, o, "former_tech", in.former_tech );
 in.seed = GetUInt32( GSE_CALL, o, "seed", in.seed );
 std::vector< technology::TechChoiceEntry > choices;
 if ( const auto* carr = GetArr( GSE_CALL, o, "choices" ) ) {
	 for ( auto* elem : *carr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "choices elements must be Object" );
		 const auto& co = static_cast< const gse::value::Object* >( d )->value;
		 choices.push_back( technology::TechChoiceEntry{
			 .id = GetInt( GSE_CALL, co, "id", 0 ),
			 .weights = GetIntArrayFixed< 4 >( GSE_CALL, co, "weights" ),
			 .owned = GetBool( GSE_CALL, co, "owned", false ),
		 } );
	 }
 }
 const auto r = technology::SelectResearchTech( in, choices );
 return MakeObj( GSE_CALL, {
							   { "selected", VALUE( gse::value::Int, , r.selected ) },
							   { "final_seed", VALUE( gse::value::Int, , static_cast< int64_t >( r.final_seed ) ) },
						   } );
 } )
 }
 ,
	 { "faction_score", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 ai::FactionScoreInput in{};
 in.faction = GetInt( GSE_CALL, o, "faction", in.faction );
 in.faction_difficulty = GetInt( GSE_CALL, o, "faction_difficulty", in.faction_difficulty );
 in.home_pop = GetInt( GSE_CALL, o, "home_pop", in.home_pop );
 in.rival_pop = GetInt( GSE_CALL, o, "rival_pop", in.rival_pop );
 in.commerce = GetInt( GSE_CALL, o, "commerce", in.commerce );
 in.sanctions = GetBool( GSE_CALL, o, "sanctions", in.sanctions );
 in.owned_prefix = GetInt( GSE_CALL, o, "owned_prefix", in.owned_prefix );
 in.thoughts = GetInt( GSE_CALL, o, "thoughts", in.thoughts );
 in.projects = GetInt( GSE_CALL, o, "projects", in.projects );
 in.ascent = GetEnumInt< ai::AscentLocation >( GSE_CALL, o, "ascent", in.ascent );
 in.credits = GetInt( GSE_CALL, o, "credits", in.credits );
 in.marked = GetBool( GSE_CALL, o, "marked", in.marked );
 in.objective = GetEnumInt< ai::ScenarioObjectiveKind >( GSE_CALL, o, "objective", in.objective );
 in.objective_weight = GetInt( GSE_CALL, o, "objective_weight", in.objective_weight );
 in.threshold = GetInt( GSE_CALL, o, "threshold", in.threshold );
 in.relations = GetEnumInt< ai::ScoreRelation >( GSE_CALL, o, "relations", in.relations );
 in.cooperative = GetBool( GSE_CALL, o, "cooperative", in.cooperative );
 in.conquest = GetBool( GSE_CALL, o, "conquest", in.conquest );
 in.ironman = GetBool( GSE_CALL, o, "ironman", in.ironman );
 in.scenario = GetBool( GSE_CALL, o, "scenario", in.scenario );
 in.cheated = GetBool( GSE_CALL, o, "cheated", in.cheated );
 in.turn = GetInt( GSE_CALL, o, "turn", in.turn );
 in.player_flags = GetUInt32( GSE_CALL, o, "player_flags", in.player_flags );
 in.native_life = GetInt( GSE_CALL, o, "native_life", in.native_life );
 const auto r = ai::ComputeFactionScore( in );
 return MakeObj( GSE_CALL, {
							   { "components", MakeObj( GSE_CALL, {
																	  { "population", VALUE( gse::value::Int, , r.components.population ) },
																	  { "projects", VALUE( gse::value::Int, , r.components.projects ) },
																	  { "technology", VALUE( gse::value::Int, , r.components.technology ) },
																	  { "transcendent_thought", VALUE( gse::value::Int, , r.components.transcendent_thought ) },
																	  { "commerce", VALUE( gse::value::Int, , r.components.commerce ) },
																	  { "objectives_or_ascent", VALUE( gse::value::Int, , r.components.objectives_or_ascent ) },
																	  { "victory", VALUE( gse::value::Int, , r.components.victory ) },
																	  { "native_life", VALUE( gse::value::Int, , r.components.native_life ) },
																	  { "reserved", VALUE( gse::value::Int, , r.components.reserved ) },
																  } ) },
							   { "total", VALUE( gse::value::Int, , r.total ) },
							   { "stored_score", VALUE( gse::value::Int, , r.stored_score ) },
							   { "bonus_pool", VALUE( gse::value::Int, , r.bonus_pool ) },
							   { "bonus_population_slots", MakeIntArr( GSE_CALL, r.bonus_population_slots ) },
							   { "selected_base", VALUE( gse::value::Int, , r.selected_base ) },
						   } );
 } )
 }
 ,
	 { "faction_rankings", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 ai::FactionRankingsInput in{};
 in.alive = static_cast< uint8_t >( GetInt( GSE_CALL, o, "alive", 0 ) & 0xFF );
 in.human = static_cast< uint8_t >( GetInt( GSE_CALL, o, "human", 0 ) & 0xFF );
 in.tech_owners = static_cast< uint8_t >( GetInt( GSE_CALL, o, "tech_owners", 0 ) & 0xFF );
 in.objective_only = GetBool( GSE_CALL, o, "objective_only", in.objective_only );
 in.sort = GetBool( GSE_CALL, o, "sort", in.sort );
 in.offense = GetInt( GSE_CALL, o, "offense", in.offense );
 in.turn = GetInt( GSE_CALL, o, "turn", in.turn );
 in.population = GetIntArrayFixed< 7 >( GSE_CALL, o, "population", in.population );
 in.unit_counts = GetIntArrayFixed< 7 >( GSE_CALL, o, "unit_counts", in.unit_counts );
 const auto r = ai::ComputeFactionRankings( in );
 return MakeObj( GSE_CALL, {
							   { "might_slots", MakeIntArr( GSE_CALL, r.might_slots ) },
							   { "history_slots", MakeIntArr( GSE_CALL, r.history_slots ) },
							   { "factions_by_rank", MakeIntArr( GSE_CALL, r.factions_by_rank ) },
							   { "rank_by_faction", MakeIntArr( GSE_CALL, r.rank_by_faction ) },
							   { "first_human", VALUE( gse::value::Int, , r.first_human ) },
							   { "last_human", VALUE( gse::value::Int, , r.last_human ) },
							   { "game_state", VALUE( gse::value::Int, , r.game_state ) },
						   } );
 } )
 }
 ,
	 { "endgame_rating_percent", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 EndgameRatingInput in{};
 in.faction_id = GetInt( GSE_CALL, o, "faction_id", in.faction_id );
 in.difficulty = GetInt( GSE_CALL, o, "difficulty", in.difficulty );
 in.intense_rivalry = GetBool( GSE_CALL, o, "intense_rivalry", in.intense_rivalry );
 in.score_points = GetInt( GSE_CALL, o, "score_points", in.score_points );
 return VALUE( gse::value::Int, , EvaluateEndgameRatingPercent( in ) );
 } )
 }
 ,
	 { "scenario_objective_count", NATIVE_CALL(){ const auto& o = ExpectOptionsArg( GSE_CALL, arguments );
 ScenarioObjectiveCountInput in{};
 in.faction_id = GetInt( GSE_CALL, o, "faction_id", in.faction_id );
 in.alive = GetBool( GSE_CALL, o, "alive", in.alive );
 in.energy_credits = GetInt( GSE_CALL, o, "energy_credits", in.energy_credits );
 in.all_bases = GetBool( GSE_CALL, o, "all_bases", in.all_bases );
 in.count_population = GetBool( GSE_CALL, o, "count_population", in.count_population );
 in.count_credits = GetBool( GSE_CALL, o, "count_credits", in.count_credits );
 std::vector< ScenarioObjectiveBase > bases;
 if ( const auto* barr = GetArr( GSE_CALL, o, "bases" ) ) {
	 for ( auto* elem : *barr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "bases elements must be Object" );
		 const auto& bo = static_cast< const gse::value::Object* >( d )->value;
		 bases.push_back( ScenarioObjectiveBase{
			 .owner = GetInt( GSE_CALL, bo, "owner", 0 ),
			 .population = GetInt( GSE_CALL, bo, "population", 1 ),
			 .objective = GetBool( GSE_CALL, bo, "objective", false ),
		 } );
	 }
 }
 std::vector< ScenarioObjectiveVehicle > vehs;
 if ( const auto* varr = GetArr( GSE_CALL, o, "vehicles" ) ) {
	 for ( auto* elem : *varr ) {
		 const auto* d = elem->Deref();
		 if ( d->type != gse::VT_OBJECT ) GSE_ERROR( gse::EC.INVALID_CALL, "vehicles elements must be Object" );
		 const auto& vo = static_cast< const gse::value::Object* >( d )->value;
		 vehs.push_back( ScenarioObjectiveVehicle{
			 .owner = GetInt( GSE_CALL, vo, "owner", 0 ),
			 .objective = GetBool( GSE_CALL, vo, "objective", false ),
		 } );
	 }
 }
 return VALUE( gse::value::Int, , EvaluateScenarioObjectiveCount( in, bases, vehs ) );
 } )
 }
 ,
 }
 ;
 return MakeObj( GSE_CALL, api );
 }

 }// namespace

 gse::Value* BuildTracedRulesObject( GSE_CALLABLE ) {
	 gse::GSE* const gse = ctx ? ctx->GetGSE() : nullptr;
	 // Construct the shared TracedRules namespace inside a dedicated empty
	 // GlobalContext so caching it on GSE never retains any caller script,
	 // test stage, or Game::Wrap context across GC cycles.
	 gse::context::Context* owner_ctx = ctx;
	 if ( gse ) {
		 owner_ctx = new gse::context::GlobalContext( gse, "" );
	 }
	 Props root = {
		 { "combat", BuildCombatBindings( gc_space, owner_ctx, si, ep ) },
		 { "economy", BuildEconomyBindings( gc_space, owner_ctx, si, ep ) },
		 { "world", BuildWorldBindings( gc_space, owner_ctx, si, ep ) },
		 { "diplomacy", BuildDiplomacyBindings( gc_space, owner_ctx, si, ep ) },
	 };
	 return MakeObj( gc_space, owner_ctx, si, ep, root );
 }

 gse::Value* WrapTracedRules( GSE_CALLABLE ) {
	 gse::GSE* const gse = ctx ? ctx->GetGSE() : nullptr;
	 if ( gse ) {
		 if ( !gse->HasLazyGlobal( "TracedRules" ) ) {
			 gse->RegisterLazyGlobal( "TracedRules", []( gc::Space* const gs, gse::context::Context* c, const gse::si_t& loc, gse::ExecutionPointer& e ) {
				 return BuildTracedRulesObject( gs, c, loc, e );
			 } );
		 }
		 return gse->ResolveLazyGlobal( "TracedRules", ctx, si, ep );
	 }
	 return BuildTracedRulesObject( GSE_CALL );
 }

 void AddTracedRulesToContext(
	 gc::Space* const gc_space,
	 gse::context::Context* ctx,
	 gse::ExecutionPointer& ep ) {
	 (void)gc_space;
	 (void)ep;
	 gse::GSE* const gse = ctx ? ctx->GetGSE() : nullptr;
	 if ( gse && !gse->HasLazyGlobal( "TracedRules" ) ) {
		 gse->RegisterLazyGlobal( "TracedRules", []( gc::Space* const gs, gse::context::Context* c, const gse::si_t& loc, gse::ExecutionPointer& e ) {
			 return BuildTracedRulesObject( gs, c, loc, e );
		 } );
	 }
 }

 void TracedRulesBindings::AddToContext(
	 gc::Space* const gc_space,
	 gse::context::Context* ctx,
	 gse::ExecutionPointer& ep ) {
	 AddTracedRulesToContext( gc_space, ctx, ep );
 }

 }// namespace game::backend::rules
