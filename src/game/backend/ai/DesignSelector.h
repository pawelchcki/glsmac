#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <span>

namespace game {
namespace backend {
namespace ai {

inline constexpr int kDesignTechCount = 89;
inline constexpr int kDesignRepeatableTech = 88;
inline constexpr int kDesignWeaponSlots = 26;
inline constexpr int kDesignArmorSlots = 14;
inline constexpr int kDesignArmorClassicSlots = 10;
inline constexpr int kDesignChassisSlots = 9;
inline constexpr int kDesignReactorSlots = 4;

using KnownTechSet = std::array< bool, kDesignTechCount >;

inline bool HasDesignTech( int tech_id, const KnownTechSet& known ) {
	if ( tech_id == -1 ) {
		return true;
	}
	if ( tech_id < 0 || tech_id >= kDesignRepeatableTech ) {
		return false;
	}
	return known[ static_cast< size_t >( tech_id ) ];
}

struct WeaponComponent {
	int slot = 0;
	int tech = -2;
	int offense = 0;
	int mode = 0;
	int cost = 0;
	bool present = false;
};

struct ArmorComponent {
	int slot = 0;
	int tech = -2;
	int defense = 0;
	int cost = 0;
	bool present = false;
};

struct ChassisComponent {
	int slot = 0;
	int tech = -2;
	int triad = 0;
	int speed = 0;
	int range = 0;
	bool missile = false;
	bool present = false;
};

struct ReactorComponent {
	int slot = 0;
	int tech = -2;
	bool present = false;
};

inline int SelectWeaponForBudget(
	std::span< const WeaponComponent > components,
	const KnownTechSet& known,
	int budget,
	bool restrict_modes ) {
	std::array< WeaponComponent, kDesignWeaponSlots > table = {};
	for ( const auto& comp : components ) {
		if ( comp.slot >= 0 && comp.slot < kDesignWeaponSlots ) {
			table[ static_cast< size_t >( comp.slot ) ] = comp;
			table[ static_cast< size_t >( comp.slot ) ].present = true;
		}
	}

	int best_slot = 0;
	int best_offense = 0;
	const int max_mode = restrict_modes ? 1 : 2;

	for ( int slot = 0; slot < kDesignWeaponSlots; ++slot ) {
		const auto& comp = table[ static_cast< size_t >( slot ) ];
		if ( !comp.present || !HasDesignTech( comp.tech, known ) ) {
			continue;
		}
		if ( budget < 0 ) {
			if ( comp.mode == -budget ) {
				return slot;
			}
			continue;
		}
		if ( slot == 23 ) {
			continue;
		}
		if ( comp.mode > max_mode ) {
			continue;
		}
		if ( comp.offense >= 99 ) {
			continue;
		}
		if ( budget > 0 && comp.cost > budget ) {
			continue;
		}
		if ( comp.offense >= best_offense ) {
			best_offense = comp.offense;
			best_slot = slot;
		}
	}
	return best_slot;
}

inline int SelectArmorForBudget(
	std::span< const ArmorComponent > components,
	const KnownTechSet& known,
	int budget,
	bool expansion ) {
	std::array< ArmorComponent, kDesignArmorSlots > table = {};
	for ( const auto& comp : components ) {
		if ( comp.slot >= 0 && comp.slot < kDesignArmorSlots ) {
			table[ static_cast< size_t >( comp.slot ) ] = comp;
			table[ static_cast< size_t >( comp.slot ) ].present = true;
		}
	}

	int best_slot = 0;
	int best_defense = 0;

	for ( int slot = 0; slot < kDesignArmorSlots; ++slot ) {
		if ( !expansion && slot >= kDesignArmorClassicSlots && best_defense > 0 ) {
			break;
		}
		const auto& comp = table[ static_cast< size_t >( slot ) ];
		if ( !comp.present || !HasDesignTech( comp.tech, known ) ) {
			continue;
		}
		if ( comp.cost > budget ) {
			continue;
		}
		if ( comp.defense >= best_defense ) {
			best_defense = comp.defense;
			best_slot = slot;
		}
	}
	return best_slot;
}

inline int PickDesignChassis(
	std::span< const ChassisComponent > components,
	const KnownTechSet& known,
	int triad,
	int speed_request ) {
	std::array< ChassisComponent, kDesignChassisSlots > table = {};
	for ( const auto& comp : components ) {
		if ( comp.slot >= 0 && comp.slot < kDesignChassisSlots ) {
			table[ static_cast< size_t >( comp.slot ) ] = comp;
			table[ static_cast< size_t >( comp.slot ) ].present = true;
		}
	}

	int best_slot = -1;
	int best_speed = speed_request > 0 ? 9999 : -1;

	for ( int slot = 0; slot < kDesignChassisSlots; ++slot ) {
		const auto& comp = table[ static_cast< size_t >( slot ) ];
		if ( !comp.present || !HasDesignTech( comp.tech, known ) ) {
			continue;
		}
		if ( triad >= 0 && comp.triad != triad ) {
			continue;
		}
		if ( speed_request == -1 ) {
			if ( triad == 2 && !comp.missile ) {
				continue;
			}
		}
		else {
			if ( comp.missile ) {
				continue;
			}
		}
		if ( speed_request == -2 && triad == 2 && comp.range != 1 ) {
			continue;
		}

		if ( speed_request > 0 ) {
			if ( comp.speed >= speed_request && comp.speed < best_speed ) {
				best_speed = comp.speed;
				best_slot = slot;
			}
		}
		else {
			if ( comp.speed > best_speed ) {
				best_speed = comp.speed;
				best_slot = slot;
			}
		}
	}
	return best_slot;
}

inline int SelectBestReactorLevel(
	std::span< const ReactorComponent > components,
	const KnownTechSet& known ) {
	int best_level = 1;
	for ( const auto& comp : components ) {
		if ( comp.slot >= 0 && comp.slot < kDesignReactorSlots && HasDesignTech( comp.tech, known ) ) {
			best_level = std::max( best_level, comp.slot + 1 );
		}
	}
	return best_level;
}

}
}
}// namespace game::backend::ai
