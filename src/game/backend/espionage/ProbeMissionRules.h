#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <span>
#include <string>
#include <vector>

#include "game/backend/ecology/NativeCaptureRules.h"
#include "game/backend/espionage/ProbeMorale.h"
#include "game/backend/map/tile/Geometry.h"

namespace game::backend::espionage {

enum class FieldTargetKind : int {
	Ordinary = 0,
	Air = 1,
	NativeWeapon = 2,
	SporeLauncher = 3,
};

enum class FieldTargetPlan : int {
	Combat = 0,
	Colony = 1,
	Terraform = 2,
};

struct FieldSubversionInput {
	int actor = 1;
	int target = 7;
	int target_credits = 0;
	int actor_credits = 0;
	int target_probe = 0;
	std::optional< std::array< int, 2 > > hq;
	bool flat_map = false;
	bool punishment_sphere = false;
	bool net_hack = false;
	bool hunter_seeker = false;
	bool immune = false;
	bool encrypted = false;
	bool air_superiority = false;
	bool enhanced = false;
	bool stacked = false;
	int prototype_cost = 1;
	FieldTargetKind target_kind = FieldTargetKind::Ordinary;
	FieldTargetPlan plan = FieldTargetPlan::Combat;
	int cost_percent = 100;
	int map_width = 64;
	int target_x = 4;
	int target_y = 2;
	int probe_unit_morale = 4;
};

enum class FieldSubversionOutcomeKind : int {
	Offer = 0,
	Notice = 1,
	ClosedBeforeOffer = 2,
};

struct FieldSubversionResult {
	FieldSubversionOutcomeKind kind = FieldSubversionOutcomeKind::Offer;
	std::string notice;
	int available_credits = 0;
	int quote_credits = 0;
	std::array< std::string, 2 > rate_text{};
	std::vector< std::string > sections;
};

inline FieldSubversionResult EvaluateFieldSubversionOffer( const FieldSubversionInput& input ) {
	FieldSubversionResult result;

	if ( input.stacked || input.hunter_seeker ) {
		result.kind = FieldSubversionOutcomeKind::ClosedBeforeOffer;
		return result;
	}
	if ( input.target_kind == FieldTargetKind::NativeWeapon || input.target_kind == FieldTargetKind::SporeLauncher ) {
		result.kind = FieldSubversionOutcomeKind::Notice;
		result.notice = "ALIENPROBE";
		return result;
	}
	if ( input.target_kind == FieldTargetKind::Air && !input.air_superiority ) {
		result.kind = FieldSubversionOutcomeKind::Notice;
		result.notice = "PROBEABILSUPERIORITY";
		return result;
	}
	if ( input.immune ) {
		result.kind = FieldSubversionOutcomeKind::Notice;
		result.notice = "MINDIMMUNITY2";
		return result;
	}
	if ( input.target_probe >= 3 ) {
		result.kind = FieldSubversionOutcomeKind::Notice;
		result.notice = "IMMUNITY";
		return result;
	}

	int dist = 12;
	if ( input.hq.has_value() ) {
		const int raw = map::tile::GetVectorDistance(
			input.target_x, input.target_y, ( *input.hq )[ 0 ], ( *input.hq )[ 1 ], input.map_width,
			input.flat_map );
		dist = std::max( 1, raw );
	}
	if ( input.punishment_sphere ) {
		dist /= 2;
	}

	int64_t cost = ( static_cast< int64_t >( 800 + input.target_credits ) / ( dist + 2 ) ) * static_cast< int64_t >( input.prototype_cost );
	cost = ( cost * static_cast< int64_t >( input.cost_percent ) ) / 100;

	const int probe_clamped = std::clamp( input.target_probe, -2, 2 );
	if ( probe_clamped == -2 ) {
		cost /= 2;
	}
	else if ( probe_clamped == -1 ) {
		cost -= cost / 4;
	}
	else if ( probe_clamped == 1 ) {
		cost += cost / 2;
	}
	else if ( probe_clamped == 2 ) {
		cost *= 2;
	}

	if ( input.encrypted ) {
		cost *= 2;
	}
	if ( input.net_hack ) {
		cost = ( cost * 3 ) / 4;
	}
	if ( input.plan == FieldTargetPlan::Combat ) {
		cost /= 2;
	}

	result.kind = FieldSubversionOutcomeKind::Offer;
	result.available_credits = input.actor_credits;
	result.quote_credits = static_cast< int >( cost );
	result.sections.push_back( "SUBVERT" );
	if ( input.actor_credits >= result.quote_credits ) {
		result.sections.push_back( "SUBVERTMENU" );
	}

	ProbeMoraleRatesInput rate_input;
	rate_input.actor = input.actor;
	rate_input.target = input.target;
	rate_input.unit_morale = input.probe_unit_morale;
	rate_input.actor_probe = 0;
	rate_input.target_probe = input.target_probe;
	rate_input.telepathic_matrix = TelepathicMatrixHost::Absent;
	rate_input.target_base = TargetBaseProfile::None;
	rate_input.algorithmic_enhancement = input.enhanced;
	rate_input.hunter_seeker = false;

	rate_input.risk = 0;
	result.rate_text[ 0 ] = ComputeProbeMoraleAndRates( rate_input, {} ).rate_text;
	rate_input.risk = 1;
	result.rate_text[ 1 ] = ComputeProbeMoraleAndRates( rate_input, {} ).rate_text;
	return result;
}

struct ProbeTechRow {
	int id = 0;
	uint32_t owners = 0;
	std::array< int, 2 > prerequisites{ -1, -1 };
	bool gene_warfare = false;
};

inline bool IsProbeTechEnabled( const ProbeTechRow& tech ) {
	return tech.prerequisites[ 0 ] == -1 || ( tech.prerequisites[ 0 ] >= 0 && tech.prerequisites[ 1 ] != -2 );
}

struct BaseProbeMenuInput {
	int actor = 1;
	int target = 7;
	bool headquarters = false;
	bool infiltrated = false;
	bool steal_enabled = false;
	bool expansion = false;
	int captive_slot = -1;
	std::vector< ProbeTechRow > technologies;
};

struct BaseProbeMenuResult {
	std::vector< int > action_ids;
	std::vector< std::string > sections;
};

inline BaseProbeMenuResult EvaluateBaseProbeMenu( const BaseProbeMenuInput& input ) {
	BaseProbeMenuResult result;
	result.sections.push_back( "PROBE" );

	if ( !input.infiltrated ) {
		result.action_ids.push_back( 0 );
	}
	if ( input.steal_enabled ) {
		result.action_ids.push_back( 1 );
	}
	result.action_ids.push_back( 2 );
	result.action_ids.push_back( 3 );
	result.action_ids.push_back( 4 );
	result.action_ids.push_back( input.headquarters ? 5 : 6 );

	const uint32_t actor_bit = ( input.actor >= 1 && input.actor <= 7 ) ? ( 1u << input.actor ) : 0u;
	bool has_gene_warfare = false;
	for ( const auto& tech : input.technologies ) {
		if ( tech.id >= 0 && tech.id < 88 && tech.gene_warfare && IsProbeTechEnabled( tech ) && ( tech.owners & actor_bit ) != 0 ) {
			has_gene_warfare = true;
			break;
		}
	}
	if ( has_gene_warfare ) {
		result.action_ids.push_back( 7 );
	}
	if ( input.expansion && input.headquarters && input.captive_slot >= 0 ) {
		result.action_ids.push_back( 8 );
	}
	return result;
}

struct TheftScanInput {
	int actor = 1;
	int target = 7;
	uint32_t rng_seed = 0;
	std::vector< ProbeTechRow > technologies;
};

struct TheftScanResult {
	int candidate_id = 9999;
	int candidates_rejected = 89;
	uint32_t rng_state_after = 0;
};

inline TheftScanResult EvaluateTheftCandidateScan( const TheftScanInput& input ) {
	TheftScanResult result;
	uint32_t state = input.rng_seed;
	const int draw = game::backend::ecology::StepMsvcCrtRand( state );
	result.rng_state_after = state;

	const int stride = draw % 89;
	std::array< std::optional< ProbeTechRow >, 89 > table{};
	for ( const auto& tech : input.technologies ) {
		if ( tech.id >= 0 && tech.id < 89 ) {
			table[ static_cast< size_t >( tech.id ) ] = tech;
		}
	}

	const uint32_t actor_bit = ( input.actor >= 1 && input.actor <= 7 ) ? ( 1u << input.actor ) : 0u;
	const uint32_t target_bit = ( input.target >= 1 && input.target <= 7 ) ? ( 1u << input.target ) : 0u;

	int current = 0;
	for ( int rejected = 0; rejected < 89; ++rejected ) {
		current = ( current + stride ) % 89;
		if ( current >= 88 ) {
			continue;
		}
		const auto& slot = table[ static_cast< size_t >( current ) ];
		if ( slot.has_value() && IsProbeTechEnabled( *slot ) && ( ( slot->owners & target_bit ) != 0 ) && ( ( slot->owners & actor_bit ) == 0 ) ) {
			result.candidate_id = current;
			result.candidates_rejected = rejected;
			return result;
		}
	}

	result.candidate_id = 9999;
	result.candidates_rejected = 89;
	return result;
}

}// namespace game::backend::espionage
