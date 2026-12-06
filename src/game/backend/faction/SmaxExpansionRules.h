#pragma once

#include "game/backend/base/GarrisonPsychRules.h"

#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <optional>
#include <span>
#include <vector>

namespace game::backend::faction {

// ============================================================================
// 1. Progenitor Subspace Generator census & Planetary Council convening
//    (`smax.progenitor_generators_and_council.v1`)
// ============================================================================

struct GeneratorBaseRecord {
	int owner = 1;             // 1..7
	int population = 1;        // 1..127
	uint32_t facility_bits = 0;// bit 0: fac 39, bit 1: fac 40 (Subspace Generator), bit 2: fac 41
};

struct GeneratorCensusInput {
	uint8_t alien_mask = 0;     // bits 1..7
	int minimum_population = 10;// 1..999
	std::span< const GeneratorBaseRecord > bases = {};
};

struct FactionGeneratorCensus {
	int faction = 1;
	int active = 0;
	int active_without_counter = 0;
	int undersized = 0;
};

inline std::array< FactionGeneratorCensus, 7 > EvaluateProgenitorGenerators(
	const GeneratorCensusInput& input ) {
	constexpr uint32_t kSubspaceGeneratorBit = 1u << 1;
	std::array< FactionGeneratorCensus, 7 > out{};
	for ( int f = 1; f <= 7; ++f ) {
		auto& row = out[ static_cast< size_t >( f - 1 ) ];
		row.faction = f;
		if ( ( input.alien_mask & ( 1u << f ) ) == 0u ) {
			row.active = 0;
			row.active_without_counter = 0;
			row.undersized = 0;
			continue;
		}
		int active = 0;
		int undersized = 0;
		for ( const auto& base : input.bases ) {
			if ( base.owner != f || ( base.facility_bits & kSubspaceGeneratorBit ) == 0u ) {
				continue;
			}
			if ( base.population >= input.minimum_population ) {
				++active;
			}
			else {
				++undersized;
			}
		}
		row.active = active;
		row.active_without_counter = active;
		row.undersized = undersized;
	}
	return out;
}

struct CouncilConveneInput {
	uint8_t alien_mask = 0;
	uint8_t living_mask = 0;
	uint8_t human_mask = 0;
	int current_player = 1;// 1..7
	int guild_owner = 0;   // 0 (absent) or 1..7
	std::array< uint8_t, 7 > commlink_masks = {};
	std::array< uint8_t, 7 > alternate_contact_masks = {};
	int sunspot_turns = 0;
	bool disable_council = false;
	bool editor = false;
	bool omniscient = false;
	bool pbem = false;
	bool session_pending = false;
	bool multiplayer = false;
};

struct FactionConvenePermission {
	int faction = 1;
	bool can_convene = false;
};

inline std::array< FactionConvenePermission, 7 > EvaluateCouncilConvene(
	const CouncilConveneInput& input ) {
	std::array< FactionConvenePermission, 7 > out{};
	for ( int f = 1; f <= 7; ++f ) {
		auto& row = out[ static_cast< size_t >( f - 1 ) ];
		row.faction = f;
		const uint8_t fbit = static_cast< uint8_t >( 1u << f );
		if ( ( input.disable_council && !( input.editor && input.omniscient ) ) || input.sunspot_turns > 0 || ( input.alien_mask & fbit ) != 0u || ( input.pbem && input.session_pending ) ) {
			row.can_convene = false;
			continue;
		}
		const bool bypass_contacts =
			( input.guild_owner == f ) || ( f == input.current_player && ( input.human_mask & fbit ) != 0u && input.omniscient );
		if ( bypass_contacts ) {
			row.can_convene = true;
			continue;
		}
		const uint8_t contacts = static_cast< uint8_t >(
			input.commlink_masks[ static_cast< size_t >( f - 1 ) ] | input.alternate_contact_masks[ static_cast< size_t >( f - 1 ) ] );
		bool all_contacted = true;
		for ( int other = 1; other <= 7; ++other ) {
			if ( other == f ) {
				continue;
			}
			const uint8_t obit = static_cast< uint8_t >( 1u << other );
			if ( ( input.living_mask & obit ) == 0u || ( input.alien_mask & obit ) != 0u ) {
				continue;
			}
			if ( input.multiplayer && ( input.human_mask & fbit ) != 0u && ( input.human_mask & obit ) != 0u ) {
				continue;
			}
			if ( ( contacts & obit ) == 0u ) {
				all_contacted = false;
				break;
			}
		}
		row.can_convene = all_contacted;
	}
	return out;
}

// ============================================================================
// 2. Manifold Nexus control and faction PLANET/RESEARCH ratings
//    (`smax.manifold_nexus_roster.v1`)
// ============================================================================

enum class NexusLandmarkKind : int {
	None = 0,
	Nexus = 1,
	UnityWreckage = 2,
	FossilRidge = 3,
	NexusAndFossil = 4,
};

struct NexusTileRecord {
	int x = 0;
	int y = 0;
	int owner = -1;        // -1..7
	uint8_t visibility = 0;// bits 1..7
	NexusLandmarkKind landmark = NexusLandmarkKind::None;
	int code = 0;// 0..127; 0 denotes center tile
	bool disabled = false;
};

struct ManifoldNexusInput {
	uint8_t alien_mask = 0;
	std::array< int, 7 > innate_planet = {};
	std::array< int, 7 > innate_research = {};
	std::span< const NexusTileRecord > tiles = {};
};

struct FactionNexusRow {
	int faction = 1;
	bool has_nexus = false;
	int planet = 0;
	int research = 0;
};

inline std::array< FactionNexusRow, 7 > EvaluateManifoldNexusRoster(
	const ManifoldNexusInput& input ) {
	std::array< FactionNexusRow, 7 > out{};
	for ( int f = 1; f <= 7; ++f ) {
		auto& row = out[ static_cast< size_t >( f - 1 ) ];
		row.faction = f;
		const uint8_t fbit = static_cast< uint8_t >( 1u << f );
		bool has_nexus = false;
		for ( const auto& tile : input.tiles ) {
			const bool is_nexus =
				tile.landmark == NexusLandmarkKind::Nexus || tile.landmark == NexusLandmarkKind::NexusAndFossil;
			if ( is_nexus && !tile.disabled && tile.code == 0 && tile.owner == f && ( tile.visibility & fbit ) != 0u ) {
				has_nexus = true;
				break;
			}
		}
		row.has_nexus = has_nexus;
		row.planet = input.innate_planet[ static_cast< size_t >( f - 1 ) ] + ( has_nexus ? 1 : 0 );
		const bool is_alien = ( input.alien_mask & fbit ) != 0u;
		row.research = input.innate_research[ static_cast< size_t >( f - 1 ) ] + ( ( has_nexus && is_alien ) ? 1 : 0 );
	}
	return out;
}

// ============================================================================
// 3. Expansion Faction Rule Effects (`smax.faction_rule_effects.v1`)
//    - Effective prototype abilities (FREEABIL, Progenitor Deep Radar, Nethack Terminus)
//    - Native police (WORMPOLICE) & drone suppression (NODRONE)
//    - Data Angels technology sharing (TECHSHARE)
//    - Cybernetic / Spoils of War conquest tech rewards (TECHSTEAL)
// ============================================================================

enum class AbilityTechGate : int {
	Always = 0,
	Never = 1,
	Known = 2,
	Rival = 3,
	Unowned = 4,
	Disabled = 5,
};

struct FreeAbilityRule {
	int slot = 0;// 0..28
	AbilityTechGate gate = AbilityTechGate::Never;
};

struct PrototypeAbilityQuery {
	int design = 0;// 0..511 (0..63 shared, 64*f..64*f+63 faction f)
	int weapon = 0;// 0..25 (21 = probe module)
	bool alien = false;
	uint32_t installed_mask = 0;
	uint32_t query_mask = 0;
	int nethack_owner = -1;// -1 absent, or 0..7
	std::span< const FreeAbilityRule > free_rules = {};
};

inline bool EvaluatePrototypeHasAbility( const PrototypeAbilityQuery& input ) {
	constexpr int kProbeWeapon = 21;
	constexpr uint32_t kDeepRadarBit = 1u << 1;
	constexpr uint32_t kAlgorithmicEnhancementBit = 1u << 28;

	if ( input.query_mask == 0u ) {
		return false;
	}
	if ( ( input.installed_mask & input.query_mask ) != 0u ) {
		return true;
	}
	const int owner = input.design / 64;
	if ( owner > 0 ) {
		if ( input.alien && input.query_mask == kDeepRadarBit ) {
			return true;
		}
		if ( input.weapon == kProbeWeapon && input.nethack_owner == owner && input.query_mask == kAlgorithmicEnhancementBit ) {
			return true;
		}
		for ( const auto& rule : input.free_rules ) {
			if ( rule.slot >= 0 && rule.slot <= 28 && ( rule.gate == AbilityTechGate::Always || rule.gate == AbilityTechGate::Known ) && ( input.query_mask & ( 1u << rule.slot ) ) != 0u ) {
				return true;
			}
		}
	}
	return false;
}

enum class SmaxGarrisonUnitKind : int {
	Scout = 0,
	PoliceInfantry = 1,
	MindWorms = 2,
	SporeLauncher = 3,
	Isle = 4,
	Locusts = 5,
	SeaPsiDefender = 6,
	AirPsiDefender = 7,
};

struct SmaxFactionPsychInput {
	int faction = 1;
	int population = 1;
	int difficulty = 0;
	int police = 0;
	int psych = 0;
	int nodrone = 0;
	bool wormpolice = false;
	bool brood_pit = false;
	std::span< const SmaxGarrisonUnitKind > garrison = {};
};

struct SmaxFactionPsychResult {
	std::array< base::CitizenMood, 5 > psych_rows = {};
	base::CitizenMood final_mood = {};
};

inline SmaxFactionPsychResult EvaluateSmaxFactionPsych( const SmaxFactionPsychInput& input ) {
	SmaxFactionPsychResult result{};
	const int pop = input.population;
	const int effective_police = input.police + ( input.brood_pit ? 2 : 0 );

	base::CitizenMood mood{};
	mood.drones = std::max( 0, pop - ( 6 - input.difficulty ) );
	if ( input.nodrone > 0 ) {
		mood.drones = std::max( 0, mood.drones - input.nodrone );
	}
	result.psych_rows[ 0 ] = mood;

	mood.talents = std::min( pop, mood.talents + input.psych / 2 );
	base::detail::NormalizeCitizenMood( pop, mood );
	result.psych_rows[ 1 ] = mood;

	result.psych_rows[ 2 ] = mood;

	if ( effective_police >= -1 ) {
		const int max_police_units = ( effective_police <= 0 ) ? 1 : ( effective_police == 1 ? 2 : 3 );
		const int drones_per_unit = ( effective_police >= 3 ) ? 2 : 1;
		int eligible_units = 0;
		int bonus_units = 0;
		for ( const auto unit : input.garrison ) {
			if ( unit == SmaxGarrisonUnitKind::Isle || unit == SmaxGarrisonUnitKind::Locusts ) {
				continue;
			}
			++eligible_units;
			if ( unit == SmaxGarrisonUnitKind::PoliceInfantry ) {
				++bonus_units;
			}
			else if ( input.wormpolice && ( unit == SmaxGarrisonUnitKind::MindWorms || unit == SmaxGarrisonUnitKind::SporeLauncher ) ) {
				++bonus_units;
			}
		}
		const int used = std::min( max_police_units, eligible_units );
		const int bonus = std::min( max_police_units, bonus_units );
		mood.drones = std::max( 0, mood.drones - ( used * drones_per_unit + bonus ) );
		base::detail::NormalizeCitizenMood( pop, mood );
	}
	result.psych_rows[ 3 ] = mood;
	result.psych_rows[ 4 ] = mood;
	result.final_mood = mood;
	return result;
}

struct TechShareInput {
	int source = 1;
	int recipient = 1;
	int tech = 0;
	int threshold = 0;
	uint8_t owners = 0;
	uint8_t pacts = 0;
	uint8_t infiltrated = 0;
	uint8_t aliens = 0;
	int governor = -1;
	int guild_owner = -1;
	bool techshare = false;
	bool expansion = true;
};

struct TechShareCall {
	int recipient = 0;
	int tech = 0;
	int source = -2;
	int sharing_flag = 1;
};

struct TechShareResult {
	std::optional< int > counted_owners;
	std::optional< TechShareCall > share_call;
};

inline TechShareResult EvaluateTechShare( const TechShareInput& input ) {
	TechShareResult result{};
	const uint8_t rec_bit = static_cast< uint8_t >( 1u << input.recipient );
	if ( input.threshold <= 0 || ( input.owners & rec_bit ) != 0u ) {
		return result;
	}
	const bool require_intel = input.expansion && input.techshare;
	int counted = 0;
	for ( int owner = 1; owner <= 7; ++owner ) {
		if ( owner == input.recipient ) {
			continue;
		}
		const uint8_t obit = static_cast< uint8_t >( 1u << owner );
		if ( ( input.owners & obit ) == 0u ) {
			continue;
		}
		const bool visible =
			!require_intel || ( input.pacts & obit ) != 0u || ( input.infiltrated & obit ) != 0u || ( input.guild_owner == input.recipient ) || ( input.governor == input.recipient && ( input.aliens & obit ) == 0u );
		if ( visible ) {
			++counted;
		}
	}
	result.counted_owners = counted;
	if ( counted >= input.threshold ) {
		result.share_call = TechShareCall{
			.recipient = input.recipient,
			.tech = input.tech,
			.source = -2,
			.sharing_flag = 1,
		};
	}
	return result;
}

struct TechConquestInput {
	int captor = 1;
	int victim = 2;
	int population = 1;
	int tech_ranking = 0;
	int research = 0;
	uint8_t victim_techs = 0;
	uint8_t captor_techs = 0;
	bool techsteal = false;
	bool spoils = false;
};

struct TechStealCall {
	int captor = 1;
	int victim = 2;
	int mode = 1;
};

struct TechConquestResult {
	int research = 0;
	std::optional< TechStealCall > steal_call;
};

inline TechConquestResult EvaluateTechConquest( const TechConquestInput& input ) {
	TechConquestResult result{};
	result.research = input.research;
	if ( input.techsteal || input.spoils ) {
		result.steal_call = TechStealCall{
			.captor = input.captor,
			.victim = input.victim,
			.mode = 1,
		};
		return result;
	}
	const uint8_t missing_mask = static_cast< uint8_t >( input.victim_techs & static_cast< uint8_t >( ~input.captor_techs ) );
	const int diff_count = std::popcount( missing_mask );
	const int64_t bonus =
		( static_cast< int64_t >( diff_count ) * ( input.population + 1 ) * ( input.tech_ranking + 3 ) ) / 8;
	result.research = input.research + static_cast< int >( bonus );
	return result;
}

}// namespace game::backend::faction
