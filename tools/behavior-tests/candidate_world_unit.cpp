#include "game/backend/map/MovementStepRules.h"
#include "game/backend/map/TerraformingCostRules.h"
#include "game/backend/map/TileYieldRules.h"
#include "game/backend/unit/PrototypeAbilityCost.h"
#include "game/backend/unit/UnitMobilityRules.h"
#include "game/backend/unit/UnitRepairRules.h"

#include <algorithm>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

namespace {

using namespace game::backend::map;
using namespace game::backend::unit;

void PrintRepairSnapshot( const UnitRepairSnapshot& snap ) {
	std::cout << snap.damage << ' ' << snap.flags << ' ' << snap.iterations << ' '
			  << snap.moves_spent << ' ' << snap.order << ' ' << snap.owner << ' ' << snap.state;
}

bool ReadBool( std::istream& in, bool& out ) {
	int value = 0;
	if ( !( in >> value ) || ( value != 0 && value != 1 ) ) {
		return false;
	}
	out = ( value != 0 );
	return true;
}

}// namespace

int main() {
	std::ios::sync_with_stdio( false );
	std::cin.tie( nullptr );

	std::string op;
	while ( std::cin >> op ) {
		if ( op == "tile_yields" ) {
			TileYieldQuery query;
			int surface_idx = 0;
			int bonus_idx = 0;
			int landmark_idx = 0;
			int fac_idx = 0;
			int num_techs = 0;
			if ( !( std::cin >> query.altitude >> query.rainfall >> query.rockiness
					>> surface_idx >> bonus_idx )
				 || !ReadBool( std::cin, query.river ) || !( std::cin >> landmark_idx >> query.landmark_code ) || !ReadBool( std::cin, query.landmark_disabled ) || !( std::cin >> query.planet >> query.economy >> fac_idx >> query.mirror_neighbors ) || !ReadBool( std::cin, query.manifold_project ) || !( std::cin >> num_techs ) || num_techs < 0 ) {
				return 2;
			}
			std::vector< int > techs( static_cast< std::size_t >( num_techs ) );
			for ( int i = 0; i < num_techs; ++i ) {
				if ( !( std::cin >> techs[ static_cast< std::size_t >( i ) ] ) ) {
					return 2;
				}
			}
			query.surface = static_cast< TileSurface >( surface_idx );
			query.bonus = static_cast< TileBonus >( bonus_idx );
			query.landmark = static_cast< TileLandmark >( landmark_idx );
			query.facilities = static_cast< ContextBaseFacilities >( fac_idx );
			query.techs = techs;
			const TileYieldResult res = EvaluateTileYields( query );
			std::cout << res.bonus_type << ' '
					  << res.fungus_potential.nutrients << ' ' << res.fungus_potential.minerals << ' '
					  << res.fungus_potential.energy << ' '
					  << res.yields.nutrients << ' ' << res.yields.minerals << ' ' << res.yields.energy << ' '
					  << res.reduction.nutrients << ' ' << res.reduction.minerals << ' ' << res.reduction.energy << ' '
					  << res.base_energy_cache << '\n';
		}
		else if ( op == "former_work" ) {
			FormerWorkQuery query;
			if ( !( std::cin >> query.action >> query.altitude >> query.rockiness ) || !ReadBool( std::cin, query.has_farm ) || !ReadBool( std::cin, query.has_road ) || !ReadBool( std::cin, query.has_river ) || !ReadBool( std::cin, query.has_forest ) || !ReadBool( std::cin, query.has_fungus ) || !( std::cin >> query.rule_turns >> query.advanced_rule_turns ) || !ReadBool( std::cin, query.super_former ) || !ReadBool( std::cin, query.fungicidal ) || !ReadBool( std::cin, query.weather_paradigm ) || !ReadBool( std::cin, query.xenoempathy_dome ) || !( std::cin >> query.moves_spent >> query.work_done ) ) {
				return 2;
			}
			const FormerWorkEstimate res = EstimateFormerWork( query );
			std::cout << res.contribution_points << ' ' << res.remaining_turns << '\n';
		}
		else if ( op == "elevation_fee" ) {
			ElevationFeeQuery query;
			int num_bases = 0;
			if ( !( std::cin >> query.altitude ) || !ReadBool( std::cin, query.fungus ) || !ReadBool( std::cin, query.flat_map ) || !ReadBool( std::cin, query.doctrine_air_known ) || !ReadBool( std::cin, query.discount ) || !ReadBool( std::cin, query.pact_with_foreign ) || !( std::cin >> num_bases ) || num_bases < 0 ) {
				return 2;
			}
			std::vector< ElevationFeeBase > bases( static_cast< std::size_t >( num_bases ) );
			for ( int i = 0; i < num_bases; ++i ) {
				auto& b = bases[ static_cast< std::size_t >( i ) ];
				if ( !( std::cin >> b.x >> b.y >> b.owner >> b.population ) ) {
					return 2;
				}
			}
			query.bases = bases;
			const ElevationFeeQuote res = QuoteElevationFee( query );
			std::cout << res.energy_credits << ' ' << res.final_base_search_distance << '\n';
		}
		else if ( op == "prototype_ability_cost" ) {
			PrototypeComponents comp;
			int num_abilities = 0;
			if ( !( std::cin >> comp.chassis_cost >> comp.triad ) || !ReadBool( std::cin, comp.missile ) || !( std::cin >> comp.offense >> comp.weapon_mode >> comp.weapon_cost >> comp.armor_cost >> comp.reactor >> num_abilities ) || num_abilities < 0 ) {
				return 2;
			}
			std::vector< AbilityCostEntry > abilities( static_cast< std::size_t >( num_abilities ) );
			for ( int i = 0; i < num_abilities; ++i ) {
				auto& a = abilities[ static_cast< std::size_t >( i ) ];
				if ( !( std::cin >> a.slot >> a.cost_code ) || !ReadBool( std::cin, a.land_surcharge ) ) {
					return 2;
				}
			}
			std::sort( abilities.begin(), abilities.end(), []( const AbilityCostEntry& lhs, const AbilityCostEntry& rhs ) {
				return lhs.slot < rhs.slot;
			} );
			std::cout << PrototypeAbilityCost( comp, abilities ) << '\n';
		}
		else if ( op == "upgrade_energy_quote" ) {
			UpgradeDesignStats src;
			UpgradeDesignStats tgt;
			bool owns_nano = false;
			if ( !( std::cin >> src.design_id >> src.chassis_speed >> src.weapon_cost >> src.armor_cost
					>> tgt.design_id >> tgt.chassis_speed >> tgt.weapon_cost >> tgt.armor_cost
					>> tgt.stored_rows )
				 || !ReadBool( std::cin, tgt.prototyped ) || !ReadBool( std::cin, owns_nano ) ) {
				return 2;
			}
			std::cout << UpgradeEnergyQuote( src, tgt, owns_nano ) << '\n';
		}
		else if ( op == "movement_step_cost" ) {
			MovementStepQuery query;
			if ( !( std::cin >> query.source.altitude >> query.source.rockiness ) || !ReadBool( std::cin, query.source.has_base ) || !ReadBool( std::cin, query.source.has_road ) || !ReadBool( std::cin, query.source.has_tube ) || !ReadBool( std::cin, query.source.has_fungus ) || !ReadBool( std::cin, query.source.has_river ) || !ReadBool( std::cin, query.source.has_forest ) || !( std::cin >> query.destination.altitude >> query.destination.rockiness ) || !ReadBool( std::cin, query.destination.has_base ) || !ReadBool( std::cin, query.destination.has_road ) || !ReadBool( std::cin, query.destination.has_tube ) || !ReadBool( std::cin, query.destination.has_fungus ) || !ReadBool( std::cin, query.destination.has_river ) || !ReadBool( std::cin, query.destination.has_forest ) || !ReadBool( std::cin, query.is_diagonal ) || !( std::cin >> query.chassis >> query.chassis_speed >> query.unit_slot >> query.offense >> query.plan >> query.faction >> query.planet >> query.xeno_owner ) || !ReadBool( std::cin, query.antigrav ) || !ReadBool( std::cin, query.toggle ) || !( std::cin >> query.road_rate ) ) {
				return 2;
			}
			std::cout << MovementStepCost( query ) << '\n';
		}
		else if ( op == "mobility_speed" ) {
			SpeedInput input;
			if ( !( std::cin >> input.design >> input.faction >> input.chassis >> input.chassis_speed
					>> input.reactor >> input.damage >> input.morale >> input.road_rate )
				 || !ReadBool( std::cin, input.has_air_superiority ) || !ReadBool( std::cin, input.has_antigrav ) || !ReadBool( std::cin, input.has_fuel_nanocells ) || !ReadBool( std::cin, input.has_heavy_transport ) || !ReadBool( std::cin, input.has_slow ) || !ReadBool( std::cin, input.transport_mode ) || !ReadBool( std::cin, input.psi_offense ) || !( std::cin >> input.cloudbase_owner >> input.maritime_owner ) ) {
				return 2;
			}
			const SpeedQuote res = EvaluateUnitSpeed( input );
			std::cout << res.prototype_subunits << ' ' << res.vehicle_subunits << ' '
					  << res.vehicle_without_elite_subunits << '\n';
		}
		else if ( op == "mobility_transport" ) {
			TransportCapacityInput input;
			if ( !( std::cin >> input.chassis >> input.chassis_cargo >> input.reactor ) || !ReadBool( std::cin, input.has_heavy_transport ) || !ReadBool( std::cin, input.has_slow ) ) {
				return 2;
			}
			std::cout << DesignTransportCapacity( input ) << '\n';
		}
		else if ( op == "mobility_cargo" ) {
			VehicleCargoInput input;
			if ( !( std::cin >> input.design >> input.stored_capacity >> input.morale ) || !ReadBool( std::cin, input.psi_offense ) ) {
				return 2;
			}
			std::cout << VehicleCargoCapacity( input ) << '\n';
		}
		else if ( op == "mobility_drop" ) {
			DropRangeInput input;
			std::uint32_t owners = 0;
			if ( !( std::cin >> input.faction >> input.width >> input.height >> input.ordinary_range
					>> input.orbital_tech >> owners >> input.elevator_owner ) ) {
				return 2;
			}
			input.tech_owners = owners;
			std::cout << EvaluateDropRange( input ) << '\n';
		}
		else if ( op == "mobility_fuel" ) {
			AirFuelInput input;
			int site_idx = 0;
			if ( !( std::cin >> input.chassis >> input.range_turns >> input.movement_turns
					>> input.moves_spent >> site_idx >> input.reactor >> input.damage ) ) {
				return 2;
			}
			input.site = static_cast< AirRefuelSite >( site_idx );
			const AirFuelResult res = EvaluateAirFuel( input );
			std::cout << static_cast< int >( res.turn_upkeep.checkpoint ) << ' '
					  << res.turn_upkeep.damage << ' ' << res.turn_upkeep.movement_turns << ' '
					  << res.turn_upkeep.state_flags << ' '
					  << static_cast< int >( res.order_arrival.checkpoint ) << ' '
					  << res.order_arrival.damage << ' ' << res.order_arrival.movement_turns << ' '
					  << res.order_arrival.state_flags << '\n';
		}
		else if ( op == "repair_phase" ) {
			RepairPhaseInput input;
			int unit_idx = 0;
			int site_idx = 0;
			int fac_idx = 0;
			int proj_idx = 0;
			int host_idx = 0;
			if ( !( std::cin >> unit_idx >> input.reactor >> input.damage ) || !ReadBool( std::cin, input.sentry ) || !( std::cin >> site_idx ) || !ReadBool( std::cin, input.friendly ) || !( std::cin >> fac_idx >> proj_idx >> host_idx ) || !ReadBool( std::cin, input.moved ) ) {
				return 2;
			}
			input.unit = static_cast< RepairUnitKind >( unit_idx );
			input.site = static_cast< RepairSiteKind >( site_idx );
			input.facility = static_cast< RepairFacilityKind >( fac_idx );
			input.project = static_cast< RepairProjectKind >( proj_idx );
			input.host = static_cast< ProjectHostKind >( host_idx );
			const RepairPhaseResult res = EvaluateRepairPhase( input );
			std::cout << res.odp_deployed << ' ';
			PrintRepairSnapshot( res.unit );
			std::cout << ' ';
			PrintRepairSnapshot( res.rival );
			std::cout << '\n';
		}
		else if ( op == "repair_monolith" ) {
			MonolithEncounterInput input;
			int unit_idx = 0;
			if ( !( std::cin >> unit_idx >> input.reactor >> input.damage ) || !ReadBool( std::cin, input.sentry ) || !ReadBool( std::cin, input.prior_upgrade ) || !ReadBool( std::cin, input.multiplayer_active ) ) {
				return 2;
			}
			input.unit = static_cast< RepairUnitKind >( unit_idx );
			const MonolithEncounterResult res = EvaluateMonolithEncounter( input );
			std::cout << static_cast< int >( res.checkpoint ) << ' ';
			PrintRepairSnapshot( res.unit );
			std::cout << ' ';
			PrintRepairSnapshot( res.rival );
			std::cout << '\n';
		}
		else {
			return 2;
		}
	}
	return 0;
}
