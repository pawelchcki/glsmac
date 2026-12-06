#pragma once

#include "ui/PresentationTrace.h"
#include <string>

namespace game::frontend::media {

// The title can proceed even when the optional WVE resource is missing.
template< typename Lookup >
bool RequestOpeningMovie( bool skip_intro, bool legacy, Lookup&& lookup ) {
	if ( skip_intro || legacy ) { return false; }
	const std::string path = "movies/openingx.wve";
	PRESENTATION_EVENT( "media.lookup", path );
	const bool found = lookup( path );
	PRESENTATION_EVENT( "media.request", path, found ? "{\"found\":true}" : "{\"found\":false}" );
	return true;
}

}// namespace game::frontend::media
