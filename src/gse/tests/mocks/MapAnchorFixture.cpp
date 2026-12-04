#include "MapAnchorFixture.h"

#include "game/frontend/sprite/InstancedSpriteManager.h"
#include "game/frontend/text/InstancedFont.h"
#include "game/frontend/text/InstancedText.h"
#include "game/frontend/unit/BadgeDefs.h"
#include "game/frontend/viewport/MapSprite.h"
#include "loader/font/FreeType.h"
#include "scene/Scene.h"
#include "scene/actor/Instanced.h"
#include "scene/actor/Sprite.h"
#include "types/texture/Texture.h"

namespace gse::tests::mocks {
namespace {
using namespace game::frontend;

// Sample atlas alpha at screen pixel centers across the submitted sprite
// instances. Only the local tile layer is rasterized (no window or HUD).
viewport::PixelBox InkBounds( scene::Scene& scene, int pitch ) {
	viewport::PixelBox bounds{};
	bool found = false;
	scene.WithActors( [ & ]( const auto& actors ) {
		for ( auto* actor : actors ) {
			auto* group = static_cast< scene::actor::Instanced* >( actor );
			auto* sprite = group->GetSpriteActor();
			const auto size = sprite->GetDimensions();
			const auto uv = sprite->GetTexCoords();
			const auto* atlas = sprite->GetTexture();
			scene::actor::Instanced::matrices_t instances;
			group->GenerateInstanceMatrices( &instances, nullptr );
			for ( const auto& matrix : instances ) {
				const types::Vec3 p{ matrix.m[ 0 ][ 3 ], matrix.m[ 1 ][ 3 ], matrix.m[ 2 ][ 3 ] };
				const float width = size.x * pitch, height = size.y * pitch / 2;
				const float left = p.x * pitch - width / 2;
				const float top = -( p.y + p.z ) * pitch / 2 - height / 2;
				for ( int y = std::ceil( top - 0.5f ); y + 0.5f < top + height; ++y ) {
					const auto ty = ( uv.first.y + ( uv.second.y - uv.first.y ) * ( y + 0.5f - top ) / height ) * atlas->GetHeight();
					for ( int x = std::ceil( left - 0.5f ); x + 0.5f < left + width; ++x ) {
						const auto tx = ( uv.first.x + ( uv.second.x - uv.first.x ) * ( x + 0.5f - left ) / width ) * atlas->GetWidth();
						if ( atlas->GetPixel( tx, ty ) >> 24 ) {
							if ( !found ) {
								bounds = { x, y, x + 1, y + 1 };
								found = true;
							}
							else { bounds = { std::min( bounds[ 0 ], x ), std::min( bounds[ 1 ], y ),
											  std::max( bounds[ 2 ], x + 1 ), std::max( bounds[ 3 ], y + 1 ) }; }
						}
					}
				}
			}
		}
	} );
	return bounds;
}

}// namespace

// Keep the rasterized font and cached sprites alive across inputs. Only the
// current layer's instances are submitted while its pixels are measured.
struct MapAnchorFixture::Assets {
	loader::font::FreeType fonts;
	scene::Scene scene{ "Map anchors", scene::SCENE_TYPE_WORLD };
	types::texture::Texture atlas{ "Scout fixture", 5, 6 };
	sprite::InstancedSpriteManager sprites{ &scene };
	unit::BadgeDefs badges{ &sprites };
	std::unique_ptr< text::InstancedFont > font;
	sprite::InstancedSprite* scout;

	Assets() {
		fonts.Start();
		font = std::make_unique< text::InstancedFont >( &sprites, fonts.GetBuiltinFont( 48 ) );
		fonts.Stop();
		atlas.Clear();
		atlas.Fill( 2, 1, 2, 4, { 1, 1, 1, 1 } );
		atlas.Fill( 1, 2, 3, 2, { 1, 1, 1, 1 } );
		scout = sprites.GetInstancedSprite( "Scout fixture", &atlas, { 0, 0 }, { 5, 6 }, { 2, 3 }, { 1, 1 }, ZL_UNITS );
	}

	viewport::PixelBox Caption( int pitch, const std::string& text, bool production ) {
		text::InstancedText label( text, font.get(), { 1, 1, 1, 1 }, { 0, 0, 0, 1 } );
		label.ShowCaption( {}, pitch, production );
		return InkBounds( scene, pitch );
	}

	viewport::PixelBox Scout( int pitch ) {
		auto* highlight = badges.GetScoutHighlight( *scout, pitch );
		if ( !highlight ) { return InkBounds( scene, pitch ); }
		const auto& pivot = highlight->actor->GetSpriteActor()->GetDstOffsets();
		const auto id = highlight->actor->AddInstance( viewport::MapSpriteCenter( {}, viewport::ScoutHighlightBox( pitch ), pitch, pivot ) );
		const auto box = InkBounds( scene, pitch );
		highlight->actor->RemoveInstance( id );
		return box;
	}
};

MapAnchorFixture::MapAnchorFixture() = default;
MapAnchorFixture::~MapAnchorFixture() = default;

std::array< viewport::PixelBox, 3 > MapAnchorFixture::Sample( int pitch, const std::string& name, const std::string& caption ) {
	if ( !m_assets ) { m_assets = std::make_unique< Assets >(); }
	return { m_assets->Caption( pitch, name, false ), m_assets->Caption( pitch, caption, true ), m_assets->Scout( pitch ) };
}
}// namespace gse::tests::mocks
