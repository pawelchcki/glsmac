#pragma once

#include "MapLabels.h"
#include "types/Vec2.h"
#include "types/Vec3.h"

namespace game::frontend::viewport {

// Map sprites lie in the XY plane. The isometric camera projects one world
// unit to one tile pitch horizontally and half a pitch vertically.
inline types::Vec3 MapSpriteCenter( const types::Vec3& tile, const PixelBox& box, int pitch,
									const types::Vec2< float >& pivot ) {
	return { tile.x + ( box[ 0 ] + box[ 2 ] ) / ( 2.0f * pitch ) - pivot.x,
			 tile.y - ( box[ 1 ] + box[ 3 ] ) / float( pitch ) - pivot.y, tile.z };
}

}// namespace game::frontend::viewport
