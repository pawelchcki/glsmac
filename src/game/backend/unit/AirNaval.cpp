#include "StaticDef.h"
#include "Unit.h"
#include "UnitManager.h"
#include "game/backend/Game.h"
#include "game/backend/base/Base.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/slot/Slot.h"

namespace game::backend::unit {

uint32_t Unit::SpottingMask() const {
	if ( m_tile->is_water_tile && m_def->abilities.Has( 6 ) ) { return 0; }
	uint32_t mask = 0;
	const auto mark = [ & ]( const slot::Slot* observer ) {
		if ( observer != m_owner && observer->GetIndex() < 7 ) { mask |= 2u << observer->GetIndex(); }
	};
	const auto inspect = [ & ]( const map::tile::Tile* tile ) {
		if ( !tile ) { return; }
		if ( tile->base ) { mark( tile->base->m_owner ); }
		for ( const auto& [ id, actor ] : tile->units ) { mark( actor->m_owner ); }
	};
	inspect( m_tile );
	for ( const auto* neighbor : m_tile->neighbours ) { inspect( neighbor ); }
	return mask;
}

namespace {
bool Friendly( Game& game, int owner, int peer ) {
	if ( owner == peer ) { return true; }
	if ( owner < 0 || owner >= 7 || peer < 0 || peer >= 7 ) { return false; }
	const auto& diplomacy = game.GetDiplomacy();
	const auto flags = diplomacy::State::PACT | diplomacy::State::VENDETTA;
	return diplomacy.Query( owner, peer, flags ) == diplomacy::State::PACT && diplomacy.Query( peer, owner, flags ) == diplomacy::State::PACT;
}

const Unit* CarrierAt( Game& game, const Unit& aircraft ) {
	const Unit* carrier = nullptr;
	for ( const auto& [ id, ship ] : aircraft.GetTile()->units ) {
		if ( ship->m_def->GetMovementType() == MT_WATER && ship->m_def->abilities.Has( 7 ) && Friendly( game, aircraft.m_owner->GetIndex(), ship->m_owner->GetIndex() ) && ( !carrier || id < carrier->m_id ) ) { carrier = ship; }
	}
	return carrier;
}
}// namespace

bool Unit::CanRefuel( Game& game ) const {
	const auto friendly = [ & ]( int peer ) { return Friendly( game, m_owner->GetIndex(), peer ); };
	if ( m_tile->base && friendly( m_tile->base->m_owner->GetIndex() ) ) { return true; }
	if ( ( m_tile->terraforming & map::tile::TERRAFORMING_AIRBASE ) && friendly( m_tile->GetAirbaseOwner() ) ) { return true; }
	return CarrierAt( game, *this ) != nullptr;
}

std::vector< Unit* > Unit::CarriedUnits() const {
	auto carried = Passengers();
	if ( m_def->GetMovementType() == MT_WATER && m_def->abilities.Has( 7 ) && m_tile->is_water_tile && !m_tile->base ) {
		for ( const auto& [ id, aircraft ] : m_tile->units ) {
			if ( aircraft->m_def->GetMovementType() == MT_AIR && aircraft->GetOrder() == order_t::SENTRY && CarrierAt( *m_um->m_game, *aircraft ) == this ) { carried.push_back( aircraft ); }
		}
	}
	return carried;
}

bool Unit::AdvanceFlight( Game& game ) {
	if ( m_def->abilities.chassis != 5 ) { return true; }
	if ( CanRefuel( game ) ) {
		m_away_turn = false;
		return true;
	}
	if ( m_away_turn ) { return false; }
	m_away_turn = true;
	return true;
}

}// namespace game::backend::unit
