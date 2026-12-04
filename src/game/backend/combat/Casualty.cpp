#include "game/backend/Game.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/unit/Def.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Undefined.h"

namespace game::backend::unit {

// Ordinary casualties can use the spawn event. Work receipts, home bases,
// automation epochs and one-time upgrades need the complete native record.
gse::Value* Unit::CasualtyRestorer( GSE_CALLABLE, bool complete ) {
	CheckLive( GSE_CALL );
	const auto carried = CarriedUnits();
	if ( !complete && m_carrier < 0 && !m_away_turn && carried.empty() && !CargoCapacity() && !m_terraform_home && !m_monolith_upgrade && m_work.action.empty() && !m_automation.epoch && !m_height_recovery ) { return VALUE( gse::value::Undefined ); }
	const auto record = Serialize( this ).ToString();
	const auto recipe = Def::Serialize( m_def ).ToString();
	// Despawning a transport wakes its passengers. Retain their identities
	// and boarding state so undo can reverse that side effect as well.
	struct Passenger {
		std::shared_ptr< Unit* > handle;
		int64_t carrier;
		bool boarded;
	};
	std::vector< Passenger > passengers;
	for ( auto* unit : carried ) { passengers.push_back( { unit->m_order_handle, unit->m_carrier, unit->m_boarded } ); }
	return NATIVE_CALL( handle = m_um->m_ready_handle, id = m_id, name = m_def->m_id, pos = m_tile->coord,
						turn = m_um->m_game->GetTurnId(), vehicle = m_vehicle_slot, passengers, record, recipe, used = std::make_shared< bool >( false ) ) {
		N_EXPECT_ARGS( 0 );
		auto* manager = *handle;
		if ( !manager || *used || manager->m_game->GetTurnId() != turn || manager->GetUnit( id ) ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Casualty receipt is stale" );
		}
		manager->m_game->CheckRW( GSE_CALL );
		CheckCustomMutation( GSE_CALL );
		auto* map = manager->GetMap();
		if ( !map || pos.x >= map->GetWidth() || pos.y >= map->GetHeight() ) { GSE_ERROR( gse::EC.INVALID_CALL, "Casualty map changed" ); }
		auto* def = manager->GetUnitDef( name );
		auto* tile = manager->GetMap()->GetTile( pos.x, pos.y );
		if ( !def || Def::Serialize( def ).ToString() != recipe || tile->units.contains( id ) || tile->IsLocked() ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Casualty definition or tile changed" );
		}
		for ( const auto& entry : manager->GetUnits() ) {
			if ( entry.second->VehicleSlot() == vehicle ) { GSE_ERROR( gse::EC.INVALID_CALL, "Casualty vehicle slot is occupied" ); }
		}
		for ( const auto& item : passengers ) {
			auto* passenger = *item.handle;
			if ( !passenger || passenger->GetTile() != tile || passenger->m_carrier != item.carrier || passenger->m_boarded || passenger->GetOrder() != order_t::NO_ORDERS ) {
				GSE_ERROR( gse::EC.INVALID_CALL, "Casualty passenger changed" );
			}
		}
		types::Buffer bytes( record );
		std::unique_ptr< Unit > unit( Deserialize( GSE_CALL, bytes, manager ) );

		manager->m_units.emplace( id, unit.get() );
		manager->QueueUnitUpdate( unit.get(), UnitManager::UUO_SPAWN );
		unit.release();
		for ( const auto& item : passengers ) {
			auto* passenger = *item.handle;
			passenger->SetOrder( order_t::SENTRY );
			passenger->m_boarded = item.boarded;
			manager->RefreshUnit( GSE_CALL, passenger );
		}
		*used = true;
		return VALUE( gse::value::Undefined );
	});
}
}// namespace game::backend::unit
