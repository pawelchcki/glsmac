#pragma once

#include <algorithm>
#include <cstdint>

namespace game {
namespace backend {
namespace unit {

enum class RepairUnitKind {
	Land,
	Sea,
	Air,
	Colony,
	Worms,
	Isle,
	Locusts,
	Ogre1,
	Ogre2,
	Ogre3,
};

enum class RepairSiteKind {
	Open,
	Fungus,
	DeepFungus,
	Bunker,
	Airbase,
	Monolith,
	Base,
	RiotingBase,
};

enum class RepairFacilityKind {
	None,
	CommandCenter,
	NavalYard,
	AerospaceComplex,
	BioenhancementCenter,
	BiologyLab,
	BroodPit,
	CentauriPreserve,
	TempleOfPlanet,
};

enum class RepairProjectKind {
	None,
	CloudbaseAcademy,
	CommandNexus,
	CyborgFactory,
	MaritimeControlCenter,
	NanoFactory,
	PholusMutagen,
	VoiceOfPlanet,
	XenoempathyDome,
};

enum class ProjectHostKind {
	Absent,
	Own,
	Rival,
};

enum class MonolithCheckpoint {
	EncounterExit,
	BeforeUnitSkip,
	BeforeUpgrade,
};

struct UnitRepairSnapshot {
	int damage = 0;
	int flags = 0;
	int iterations = 0;
	int moves_spent = 0;
	int order = 0;
	int owner = 1;
	int state = 0;
};

constexpr int RepairUnitTriad( RepairUnitKind kind ) {
	switch ( kind ) {
		case RepairUnitKind::Sea:
		case RepairUnitKind::Isle:
			return 1;
		case RepairUnitKind::Air:
		case RepairUnitKind::Locusts:
			return 2;
		default:
			return 0;
	}
}

constexpr bool IsNativeRepairUnit( RepairUnitKind kind ) {
	return kind == RepairUnitKind::Worms || kind == RepairUnitKind::Isle || kind == RepairUnitKind::Locusts;
}

constexpr bool IsBattleOgreUnit( RepairUnitKind kind ) {
	return kind == RepairUnitKind::Ogre1 || kind == RepairUnitKind::Ogre2 || kind == RepairUnitKind::Ogre3;
}

constexpr UnitRepairSnapshot DefaultControlRivalSnapshot() {
	return UnitRepairSnapshot{
		.damage = 7,
		.flags = 4096,
		.iterations = 2,
		.moves_spent = 3,
		.order = 1,
		.owner = 2,
		.state = 4,
	};
}

struct RepairPhaseInput {
	RepairUnitKind unit = RepairUnitKind::Land;
	int reactor = 1;
	int damage = 0;
	bool sentry = false;
	RepairSiteKind site = RepairSiteKind::Open;
	bool friendly = false;
	RepairFacilityKind facility = RepairFacilityKind::None;
	RepairProjectKind project = RepairProjectKind::None;
	ProjectHostKind host = ProjectHostKind::Absent;
	bool moved = false;
};

struct RepairPhaseResult {
	int odp_deployed = 0;
	UnitRepairSnapshot unit;
	UnitRepairSnapshot rival;
};

inline RepairPhaseResult EvaluateRepairPhase( const RepairPhaseInput& input ) {
	RepairPhaseResult out;
	out.odp_deployed = 0;
	out.rival = DefaultControlRivalSnapshot();

	const int triad = RepairUnitTriad( input.unit );
	const bool is_native = IsNativeRepairUnit( input.unit );
	const bool is_ogre = IsBattleOgreUnit( input.unit );
	const bool own_project = ( input.host == ProjectHostKind::Own );

	int damage = input.damage;
	int order = input.sentry ? 1 : 0;
	const int state = input.moved ? 4 : 0;

	if ( !input.moved && !is_ogre && damage > 0 ) {
		bool full_heal = false;
		if ( own_project && input.project == RepairProjectKind::NanoFactory ) {
			full_heal = true;
		}
		else if ( input.site == RepairSiteKind::Base ) {
			if ( is_native ) {
				if ( input.facility == RepairFacilityKind::BioenhancementCenter || input.facility == RepairFacilityKind::BiologyLab || input.facility == RepairFacilityKind::CentauriPreserve || input.facility == RepairFacilityKind::TempleOfPlanet ) {
					full_heal = true;
				}
				if ( own_project && ( input.project == RepairProjectKind::CyborgFactory || input.project == RepairProjectKind::PholusMutagen || input.project == RepairProjectKind::VoiceOfPlanet || input.project == RepairProjectKind::XenoempathyDome ) ) {
					full_heal = true;
				}
			}
			else {
				if ( triad == 0 && ( input.facility == RepairFacilityKind::CommandCenter || ( own_project && input.project == RepairProjectKind::CommandNexus ) ) ) {
					full_heal = true;
				}
				else if ( triad == 1 && ( input.facility == RepairFacilityKind::NavalYard || ( own_project && input.project == RepairProjectKind::MaritimeControlCenter ) ) ) {
					full_heal = true;
				}
				else if ( triad == 2 && ( input.facility == RepairFacilityKind::AerospaceComplex || ( own_project && input.project == RepairProjectKind::CloudbaseAcademy ) ) ) {
					full_heal = true;
				}
			}
		}

		if ( full_heal ) {
			damage = 0;
			if ( input.sentry ) {
				order = 0;
			}
		}
		else {
			int rate = 1;
			if ( input.friendly ) {
				rate += 1;
			}
			if ( input.site == RepairSiteKind::Base ) {
				rate += 1;
			}
			else if ( input.site == RepairSiteKind::Bunker && triad == 0 ) {
				rate += 1;
			}
			else if ( input.site == RepairSiteKind::Airbase && triad == 2 ) {
				rate += 1;
			}
			else if ( input.site == RepairSiteKind::Fungus ) {
				if ( is_native ) {
					rate += 1;
				}
				if ( own_project && input.project == RepairProjectKind::XenoempathyDome ) {
					rate += 1;
				}
			}

			const bool can_full_repair_site =
				( input.site == RepairSiteKind::Base ) || ( input.site == RepairSiteKind::RiotingBase ) || ( input.site == RepairSiteKind::Bunker && triad == 0 ) || ( input.site == RepairSiteKind::Airbase && triad == 2 ) || ( input.site == RepairSiteKind::Fungus && ( is_native || ( own_project && input.project == RepairProjectKind::XenoempathyDome ) ) );
			const int min_damage = can_full_repair_site ? 0 : ( 2 * input.reactor );
			if ( damage > min_damage ) {
				damage = std::max( min_damage, damage - rate * input.reactor );
				if ( damage <= min_damage && input.sentry ) {
					order = 0;
				}
			}
		}
	}

	out.unit = UnitRepairSnapshot{
		.damage = damage,
		.flags = 0,
		.iterations = 0,
		.moves_spent = 0,
		.order = order,
		.owner = 1,
		.state = state,
	};
	return out;
}

struct MonolithEncounterInput {
	RepairUnitKind unit = RepairUnitKind::Land;
	int reactor = 1;
	int damage = 0;
	bool sentry = false;
	bool prior_upgrade = false;
	bool multiplayer_active = false;
};

struct MonolithEncounterResult {
	MonolithCheckpoint checkpoint = MonolithCheckpoint::EncounterExit;
	UnitRepairSnapshot unit;
	UnitRepairSnapshot rival;
};

inline MonolithEncounterResult EvaluateMonolithEncounter( const MonolithEncounterInput& input ) {
	MonolithEncounterResult out;
	out.rival = DefaultControlRivalSnapshot();

	int damage = input.damage;
	int state = input.prior_upgrade ? 256 : 0;
	const int order = input.sentry ? 1 : 0;

	if ( IsBattleOgreUnit( input.unit ) ) {
		out.checkpoint = MonolithCheckpoint::EncounterExit;
	}
	else if ( input.sentry && !input.multiplayer_active ) {
		out.checkpoint = MonolithCheckpoint::EncounterExit;
	}
	else if ( damage > 0 ) {
		damage = 0;
		out.checkpoint = MonolithCheckpoint::BeforeUnitSkip;
	}
	else if ( input.unit == RepairUnitKind::Colony ) {
		state |= 256;
		out.checkpoint = MonolithCheckpoint::EncounterExit;
	}
	else {
		out.checkpoint = MonolithCheckpoint::BeforeUpgrade;
	}

	out.unit = UnitRepairSnapshot{
		.damage = damage,
		.flags = 4096,
		.iterations = 2,
		.moves_spent = 3,
		.order = order,
		.owner = 1,
		.state = state,
	};
	return out;
}

}
}
}// namespace game::backend::unit
