#pragma once

#include <array>
#include <filesystem>
#include <string>

#include "game/backend/technology/Research.h"
#include "util/random/Types.h"

namespace game::backend {
class Game;

namespace persistence {

// Each section owns bytes from the corresponding native manager's codec.
// A reader can inspect a file independently of any running Game.
struct SavedWorld {
	std::string state, local_settings, slots, terrain, resources, units, bases, technologies, research;
	std::array< bool, technology::Research::PLAYERS > completed{};
	util::random::state_t random{};
	uint32_t turn = 0;
	std::string difficulty;

	static SavedWorld Capture( Game& game );
	static SavedWorld Read( const std::filesystem::path& directory, const std::string& filename );
	void Write( const std::filesystem::path& directory, const std::string& filename, bool overwrite ) const;

	static std::string Filename( std::string name );
	static std::filesystem::path Directory();
	static bool Exists( const std::filesystem::path& directory, const std::string& filename );
};

}
}
