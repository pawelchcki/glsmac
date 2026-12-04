#pragma once

#include <array>
#include <string>
#include <vector>

namespace types {
class Buffer;
}
namespace game::backend::base {
struct QueueTemplate {
	std::string name, active;
	std::vector< std::string > waiting;
	bool operator==( const QueueTemplate& ) const = default;
};
using QueueTemplates = std::array< QueueTemplate, 8 >;
void WriteQueueTemplates( types::Buffer& buffer, const QueueTemplates& slots );
QueueTemplates ReadQueueTemplates( types::Buffer& buffer );
}// namespace game::backend::base
