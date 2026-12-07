#include "StaticDef.h"
#include "Unit.h"
#include "UnitManager.h"
#include "game/backend/map/tile/Tile.h"
#include <algorithm>

namespace game::backend::unit {

int64_t UnitManager::NextVehicleSlot() const {
	std::vector< bool > occupied( m_units.size() + m_unprocessed_units.size() + 1 );
	const auto mark = [ & ]( const Unit* actor ) {
		const auto slot = actor->VehicleSlot();
		if ( slot >= 0 && size_t( slot ) < occupied.size() ) { occupied[ slot ] = true; }
	};
	for ( const auto& [ id, actor ] : m_units ) { mark( actor ); }
	for ( const auto* actor : m_unprocessed_units ) { mark( actor ); }
	return std::find( occupied.begin(), occupied.end(), false ) - occupied.begin();
}

int Unit::CargoCapacity() const {
	if ( m_def->GetMovementType() != MT_WATER || ( m_def->abilities.weapon != 19 && m_def->m_id != "TransportFoil" ) ) { return 0; }
	const int capacity = ( m_def->abilities.chassis == 4 ? 4 : 2 ) * m_def->GetCombat().reactor;
	return m_def->abilities.Has( 19 ) ? capacity * 3 / 2 : capacity;
}

std::vector< Unit* > Unit::Passengers() const {
	std::vector< Unit* > result;
	if ( CargoCapacity() ) {
		for ( const auto& [ id, other ] : m_tile->units ) {
			if ( other->m_boarded && other->m_carrier == m_vehicle_slot && other->m_owner == m_owner ) { result.push_back( other ); }
		}
	}
	return result;
}

void Unit::RestoreCargo( int64_t carrier, bool boarded ) {
	if ( carrier < -1 || ( boarded && ( carrier < 0 || m_def->GetMovementType() != MT_LAND || m_order != order_t::SENTRY ) ) ) {
		THROW( "Invalid cargo order" );
	}
	if ( boarded ) {
		const Unit* ship = nullptr;
		for ( const auto& [ id, peer ] : m_tile->units ) {
			if ( peer->VehicleSlot() == carrier ) {
				ship = peer;
				break;
			}
		}
		if ( !ship || ship->GetTile() != m_tile || ship->m_owner != m_owner || !ship->CargoCapacity() ) { THROW( "Transport no longer available" ); }
		if ( !( m_boarded && m_carrier == carrier ) && int( ship->Passengers().size() ) >= ship->CargoCapacity() ) { THROW( "Transport is full" ); }
	}
	m_carrier = carrier;
	m_boarded = boarded;
}

void Unit::BoardTransport() {
	if ( m_boarded || m_def->GetMovementType() != MT_LAND || m_order != order_t::SENTRY ) { return; }
	Unit* chosen = nullptr;
	for ( const auto& [ id, ship ] : m_tile->units ) {
		if ( ship->m_owner == m_owner && ship->CargoCapacity() && int( ship->Passengers().size() ) < ship->CargoCapacity() && ( !chosen || id < chosen->m_id ) ) { chosen = ship; }
	}
	if ( chosen ) { RestoreCargo( chosen->VehicleSlot(), true ); }
}

}// namespace game::backend::unit
