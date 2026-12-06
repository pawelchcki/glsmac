#pragma once

#include <algorithm>
#include <cstdint>

namespace game {
namespace backend {
namespace unit {

constexpr int ChassisTriad( int chassis ) {
	if ( chassis <= 2 ) {
		return 0;
	}
	if ( chassis <= 4 ) {
		return 1;
	}
	return 2;
}

struct SpeedInput {
	int design = 0;
	int faction = 1;
	int chassis = 0;
	int chassis_speed = 1;
	int reactor = 1;
	int damage = 0;
	int morale = 0;
	int road_rate = 3;
	bool has_air_superiority = false;
	bool has_antigrav = false;
	bool has_fuel_nanocells = false;
	bool has_heavy_transport = false;
	bool has_slow = false;
	bool transport_mode = false;
	bool psi_offense = false;
	int cloudbase_owner = -1;// -1 if none
	int maritime_owner = -1; // -1 if none
};

struct SpeedQuote {
	int prototype_subunits = 0;
	int vehicle_subunits = 0;
	int vehicle_without_elite_subunits = 0;
};

inline int PrototypeSpeedPoints( const SpeedInput& input ) {
	if ( input.design == 19 ) {
		return 0;
	}
	const int triad = ChassisTriad( input.chassis );
	int speed = input.chassis_speed;
	if ( triad == 2 ) {
		speed += 2 * input.reactor;
		if ( input.has_fuel_nanocells ) {
			speed += 2;
		}
		if ( input.cloudbase_owner >= 0 && input.cloudbase_owner == ( input.design / 64 ) ) {
			speed += 2;
		}
		if ( input.has_antigrav ) {
			speed += 2 * input.reactor;
		}
		if ( input.has_slow ) {
			speed -= 1;
		}
		if ( input.transport_mode ) {
			speed -= 1;
		}
		if ( input.has_air_superiority ) {
			speed = ( speed * 4 ) / 5;
		}
		if ( input.transport_mode ) {
			speed /= 2;
		}
	}
	else {
		if ( input.has_antigrav ) {
			speed += 1;
		}
		if ( input.has_slow ) {
			speed -= 1;
		}
		if ( triad == 1 && input.transport_mode ) {
			speed -= 1;
		}
	}
	return std::clamp( speed, 1, 99 );
}

inline int VehicleSpeedSubunits( const SpeedInput& input, bool skip_elite ) {
	if ( input.design == 19 ) {
		return 0;
	}
	const int triad = ChassisTriad( input.chassis );
	int speed = PrototypeSpeedPoints( input );
	if ( triad == 1 && input.maritime_owner == input.faction ) {
		speed += 2;
	}
	if ( !skip_elite && input.morale >= 6 && !( input.design < 64 && input.psi_offense ) ) {
		speed += 1;
	}
	if ( input.damage > 0 && triad != 2 ) {
		const int max_hp = 10 * input.reactor;
		const int remaining = max_hp - input.damage;
		// Matches integer ceil-scaled remaining HP speed with floor 2 for sea, 1 for land.
		// Note: when remaining <= 0, numerator may be <= 0, then clamped up to min_speed.
		const int num = remaining * speed + max_hp - 1;
		speed = ( num >= 0 ) ? ( num / max_hp ) : 0;
		const int min_speed = ( triad == 1 ) ? 2 : 1;
		if ( speed < min_speed ) {
			speed = min_speed;
		}
	}
	if ( speed < 1 ) {
		speed = 1;
	}
	return speed * input.road_rate;
}

inline SpeedQuote EvaluateUnitSpeed( const SpeedInput& input ) {
	SpeedQuote out;
	out.prototype_subunits = PrototypeSpeedPoints( input ) * input.road_rate;
	out.vehicle_subunits = VehicleSpeedSubunits( input, false );
	out.vehicle_without_elite_subunits = VehicleSpeedSubunits( input, true );
	return out;
}

struct TransportCapacityInput {
	int chassis = 0;
	int chassis_cargo = 0;
	int reactor = 1;
	bool has_heavy_transport = false;
	bool has_slow = false;
};

inline int DesignTransportCapacity( const TransportCapacityInput& input ) {
	int cap = input.chassis_cargo;
	if ( ChassisTriad( input.chassis ) == 1 ) {
		cap *= input.reactor;
	}
	if ( input.has_slow ) {
		cap /= 2;
	}
	if ( input.has_heavy_transport ) {
		cap = ( cap * 3 + 1 ) / 2;
	}
	return cap;
}

struct VehicleCargoInput {
	int design = 0;
	int stored_capacity = 0;
	int morale = 0;
	bool psi_offense = false;
};

inline int VehicleCargoCapacity( const VehicleCargoInput& input ) {
	if ( input.stored_capacity > 0 && input.design < 64 && ( input.design == 15 || input.psi_offense ) ) {
		return input.morale + 1;
	}
	return input.stored_capacity;
}

struct DropRangeInput {
	int faction = 1;
	int width = 4;
	int height = 2;
	int ordinary_range = 8;
	int orbital_tech = -2;
	std::uint32_t tech_owners = 0;
	int elevator_owner = -1;// -1 if none
};

inline int EvaluateDropRange( const DropRangeInput& input ) {
	const bool has_orbital_tech =
		( input.orbital_tech == -1 ) || ( input.orbital_tech >= 0 && input.orbital_tech < 88 && ( ( input.tech_owners & ( 1u << input.faction ) ) != 0u ) );
	const bool has_elevator = ( input.elevator_owner == input.faction );
	if ( has_orbital_tech || has_elevator ) {
		return std::max( input.width, input.height );
	}
	return input.ordinary_range;
}

enum class AirRefuelSite {
	Open,
	Escort,
	Base,
	Airbase,
	Carrier,
};

enum class FuelUpkeepCheckpoint {
	NextVehicle,
	IncrementedBeforeReturn,
	BeforeVehicleDestruction,
};

enum class FuelArrivalCheckpoint {
	RefuelledBeforeSkip,
	BeforeHomeOrder,
	ContinueOrder,
};

struct AirFuelInput {
	int chassis = 5;
	int range_turns = 2;
	int movement_turns = 0;
	int moves_spent = 0;
	AirRefuelSite site = AirRefuelSite::Open;
	int reactor = 1;
	int damage = 0;
	int chassis_speed = 8;
	int road_rate = 3;
};

struct AirFuelUpkeepResult {
	FuelUpkeepCheckpoint checkpoint = FuelUpkeepCheckpoint::NextVehicle;
	int damage = 0;
	int movement_turns = 0;
	int state_flags = 0;
};

struct AirFuelArrivalResult {
	FuelArrivalCheckpoint checkpoint = FuelArrivalCheckpoint::ContinueOrder;
	int damage = 0;
	int movement_turns = 0;
	int state_flags = 0;
};

struct AirFuelResult {
	AirFuelUpkeepResult turn_upkeep;
	AirFuelArrivalResult order_arrival;
};

inline bool IsRefuelSite( AirRefuelSite site ) {
	return site == AirRefuelSite::Base || site == AirRefuelSite::Airbase || site == AirRefuelSite::Carrier;
}

inline AirFuelResult EvaluateAirFuel( const AirFuelInput& input ) {
	AirFuelResult out;
	const bool refuel = IsRefuelSite( input.site );
	const int max_speed_sub = ( input.chassis_speed + 2 * input.reactor ) * input.road_rate;
	const int max_hp = 10 * input.reactor;

	// 1. turn_upkeep aircraft fuel check
	out.turn_upkeep.damage = input.damage;
	out.turn_upkeep.movement_turns = input.movement_turns;
	out.turn_upkeep.state_flags = 0;
	out.turn_upkeep.checkpoint = FuelUpkeepCheckpoint::NextVehicle;

	if ( input.range_turns > 0 && !refuel && input.moves_spent < max_speed_sub ) {
		if ( input.movement_turns + 1 >= input.range_turns ) {
			out.turn_upkeep.state_flags = 4;
			if ( input.chassis == 6 && input.range_turns == 1 ) {
				out.turn_upkeep.damage = ( input.damage + 3 * input.reactor ) & 0xFF;
				if ( out.turn_upkeep.damage >= max_hp ) {
					out.turn_upkeep.checkpoint = FuelUpkeepCheckpoint::BeforeVehicleDestruction;
				}
				else {
					out.turn_upkeep.checkpoint = FuelUpkeepCheckpoint::NextVehicle;
				}
			}
			else {
				out.turn_upkeep.damage = max_hp;
				out.turn_upkeep.checkpoint = FuelUpkeepCheckpoint::BeforeVehicleDestruction;
			}
		}
		else {
			out.turn_upkeep.movement_turns = ( input.movement_turns + 1 ) & 0xFF;
			out.turn_upkeep.checkpoint = FuelUpkeepCheckpoint::IncrementedBeforeReturn;
		}
	}

	// 2. order_arrival aircraft refuel / home-order decision
	out.order_arrival.damage = input.damage;
	out.order_arrival.movement_turns = input.movement_turns;
	out.order_arrival.state_flags = 0;
	if ( refuel ) {
		out.order_arrival.movement_turns = 0;
		out.order_arrival.checkpoint = FuelArrivalCheckpoint::RefuelledBeforeSkip;
	}
	else if ( input.range_turns > 0 ) {
		out.order_arrival.checkpoint = FuelArrivalCheckpoint::BeforeHomeOrder;
	}
	else {
		out.order_arrival.checkpoint = FuelArrivalCheckpoint::ContinueOrder;
	}

	return out;
}

}
}
}// namespace game::backend::unit
