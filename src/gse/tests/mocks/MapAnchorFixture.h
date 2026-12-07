#pragma once

#include "game/frontend/viewport/MapLabels.h"
#include <memory>
#include <string>

namespace gse::tests::mocks {
class MapAnchorFixture {
public:
	MapAnchorFixture();
	~MapAnchorFixture();
	std::array< game::frontend::viewport::PixelBox, 3 > Sample( int pitch, const std::string& name, const std::string& caption );

private:
	struct Assets;
	std::unique_ptr< Assets > m_assets;
};
}// namespace gse::tests::mocks
