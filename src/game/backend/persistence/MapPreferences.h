#pragma once

#include "BrowserStorage.h"

#include <filesystem>
#include <fstream>
#include <stdexcept>

namespace game::backend::persistence {

// The title remembers the last confirmed choice. A new world starts with
// captions enabled. Older profiles have no marker and use that same default.
class MapPreferences {
public:
	explicit MapPreferences( const std::filesystem::path& prefix )
		: m_hidden( prefix / "hide-base-names" ) {}
	bool ShowBaseNames() const { return !std::filesystem::exists( m_hidden ); }
	bool ShowBaseNamesForWorld( bool restoring ) const { return !restoring || ShowBaseNames(); }
	void SetShowBaseNames( bool show ) const {
		if ( show ) { std::filesystem::remove( m_hidden ); }
		else {
			std::ofstream out( m_hidden, std::ios::app );
			if ( !out ) { throw std::runtime_error( "Could not save map preferences" ); }
		}
		SyncStorage();
	}

private:
	std::filesystem::path m_hidden;
};

}// namespace game::backend::persistence
