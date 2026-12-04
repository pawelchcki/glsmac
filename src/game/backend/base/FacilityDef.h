#pragma once

#include <string>
#include <vector>

#include "RenderInfo.h"
#include "types/Buffer.h"

namespace game {
namespace backend {

class Game;
class Player;
namespace base {

class FacilityDef {
public:

	FacilityDef(
		const std::string& id,
		const std::string& name,
		const std::string& description,
		const size_t cost,
		const RenderInfo& render_info,
		const int64_t cost_rows = 0,
		int64_t maintenance = 0, int prerequisite = -1, std::vector< std::string > grants = {}
	);
	virtual ~FacilityDef() = default;

	const std::string m_id;
	const std::string m_name;
	const std::string m_description;
	const size_t m_cost; // explicit mineral fallback
	const int64_t m_cost_rows; // optional declared row units, never inferred
	const RenderInfo m_render_info;
	const int64_t m_maintenance;
	const int m_prerequisite;
	const std::vector< std::string > m_grants;
	bool GrantedTo( const Player* player ) const;
	bool IsAvailable( const Game* game, const Player* player ) const;

	int64_t GetMineralCost( const Game* game, const Player* player ) const;

	const std::string ToString( const std::string& prefix = "" ) const;

	static const types::Buffer Serialize( const FacilityDef* def );
	static FacilityDef* Deserialize( types::Buffer& buf );

};

}
}
}
