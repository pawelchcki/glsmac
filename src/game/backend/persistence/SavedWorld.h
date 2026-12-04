#pragma once

#include "gse/Value.h"
#include <array>
#include <filesystem>
#include <string>
#include <vector>

#include "game/backend/technology/Research.h"
#include "util/random/Types.h"

namespace game::backend {
class Game;
class State;

namespace persistence {

// Each section owns bytes from the corresponding native manager's codec.
// A reader can inspect a file independently of any running Game.
struct SavedWorld {
	std::string state, local_settings, slots, terrain, resources, units, bases, technologies, research;
	std::array< bool, technology::Research::PLAYERS > completed{};
	util::random::state_t random{};
	uint32_t turn = 0;
	std::string recipient;
	uint32_t seat = 0;
	std::array< std::string, 2 > seat_passwords{};
	bool technologies_initialized = false;
	std::string foreign_affairs;
	bool IsHotseat() const { return !recipient.empty() || !hotseat.empty(); }
	static std::vector< std::string > HotseatFiles();
	int32_t year_offset = 0;
	std::string difficulty, leader, diplomacy, council, shared_tiles, scenario_settings, victory, hotseat, campaign;
	// Untagged v1 archives use the candidate's legacy profile.
	std::string edition = "candidate";
	void RequireCompatible( const std::string& target ) const;
	bool autosave = true, auto_end_turn = false;
	enum class Kind { Manual,
					  Automatic,
					  Scenario };
	void RestoreRoster( State& target ) const;
	void RestoreSeat( Game& game ) const;
	void ValidateForLoad( GSE_CALLABLE, Game& current ) const;
	void RestoreActors( GSE_CALLABLE, Game& game ) const;
	void RestoreProgress( GSE_CALLABLE, Game& game ) const;
	void RotateAutosaves( const std::filesystem::path& directory ) const;
	static std::vector< std::string > List( Kind kind );
	static std::filesystem::path Directory( Kind kind = Kind::Manual );

	static SavedWorld WithMap( Game& game, const std::string& path );
	static SavedWorld Capture( Game& game );
	static SavedWorld Read( const std::filesystem::path& directory, const std::string& filename, Kind kind = Kind::Manual );
	void Write( const std::filesystem::path& directory, const std::string& filename, bool overwrite, Kind kind = Kind::Manual ) const;

	static std::string Filename( std::string name, Kind kind = Kind::Manual );
	static bool Exists( const std::filesystem::path& directory, const std::string& filename );

private:
	void WriteTemporaryFile( const std::filesystem::path& path ) const;
};

}// namespace persistence
}// namespace game::backend
