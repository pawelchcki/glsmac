#pragma once

namespace game {
namespace backend {

// TODO: get rid of this
enum tile_query_purpose_t {
	TQP_NONE,
	TQP_TILE_SELECT,
	TQP_UNIT_SELECT,
	TQP_OBJECT_SELECT, // unit or base
	TQP_UNIT_CONTEXT,
	TQP_ORDER_START,
	TQP_ORDER_PREVIEW,
	TQP_ORDER_WAYPOINT,
	TQP_ORDER_RELEASE,
};

}
}
