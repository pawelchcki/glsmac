#pragma once

#include "DogpileTerrain.h"
#include <algorithm>
#include <string>
#include "game/backend/map/tile/Tiles.h"
#include "game/backend/map/tile/Tile.h"

namespace game::backend::editor {

// The clean observations expose actor positions and the traversed land, but
// omit the stock terrain grid. Keep the surrounding generated world. Raise
// the shared corners together before recomputing the affected tile centers.
inline void PrepareScenarioTerrain( map::tile::Tiles& terrain, const std::string& scenario ) {
	if ( scenario == "dogpile" ) {
		for ( auto& square : *terrain.GetTilesPtr() ) { PrepareDogpileTile( square ); }
		return;
	}
	if ( scenario != "explore" && scenario != "conquer" ) { return; }
	for ( auto& square : *terrain.GetTilesPtr() ) {
		const auto [x, y] = square.coord;
		const bool garden_route = x >= 20 && x <= 32 && y >= 10 && y <= 28;
		const bool peacekeeper_city = x >= 3 && x <= 7 && y >= 17 && y <= 21;
		const bool explore_landing = x >= 22 && x <= 26 && y >= 22 && y <= 26;
		if ( scenario == "conquer" ? ( garden_route || peacekeeper_city ) : explore_landing ) {
			for ( auto* corner : square.elevation.corners ) { *corner = std::max<map::tile::elevation_t>( 100, *corner ); }
		}
	}
	for ( auto& square : *terrain.GetTilesPtr() ) { square.Update(); }
}

}
