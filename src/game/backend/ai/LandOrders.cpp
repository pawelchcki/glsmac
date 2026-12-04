#include "LandOrders.h"

#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/map/Map.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/Def.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Float.h"
#include "gse/value/Int.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"

#include <cmath>
#include <set>

namespace game::backend::ai {

void AdvanceLandOrder( GSE_CALLABLE, Game& game, unit::Unit& actor, diplomacy::Knowledge& knowledge ) {
	auto* um = game.GetUM();
	if ( actor.m_def->GetMovementType() != unit::MT_LAND || actor.m_owner->GetState() != slot::Slot::SS_PLAYER ||
		actor.m_owner->GetPlayer()->GetRole() != Player::PR_COMPUTER || actor.m_owner->HasPlayerFlag( slot::PF_ELIMINATED ) ||
		game.GetState()->m_connection || !game.GetState()->IsMaster() || actor.m_animation_id || actor.GetTile()->IsLocked() ||
		!um->HasNamedHandlers( "computer_land_order" ) ) { return; }

	// Movement over tubes may be free. A patrol can visit each tile only once
	// per dispatch, even if its controller keeps proposing a zero-cost edge.
	std::set<map::tile::Tile*> visited{ actor.GetTile() };
	while ( actor.NeedsOrders() ) {
		auto* result = um->Trigger( GSE_CALL, "computer_land_order", ARGS_F( &actor ) {
			{ "unit", actor.Wrap( GSE_CALL ) },
		}; } );
		if ( !result || result->type != gse::VT_OBJECT ) { break; }
		auto* step = static_cast<gse::value::Object*>( result );
		auto* tile_value = step->Get( "tile" );
		auto* remaining = step->Get( "remaining" );
		if ( tile_value->type != gse::VT_OBJECT || static_cast<gse::value::Object*>( tile_value )->object_class != "Tile" ||
			remaining->type != gse::VT_FLOAT ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid computer land movement" ); }
		auto* destination = map::tile::Tile::Unwrap( tile_value );
		const auto moves = static_cast<gse::value::Float*>( remaining )->value;
		if ( !destination || !actor.GetTile()->IsAdjactentTo( destination ) || destination->is_water_tile || destination->IsLocked() ||
			!std::isfinite( moves ) || moves < 0 || moves > actor.m_movement ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid computer land edge" ); }
		if ( !visited.insert( destination ).second ) { break; }

		actor.SetTile( GSE_CALL, destination );
		actor.m_movement = moves;
		actor.m_moved_this_turn = true;
		knowledge.Reveal( actor.m_owner->GetIndex(), destination->coord.x, destination->coord.y,
			game.GetMap()->GetWidth(), game.GetMap()->GetHeight(), false, actor.m_def->abilities.Has( 1 ) );
		um->RecreateView( &actor );
		if ( game.HasNamedHandlers( "ai_unit_action" ) ) {
			game.Trigger( GSE_CALL, "ai_unit_action", ARGS_F( &actor, destination ) {
				{ "unit_id", VALUE( gse::value::Int,, actor.m_id ) },
				{ "owner", VALUE( gse::value::Int,, actor.m_owner->GetIndex() ) },
				{ "action", VALUE( gse::value::String,, "move" ) },
				{ "x", VALUE( gse::value::Int,, destination->coord.x ) },
				{ "y", VALUE( gse::value::Int,, destination->coord.y ) },
			}; } );
		}
		if ( destination->features & map::tile::FEATURE_UNITY_POD ) {
			um->Trigger( GSE_CALL, "computer_pod_arrival", ARGS_F( &actor ) {
				{ "unit", actor.Wrap( GSE_CALL ) },
			}; } );
		}
	}
}

}
