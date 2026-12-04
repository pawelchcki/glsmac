#include "Climate.h"

#include "game/backend/Game.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/TileManager.h"
#include "game/backend/map/tile/Tiles.h"
#include "game/backend/unit/Def.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Int.h"

#include <limits>

namespace game::backend::map::tile {

gse::Value* TileManager::EcologyState( GSE_CALLABLE, const int64_t player ) const {
	const auto& history = GetMap( GSE_CALL )->GetTilesPtr()->ecology_history;
	if ( player < 0 || static_cast< size_t >( player ) >= history.size() ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid ecology player" ); }
	return VALUEEXT( gse::value::Object, GSE_CALL, {
													   { "clean", VALUE( gse::value::Int, , history[ player ].clean ) },
													   { "accumulator", VALUE( gse::value::Int, , history[ player ].accumulator ) },
												   } );
}

void TileManager::SetEcologyHistory( GSE_CALLABLE, const int64_t player, const int64_t clean, const int64_t accumulator ) {
	m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	auto& history = GetMap( GSE_CALL )->GetTilesPtr()->ecology_history;
	if ( player < 0 || static_cast< size_t >( player ) >= history.size() || clean < 0 || clean > INT32_MAX || accumulator < 0 || accumulator > INT32_MAX ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Invalid ecology history" );
	}
	history[ player ] = { clean, accumulator };
	if ( accumulator ) { GetMap( GSE_CALL )->GetTilesPtr()->climate.last_turn = m_game->GetTurnId(); }
}

gse::Value* TileManager::ClimateState( GSE_CALLABLE ) const {
	const auto& state = GetMap( GSE_CALL )->GetTilesPtr()->climate;
	return VALUEEXT( gse::value::Object, GSE_CALL, {
													   { "sea_level", VALUE( gse::value::Int, , state.sea_level ) },
													   { "pending", VALUE( gse::value::Int, , state.pending ) },
													   { "progress", VALUE( gse::value::Int, , state.progress ) },
													   { "increment", VALUE( gse::value::Int, , state.increment ) },
													   { "threshold", VALUE( gse::value::Int, , state.threshold ) },
													   { "sunspots", VALUE( gse::value::Int, , state.sunspots ) },
												   } );
}

void TileManager::ScheduleClimate( GSE_CALLABLE, const int64_t pending, const int64_t progress,
								   const int64_t increment, const int64_t threshold, const int64_t sunspots ) {
	m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	auto& state = GetMap( GSE_CALL )->GetTilesPtr()->climate;
	auto next = state;
	next.pending = pending;
	next.progress = progress;
	next.increment = increment;
	next.threshold = threshold;
	next.sunspots = sunspots;
	try {
		next.Validate();
	}
	catch ( const std::runtime_error& error ) {
		GSE_ERROR( gse::EC.INVALID_CALL, error.what() );
	}
	state = next;
}

bool TileManager::CommunicationsDisrupted() const {
	return m_game->IsMapReady() && m_game->GetMap()->GetTilesPtr()->climate.sunspots > 0;
}

void TileManager::AdvanceClimate( GSE_CALLABLE, const size_t turn ) {
	if ( !m_game->IsMapReady() ) { return; }
	auto* tiles = m_game->GetMap()->GetTilesPtr();
	auto& state = tiles->climate;
	auto next = state;
	const int direction = next.Advance( turn );
	if ( direction ) { ChangeSeaLevel( GSE_CALL, state.sea_level, direction ); }
	if ( static_cast< int64_t >( turn ) > state.last_turn ) {
		for ( auto& player : tiles->ecology_history ) { player.accumulator = 0; }
	}
	state = next;
	if ( direction ) {
		m_game->GetState()->TriggerObject( m_game, "sea_level_changed", ARGS_F( direction ) {
			{ "direction", VALUE( gse::value::Int,, direction ) },
		};
	} );
}
}

void TileManager::AdvanceWildlife( GSE_CALLABLE, unit::Unit* unit ) {
	if ( unit->m_def->m_id != "MindWorms" || !unit->HasMovesLeft() ) { return; }
	auto* origin = unit->GetTile();
	// The observed unopposed Worms travel northeast. Other vacant directions
	// are fallback routes when the coast, pole, units or a base block the path.
	for ( auto* tile : { origin->NE, origin->E, origin->SE, origin->S, origin->SW, origin->W, origin->NW, origin->N } ) {
		if ( tile != origin && !tile->is_water_tile && !tile->IsLocked() && !tile->base && tile->units.empty() ) {
			unit->SetTile( GSE_CALL, tile );
			unit->m_movement = 0;
			unit->m_moved_this_turn = true;
			break;
		}
	}
}

void TileManager::ChangeSeaLevel( GSE_CALLABLE, const int64_t old_level, const int direction ) {
	auto* map = GetMap( GSE_CALL );
	map->ValidateTerrainMutation();
	auto* bm = m_game->GetBM();
	const auto* dome = bm ? bm->GetFacilityDef( "PRESSURE_DOME" ) : nullptr;
	struct Change {
		Tile* tile;
		elevation_t center;
		bool water;
		terraforming_t improvements;
	};
	std::vector< Change > changes;
	std::vector< Tile::WrappedTerrainUpdate > wrappers;
	std::set< elevation_t* > vertices;
	std::vector< base::Base* > flooded_cities;
	std::vector< size_t > drowned;
	auto dirty = map->m_dirty_tiles;
	for ( size_t y = 0; y < map->GetHeight(); ++y ) {
		for ( size_t x = y % 2; x < map->GetWidth(); x += 2 ) {
			auto* tile = map->GetTile( x, y );
			if ( tile->IsLocked() || tile->m_terrain_epoch == std::numeric_limits< int64_t >::max() ) {
				GSE_ERROR( gse::EC.GAME_ERROR, "Climate change requires mutable terrain" );
			}
			const int64_t current = *tile->elevation.center;
			const int64_t contour = ecology::RelativeContour( current ) + 60 + old_level;
			const int64_t relative = contour - old_level - direction;
			const bool water = relative < 60;
			int64_t center = current - 50 * direction;
			if ( water != tile->is_water_tile ) {
				center = ecology::DisplayElevation( contour, water ? 2 : 3, old_level + direction, x, y );
			}
			center = std::clamp< int64_t >( center, ELEVATION_MIN, ELEVATION_MAX );
			const bool flooded = !tile->is_water_tile && water;
			const auto improvements = flooded ? TERRAFORMING_NONE : tile->terraforming;
			if ( flooded && tile->base ) {
				if ( !tile->base->m_facilities.contains( "PRESSURE_DOME" ) && tile->base->m_pops.size() >= 2 && !dome ) {
					GSE_ERROR( gse::EC.GAME_ERROR, "Missing emergency Pressure Dome definition" );
				}
				if ( !bm->GetPopDef( "DOCTOR" ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Missing flooded city specialist definition" ); }
				flooded_cities.push_back( tile->base );
			}
			const bool city_survives = tile->base && ( tile->base->m_facilities.contains( "PRESSURE_DOME" ) || tile->base->m_pops.size() >= 2 );
			if ( flooded && !city_survives ) {
				for ( const auto& [ id, occupant ] : tile->units ) {
					if ( occupant->m_def->GetMovementType() == unit::MT_LAND ) { drowned.push_back( id ); }
				}
			}
			if ( tile->is_water_tile && !water && !tile->base ) {
				for ( const auto& [ id, occupant ] : tile->units ) {
					if ( occupant->m_def->GetMovementType() == unit::MT_WATER ) { drowned.push_back( id ); }
				}
			}
			changes.push_back( { tile, static_cast< elevation_t >( center ), water, improvements } );
			auto update = tile->PrepareWrappedTerrain( GSE_CALL, { static_cast< elevation_t >( center ), water, tile->moisture, tile->rockiness, tile->features, tile->bonus, improvements } );
			wrappers.insert( wrappers.end(), std::make_move_iterator( update.begin() ), std::make_move_iterator( update.end() ) );
			vertices.insert( tile->elevation.corners.begin(), tile->elevation.corners.end() );
			if ( map->m_map_state ) { dirty.emplace( y, x ); }
		}
	}
	for ( auto* vertex : vertices ) {
		*vertex = std::clamp< elevation_t >( *vertex - 50 * direction, ELEVATION_MIN, ELEVATION_MAX );
	}
	for ( const auto& change : changes ) {
		if ( !change.tile->is_water_tile && change.water ) { change.tile->m_terraforming_owners.fill( -1 ); }
		change.tile->terraforming = change.improvements;
		change.tile->SetCanonicalElevation( change.center, change.water );
		++change.tile->m_terrain_epoch;
	}
	map->m_dirty_tiles.swap( dirty );
	Tile::PublishWrappedTerrain( wrappers );

	if ( bm ) {
		for ( auto* city : flooded_cities ) {
			city->ClearWorkedTiles();
			if ( !city->m_facilities.contains( "PRESSURE_DOME" ) ) {
				const auto survivors = city->m_pops.size() / 2;
				if ( survivors == 0 ) {
					bm->DespawnBase( GSE_CALL, city->m_id );
					continue;
				}
				city->m_facilities.emplace( "PRESSURE_DOME", dome );
				while ( city->m_pops.size() > survivors ) { city->RemovePop( city->m_pops.rbegin()->first ); }
			}
			for ( const auto& [ id, pop ] : city->m_pops ) { city->ChangePopType( GSE_CALL, id, "DOCTOR" ); }
			bm->RefreshBase( city );
		}
	}
	for ( const auto id : drowned ) { m_game->GetUM()->DespawnUnit( GSE_CALL, id ); }
}
}
