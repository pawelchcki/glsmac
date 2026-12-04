#include "StaticDef.h"
#include "Unit.h"
#include "UnitManager.h"
#include <climits>

#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Geometry.h"
#include "game/backend/slot/Slot.h"
#include "gse/value/Int.h"
#include "gse/value/String.h"

namespace game::backend::unit {

void Unit::AdvanceDomainOrders( GSE_CALLABLE, Game& game, diplomacy::Knowledge& knowledge ) {
	using map::tile::Tile;
	const auto domain = m_def->GetMovementType();
	if ( ( domain != MT_AIR && domain != MT_WATER ) || m_owner->GetState() != slot::Slot::SS_PLAYER || m_owner->GetPlayer()->GetRole() != Player::PR_COMPUTER || game.GetState()->m_connection || !game.GetState()->IsMaster() || m_animation_id || m_tile->IsLocked() || !NeedsOrders() ) { return; }
	const auto distance = [ & ]( const Tile* a, const Tile* b ) {
		return map::tile::GetTileDistance( a->coord.x, a->coord.y, b->coord.x, b->coord.y, game.GetMap()->GetWidth() );
	};
	const auto passable = [ & ]( const Tile* tile ) {
		if ( !tile || tile == m_tile || tile->IsLocked() || ( tile->base && tile->base->m_owner != m_owner ) ) { return false; }
		for ( const auto& [ id, other ] : tile->units ) {
			if ( other->m_owner != m_owner ) { return false; }
		}
		return domain == MT_AIR || tile->is_water_tile || tile->base;
	};
	const auto note = [&]( const char* action, const Tile* target ) {
		if ( !game.HasNamedHandlers( "ai_unit_action" ) ) { return; }
		game.Trigger( GSE_CALL, "ai_unit_action", ARGS_F( this, action, target ) {
			{ "unit_id", VALUE( gse::value::Int,, m_id ) }, { "owner", VALUE( gse::value::Int,, m_owner->GetIndex() ) },
			{ "action", VALUE( gse::value::String,, action ) }, { "x", VALUE( gse::value::Int,, target->coord.x ) },
			{ "y", VALUE( gse::value::Int,, target->coord.y ) },
		}; } );
};
const auto sail = [ & ]( Tile* tile ) {
	SetTile( GSE_CALL, tile );
	m_movement -= 1;
	m_moved_this_turn = true;
	knowledge.Reveal( m_owner->GetIndex(), tile->coord.x, tile->coord.y, game.GetMap()->GetWidth(), game.GetMap()->GetHeight(), false, m_def->abilities.Has( 1 ) );
	m_um->RecreateView( this );
	note( "move", tile );
};
const auto approach = [ & ]( Tile* destination ) {
	while ( m_movement >= 1 && m_tile != destination ) {
		Tile* best = nullptr;
		auto gap = distance( m_tile, destination );
		for ( auto* next : { m_tile->NW, m_tile->W, m_tile->N, m_tile->SW, m_tile->NE, m_tile->S, m_tile->SE, m_tile->E } ) {
			if ( passable( next ) && distance( next, destination ) < gap ) {
				best = next;
				gap = distance( next, destination );
			}
		}
		if ( !best ) { break; }
		sail( best );
	}
};
if ( domain == MT_AIR ) {
	if ( m_def->abilities.chassis != 5 && m_def->abilities.chassis != 6 ) { return; }
	Tile* port = nullptr;
	for ( const auto& [ id, city ] : game.GetBM()->GetBases() ) {
		if ( city->m_owner == m_owner && ( !port || distance( m_tile, city->GetTile() ) < distance( m_tile, port ) ) ) { port = city->GetTile(); }
	}
	if ( !port || m_tile == port ) { return; }
	Tile* threat = nullptr;
	for ( const auto& [ id, target ] : m_um->GetUnits() ) {
		if ( target->m_owner != m_owner && ( m_def->abilities.chassis == 5 || distance( m_tile, target->GetTile() ) == 1 ) ) {
			note( "evaluate", target->GetTile() );
			if ( distance( m_tile, target->GetTile() ) <= 2 && ( !threat || distance( m_tile, target->GetTile() ) < distance( m_tile, threat ) ) ) { threat = target->GetTile(); }
		}
	}
	// Begin a long return flight by opening distance from the closest contact.
	if ( threat && m_def->abilities.chassis == 5 && distance( m_tile, port ) > m_movement ) {
		Tile* escape = nullptr;
		auto separation = distance( m_tile, threat );
		for ( auto* next : { m_tile->W, m_tile->E, m_tile->NW, m_tile->NE, m_tile->SW, m_tile->SE, m_tile->N, m_tile->S } ) {
			if ( passable( next ) && distance( next, port ) < distance( m_tile, port ) && distance( next, threat ) > separation ) {
				escape = next;
				separation = distance( next, threat );
			}
		}
		if ( escape ) { sail( escape ); }
	}
	approach( port );
	if ( m_tile == port ) { m_movement = 0; }
	return;
}
if ( CargoCapacity() ) {
	const auto passengers = Passengers();
	auto shore = [ & ]( Tile* tile ) -> Tile* {
		for ( auto* next : tile->neighbours ) {
			if ( next && !next->is_water_tile && !next->IsLocked() && !next->base && next->units.empty() ) { return next; }
		}
		return nullptr;
	};
	if ( !passengers.empty() ) {
		if ( !m_tile->base && !shore( m_tile ) ) {
			Tile* approach_tile = nullptr;
			int remaining = INT_MAX;
			for ( auto* next : m_tile->neighbours ) {
				if ( !passable( next ) || !next->is_water_tile ) { continue; }
				if ( const auto* beach = shore( next ) ) {
					const int raw_dx = std::abs( int( next->coord.x ) - int( beach->coord.x ) );
					const int dx = std::min( raw_dx, int( game.GetMap()->GetWidth() ) - raw_dx );
					const int dy = int( next->coord.y ) - int( beach->coord.y );
					const int gap = dx * dx + dy * dy;
					if ( gap < remaining ) {
						approach_tile = next;
						remaining = gap;
					}
				}
			}
			if ( approach_tile ) { sail( approach_tile ); }
		}
		if ( m_tile->base || shore( m_tile ) ) {
			auto* landing = m_tile->base ? nullptr : shore( m_tile );
			for ( auto* passenger : passengers ) {
				passenger->SetOrder( landing ? order_t::NO_ORDERS : order_t::HOLD );
				if ( landing ) { passenger->SetTile( GSE_CALL, landing ); }
				passenger->m_movement = 0;
				passenger->m_moved_this_turn = true;
				m_um->RecreateView( passenger );
				note( "unload", passenger->GetTile() );
			}
		}
	}
	else if ( !m_tile->base ) {
		Tile* port = nullptr;
		for ( const auto& [ id, city ] : game.GetBM()->GetBases() ) {
			if ( city->m_owner == m_owner && city->GetTile()->is_water_tile && !city->m_facilities.contains( "HEADQUARTERS" ) && ( !port || distance( m_tile, city->GetTile() ) < distance( m_tile, port ) ) ) { port = city->GetTile(); }
		}
		if ( port ) { approach( port ); }
	}
	m_movement = 0;
}
else if ( m_def->m_id == "UnityGunship" && game.GetTurnId() > 2 ) {
	// Reconnoitre navigable shelf without retracing this turn's course.
	std::set< Tile* > visited{ m_tile };
	while ( m_movement >= 1 ) {
		Tile* destination = nullptr;
		int best = -1;
		for ( auto* next : { m_tile->NW, m_tile->N, m_tile->NE, m_tile->W, m_tile->E, m_tile->SW, m_tile->SE, m_tile->S } ) {
			if ( !passable( next ) || !next->is_water_tile || next->base || visited.contains( next ) ) { continue; }
			int unexplored = 0;
			for ( auto* neighbor : next->neighbours ) {
				if ( neighbor && !( knowledge.Mask( neighbor->coord.x, neighbor->coord.y, game.GetMap()->GetWidth(), game.GetMap()->GetHeight() ) & ( 2u << m_owner->GetIndex() ) ) ) { ++unexplored; }
			}
			if ( unexplored > best ) {
				destination = next;
				best = unexplored;
			}
		}
		if ( !destination ) { break; }
		visited.insert( destination );
		sail( destination );
	}
}
else if ( m_def->abilities.weapon == 17 ) {
	const auto origin = m_tile;
	while ( m_movement >= 1 && distance( origin, m_tile ) < 3 ) {
		auto* next = ( m_tile == origin && passable( m_tile->NW ) ) ? m_tile->NW : m_tile->W;
		if ( !passable( next ) || !next->is_water_tile || next->base || distance( origin, next ) <= distance( origin, m_tile ) ) { break; }
		sail( next );
	}
	// A Pod can found at the end of its final movement step.
	if ( m_movement <= 0 && m_tile != origin ) { m_movement = Unit::MINIMUM_MOVEMENT_TO_KEEP; }
}
else if ( m_def->CanTerraform() && m_tile->base ) {
	for ( auto* next : { m_tile->S, m_tile->SW, m_tile->SE, m_tile->N, m_tile->NE, m_tile->NW, m_tile->W, m_tile->E } ) {
		if ( passable( next ) && next->is_water_tile && !next->base ) {
			sail( next );
			break;
		}
	}
}
if ( m_def->abilities.weapon == 17 || m_def->CanTerraform() ) {
		m_um->Trigger( GSE_CALL, "computer_sea_order", ARGS_F( this ) { { "unit", Wrap( GSE_CALL ) } };
} );
}
}
}
