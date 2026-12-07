#pragma once

#include <string>
#include <string_view>

namespace game::backend {
class Game;
namespace slot {
class Slot;
}
namespace base {
class Base;
bool IsSecretProject( std::string_view id );
const Base* ProjectCity( const Game* game, const std::string& id );
bool HasFactionProject( const Game* game, const slot::Slot* faction, const std::string& id );
bool CanBuildProject( const Game* game, const std::string& id );
}// namespace base
}// namespace game::backend
