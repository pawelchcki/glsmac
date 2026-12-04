#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/map/tile/TileManager.h"
#include "gse/value/Bool.h"
#include <algorithm>

namespace game::backend::map::tile {

int64_t TileManager::ApplyCouncilClimate( GSE_CALLABLE, bool rising ) {
	auto* map = GetMap( GSE_CALL );
	gse::value::array_elements_t patches;
	patches.reserve( size_t( map->GetWidth() / 2 ) * map->GetHeight() );
	// One imported contour interval per resolution. The observations specify
	// the direction, but do not measure the amount or the timing of inundation.
	const int delta = rising ? -50 : 50;
	for ( size_t y = 0; y < map->GetHeight(); ++y ) {
		for ( size_t x = y % 2; x < map->GetWidth(); x += 2 ) {
			auto* tile = map->GetTile( x, y );
			auto elevation = std::clamp( *tile->elevation.center + delta, ELEVATION_MIN, ELEVATION_MAX );
			const bool crosses = ( elevation < 0 ) != ( *tile->elevation.center < 0 );
			bool water = crosses ? elevation < 0 : tile->is_water_tile;
			// The engine cannot displace cities and garrisons during a climate
			// transition. Keep occupied shores at the edge of their current class.
			if ( water != tile->is_water_tile && ( tile->base || !tile->units.empty() ) ) {
				water = tile->is_water_tile;
				elevation = water ? -1 : 0;
			}
			patches.push_back( VALUEEXT( gse::value::Object, GSE_CALL, {
																		   { "x", VALUE( gse::value::Int, , x ) },
																		   { "y", VALUE( gse::value::Int, , y ) },
																		   { "canonical", VALUEEXT( gse::value::Object, GSE_CALL, {
																																	  { "elevation", VALUE( gse::value::Int, , elevation ) },
																																	  { "is_water", VALUE( gse::value::Bool, , water ) },
																																  } ) },
																	   } ) );
		}
	}
	return ApplyTerrain( GSE_CALL, patches, {}, true, true );
}

void TileManager::RollbackCouncilClimate( GSE_CALLABLE, int64_t receipt ) {
	RollbackTerrain( GSE_CALL, receipt );
}

}// namespace game::backend::map::tile
