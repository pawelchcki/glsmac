#include "TileTarget.h"

#include "Game.h"
#include "State.h"
#include "game/backend/map/tile/Tile.h"
#include "gse/value/Bool.h"

namespace game::backend {
bool ConsumeTileTarget( Game* game, map::tile::Tile* tile, const tile_query_purpose_t purpose, int screen_x, int screen_y ) {
	// Catch-all diagnostic listeners are not target consumers. Inactive input
	// retains the existing frontend path without scheduling a script callback.
	const bool order = purpose == TQP_ORDER_START || purpose == TQP_ORDER_PREVIEW || purpose == TQP_ORDER_WAYPOINT || purpose == TQP_ORDER_RELEASE;
	const char* event = order ? "combat_map_order" : "tile_target";
	if ( ( !order && purpose != TQP_OBJECT_SELECT ) || !game || !tile || !game->HasNamedHandlers( event ) ) { return false; }
	auto* state = game->GetState();
	if ( !state || state->GetGame() != game ) { return false; }
	bool consumed = false;
	// Frontend pointer input runs on the GSE owner thread, as do ordinary UI
	// callbacks. need_now prevents a queued callback from borrowing stack state.
	state->WithGSE( state, [ game, tile, &consumed, event, order, purpose, screen_x, screen_y ]( GSE_CALLABLE ) {
		const auto phase = purpose == TQP_ORDER_RELEASE ? "release" : ( purpose == TQP_ORDER_WAYPOINT ? "waypoint" : "preview" );
		auto* result = order ? game->Trigger( GSE_CALL, event, ARGS_F( tile, phase, screen_x, screen_y ){
																   { "tile", tile->Wrap( GSE_CALL ) },
																   { "phase", VALUE( gse::value::String, , phase ) },
																   { "screen_x", VALUE( gse::value::Int, , screen_x ) },
																   { "screen_y", VALUE( gse::value::Int, , screen_y ) },
															   }; }, gse::VT_BOOL) : game->Trigger( GSE_CALL, event, ARGS_F( tile ) {
			{ "tile", tile->Wrap( GSE_CALL ) },
		};
}, gse::VT_BOOL );
		consumed = static_cast< gse::value::Bool* >( result )->value;
	}, nullptr, true );
	return consumed;
}
}
