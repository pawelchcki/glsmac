#include "Unit.h"

#include "game/backend/Player.h"
#include "game/backend/base/ProductionCost.h"
#include <limits>

namespace game::backend::base::production {

int64_t Unit::PopulationCost( const std::string& id ) {
	if ( id == "ColonyPod" ) { return 1; }
	if ( workshop::Catalog::Slot( id ) < 64 ) { return 0; }
	return id.ends_with( "/colony" ) ? 1 : 0;
}

Unit::Unit( const std::string& unit_id, int64_t cost, int64_t cost_rows, int64_t population_cost )
	: Production( PT_UNIT ), unit_id( unit_id ), cost( cost ), cost_rows( cost_rows ), population_cost( population_cost ) {
	if ( unit_id.empty() || cost <= 0 || cost_rows <= 0 || cost_rows > std::numeric_limits< int64_t >::max() / 10 || population_cost != PopulationCost( unit_id ) ) { THROW( "invalid land unit production recipe" ); }
}

int64_t Unit::GetMineralCost( const Game* game, const Player* player, bool prototype_facility ) const {
	const auto normal = DeclaredMineralCost( game, player, cost, cost_rows );
	const auto* row = player ? player->GetWorkshop().FindChoice( unit_id ) : nullptr;
	if ( !row || row->slot < 64 || row->prototyped || prototype_facility || player->GetDifficultyLevel() == "Citizen" ) { return normal; }
	if ( normal > std::numeric_limits< int64_t >::max() - normal / 2 ) { throw std::overflow_error( "Prototype mineral price overflow" ); }
	return normal + normal / 2;
}

void Unit::SerializeImpl( types::Buffer& buf ) const {
	buf.WriteString( unit_id ); buf.WriteInt( cost ); buf.WriteInt( cost_rows ); buf.WriteInt( population_cost );
}

const Production* const Unit::DeserializeImpl( types::Buffer& buf ) {
	const auto id = buf.ReadString(); const auto cost = buf.ReadInt();
	const auto rows = buf.ReadInt(); const auto population = buf.ReadInt();
	return new Unit( id, cost, rows, population );
}

}
