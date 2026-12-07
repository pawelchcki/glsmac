#pragma once

#include "game/backend/base/ProductionCost.h"

#include <algorithm>
#include <span>
#include <string>
#include <vector>

namespace game::backend::base {

enum class UpkeepBonusKind : int {
	StartingFacility = 0,
	FreeFacility = 1,
};

enum class UpkeepProjectSite : int {
	Absent = 0,
	Ours = 1,
	Foreign = 2,
};

struct UpkeepFacilitySpec {
	int id = 1;
	int upkeep = 0;
	int cost_rows = 1;
};

struct UpkeepBonusRule {
	UpkeepBonusKind kind = UpkeepBonusKind::StartingFacility;
	int facility = 0;
};

struct FacilityUpkeepInput {
	int owner = 1;
	int base_id = 0;
	std::span< const UpkeepFacilitySpec > facilities = {};
	std::span< const UpkeepBonusRule > bonuses = {};
	bool has_prerequisite = false;
	int best_reactor = 1;
	int difficulty = 3;
	UpkeepProjectSite project = UpkeepProjectSite::Absent;
	bool carry = false;
	int credits = 0;
	int current_item = 0;
	int industry = 0;
	int initial_maintenance_total = 7;
};

struct FacilityUpkeepResult {
	std::vector< int > facility_quotes = {};
	int credits = 0;
	int maintenance_total = 0;
	bool carry = false;
	std::vector< int > installed = {};
	std::string checkpoint = "return";
};

inline int ComputeFacilityMaintenanceQuote(
	const UpkeepFacilitySpec& facility,
	const std::span< const UpkeepBonusRule > bonuses,
	const bool has_prerequisite,
	const int best_reactor,
	const int difficulty ) {
	constexpr int kFacilityCommandCenter = 27;

	for ( const auto& bonus : bonuses ) {
		if ( bonus.facility != facility.id ) {
			continue;
		}
		if ( bonus.kind == UpkeepBonusKind::StartingFacility ) {
			return 0;
		}
		if ( bonus.kind == UpkeepBonusKind::FreeFacility && has_prerequisite ) {
			return 0;
		}
	}

	if ( facility.id == kFacilityCommandCenter ) {
		return std::min( best_reactor, ( difficulty + 1 ) / 2 );
	}
	return facility.upkeep;
}

inline FacilityUpkeepResult EvaluateFacilityUpkeep( const FacilityUpkeepInput& input ) {
	FacilityUpkeepResult result;
	result.credits = input.credits;
	result.maintenance_total = input.initial_maintenance_total;
	result.carry = input.carry;
	result.checkpoint = "return";

	result.facility_quotes.reserve( input.facilities.size() );
	result.installed.reserve( input.facilities.size() );
	for ( const auto& fac : input.facilities ) {
		result.facility_quotes.push_back( ComputeFacilityMaintenanceQuote(
			fac, input.bonuses, input.has_prerequisite, input.best_reactor, input.difficulty ) );
		result.installed.push_back( fac.id );
	}

	const bool has_self_aware_colony = input.project == UpkeepProjectSite::Ours;
	const int mineral_factor = HumanMineralFactor( 2, 10, input.industry );

	for ( size_t i = 0; i < input.facilities.size(); ++i ) {
		const int quote = result.facility_quotes[ i ];
		if ( quote == 0 ) {
			continue;
		}

		int charge = quote;
		if ( has_self_aware_colony ) {
			const int total = quote + ( result.carry ? 1 : 0 );
			charge = total / 2;
			result.carry = ( total % 2 ) != 0;
		}

		result.maintenance_total += charge;
		result.credits -= charge;

		if ( result.credits < 0 ) {
			result.credits = 0;
			const auto& fac = input.facilities[ i ];
			if ( input.difficulty >= 2 && input.current_item != -fac.id ) {
				result.installed.erase(
					std::remove( result.installed.begin(), result.installed.end(), fac.id ),
					result.installed.end() );
				result.credits += fac.cost_rows * mineral_factor;
				result.checkpoint = "refunded";
				break;
			}
		}
	}

	return result;
}

// --- Ordinary facility availability query ---

enum class FacilityPrereqStatus : int {
	None = 0,
	Known = 1,
	Unowned = 2,
	Disabled = 3,
};

enum class FacilitySiteKind : int {
	Inland = 0,
	Coast = 1,
	Ocean = 2,
	Lake = 3,
};

enum class FacilityProjectGrant : int {
	None = 0,
	HumanGenome = 1,
	CommandNexus = 2,
	CitizensDefenseForce = 3,
	VirtualWorld = 4,
	PlanetaryTransitSystem = 5,
	TelepathicMatrix = 6,
	MaritimeControlCenter = 7,
	PlanetaryEnergyGrid = 8,
	CyborgFactory = 9,
	SpaceElevator = 10,
	SingularityInductor = 11,
	CloudbaseAcademy = 12,
};

enum class FacilityProjectHost : int {
	Absent = 0,
	Own = 1,
	Rival = 2,
};

struct FacilityAvailabilityInput {
	int facility = 1;
	FacilityPrereqStatus prerequisite = FacilityPrereqStatus::None;
	std::span< const int > installed = {};
	std::span< const int > queue = {};
	int queue_count = 0;
	FacilitySiteKind site = FacilitySiteKind::Inland;
	bool expansion = true;
	bool alien = false;
	FacilityProjectGrant project = FacilityProjectGrant::None;
	FacilityProjectHost host = FacilityProjectHost::Absent;
};

struct FacilityAvailabilityResult {
	bool available = false;
	std::string checkpoint = "base_rules_return";
};

inline FacilityAvailabilityResult EvaluateFacilityAvailability(
	const FacilityAvailabilityInput& input ) {
	FacilityAvailabilityResult result;
	if ( input.prerequisite == FacilityPrereqStatus::Unowned
		 || input.prerequisite == FacilityPrereqStatus::Disabled ) {
		result.available = false;
		result.checkpoint = "prerequisite_return";
		return result;
	}

	result.checkpoint = "base_rules_return";
	const FacilityProjectGrant own_project =
		input.host == FacilityProjectHost::Own ? input.project : FacilityProjectGrant::None;

	const int visible_queue = std::clamp(
		input.queue_count, 0, static_cast< int >( input.queue.size() ) );

	const auto has_effective = [ & ]( const int fid ) -> bool {
		for ( const int inst : input.installed ) {
			if ( inst == fid ) {
				return true;
			}
		}
		for ( int idx = 0; idx < visible_queue; ++idx ) {
			if ( input.queue[ static_cast< size_t >( idx ) ] == fid ) {
				return true;
			}
		}
		switch ( fid ) {
			case 4:
				return own_project == FacilityProjectGrant::CitizensDefenseForce;
			case 7:
				return own_project == FacilityProjectGrant::PlanetaryEnergyGrid;
			case 11:
				return own_project == FacilityProjectGrant::VirtualWorld;
			case 21:
				return own_project == FacilityProjectGrant::SingularityInductor;
			case 27:
				return own_project == FacilityProjectGrant::CommandNexus;
			case 28:
				return own_project == FacilityProjectGrant::MaritimeControlCenter;
			case 29:
				return own_project == FacilityProjectGrant::CloudbaseAcademy;
			case 30:
				return own_project == FacilityProjectGrant::CyborgFactory;
			default:
				return false;
		}
	};

	const int fid = input.facility;
	if ( has_effective( fid ) ) {
		result.available = false;
		return result;
	}
	if ( fid >= 34 && !input.expansion ) {
		result.available = false;
		return result;
	}
	if ( fid == 40 && !input.alien ) {
		result.available = false;
		return result;
	}
	if ( ( fid == 28 || fid == 36 || fid == 37 || fid == 38 )
		 && input.site != FacilitySiteKind::Coast
		 && input.site != FacilitySiteKind::Ocean ) {
		result.available = false;
		return result;
	}

	switch ( fid ) {
		case 3:
			result.available = !has_effective( 26 );
			return result;
		case 5:
			result.available = has_effective( 4 );
			return result;
		case 11:
			result.available = has_effective( 6 );
			return result;
		case 14:
			result.available = has_effective( 13 );
			return result;
		case 16:
			result.available = has_effective( 15 );
			return result;
		case 18:
			result.available = has_effective( 17 );
			return result;
		case 20:
			result.available = has_effective( 19 ) || has_effective( 22 );
			return result;
		case 21:
			result.available = has_effective( 19 );
			return result;
		case 23:
			result.available = !has_effective( 12 );
			return result;
		case 25:
			result.available = has_effective( 24 );
			return result;
		case 32:
			result.available = has_effective( 31 );
			return result;
		case 41:
			result.available =
				has_effective( 29 ) || own_project == FacilityProjectGrant::SpaceElevator;
			return result;
		default:
			result.available = true;
			return result;
	}
}

}// namespace game::backend::base
