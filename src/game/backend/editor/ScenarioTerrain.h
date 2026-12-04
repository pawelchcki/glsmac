#pragma once

#include "DogpileTerrain.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/map/tile/Tiles.h"
#include <algorithm>
#include <string>

namespace game::backend::editor {

// The clean observations expose actor positions and the traversed land, but
// omit the stock terrain grid. Keep the surrounding generated world. Raise
// the shared corners together before recomputing the affected tile centers.
inline void PrepareScenarioTerrain( map::tile::Tiles& terrain, const std::string& scenario, const common::mt_flag_t& canceled ) {
	if ( scenario != "explore" && scenario != "conquer" && scenario != "dogpile" ) { return; }
	const auto squares = terrain.GetVector( canceled );
	if ( scenario == "dogpile" ) {
		for ( auto* square : squares ) { PrepareDogpileTile( *square ); }
		return;
	}
	for ( auto* tile : squares ) {
		auto& square = *tile;
		const auto [ x, y ] = square.coord;
		const bool garden_route = x >= 20 && x <= 32 && y >= 10 && y <= 28;
		const bool peacekeeper_city = x >= 3 && x <= 7 && y >= 17 && y <= 21;
		const bool explore_landing = ( x >= 22 && x <= 26 && y >= 22 && y <= 26 ) || ( x == 20 && ( y == 26 || y == 28 ) );
		if ( scenario == "conquer" ? ( garden_route || peacekeeper_city ) : explore_landing ) {
			for ( auto* corner : square.elevation.corners ) { *corner = std::max< map::tile::elevation_t >( 100, *corner ); }
		}
		if ( scenario == "explore" && x == 20 && y == 26 ) {
			// The traversed square is reported as Flat & Rainy, 502 m.
			for ( auto* corner : square.elevation.corners ) { *corner = 502; }
			square.SetCanonicalElevation( 502, false, false );
			square.rockiness = map::tile::ROCKINESS_FLAT;
			square.moisture = map::tile::MOISTURE_RAINY;
			square.features &= ~( map::tile::FEATURE_XENOFUNGUS | map::tile::FEATURE_UNITY_POD );
		}
		// In both camera positions the nutrient symbol is one square south
		// of the Pod. The recording measures the icon in viewport pixels.
		if ( scenario == "explore" && x == 20 && y == 28 ) { square.bonus = map::tile::BONUS_NUTRIENT; }
	}
	for ( auto* square : squares ) { square->Update(); }
}

}// namespace game::backend::editor
