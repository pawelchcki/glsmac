// A separate invocation for each cold title / load / fresh world readback.
// Browser IndexedDB is outside this host profile test. Native streams close
// before the process exits, just as on the desktop frontend.
#include "game/backend/persistence/MapPreferences.h"

#include <iostream>
#include <string_view>

namespace game::backend::persistence {
void SyncStorage() {}
}// namespace game::backend::persistence

int main( int argc, char** argv ) {
	if ( argc != 3 ) { return 2; }
	const game::backend::persistence::MapPreferences preferences( argv[ 1 ] );
	const std::string_view action( argv[ 2 ] );
	if ( action == "hide" ) { preferences.SetShowBaseNames( false ); }
	else if ( action == "title" ) { std::cout << preferences.ShowBaseNames(); }
	else if ( action == "load" || action == "new" ) { std::cout << preferences.ShowBaseNamesForWorld( action == "load" ); }
	else { return 2; }
}
