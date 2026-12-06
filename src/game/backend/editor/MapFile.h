#pragma once

#include <filesystem>
#include <map>
#include <string>

namespace game::backend::editor {

// Values are resolved local files. When an installed map and an editor export
// share a name, the user's export takes precedence.
std::map< std::string, std::filesystem::path > MapFiles();

}// namespace game::backend::editor
