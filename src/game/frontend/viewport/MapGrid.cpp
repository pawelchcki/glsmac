#include "MapGrid.h"
#include "engine/Engine.h"
#include "game/frontend/actor/Actor.h"
#include "game/frontend/base/Base.h"
#include "game/frontend/tile/TileManager.h"
#include "loader/texture/TextureLoader.h"
#include "types/mesh/Render.h"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <set>

namespace game::frontend::viewport {

actor::Actor* CreateMapGrid( tile::TileManager& tiles, std::size_t width, std::size_t height,
							 const std::vector< std::size_t >& known, bool regular, bool ocean, bool bases, int pitch ) {
	std::set< std::size_t > worked_area;
	auto lookup = [ & ]( std::size_t i ) {
		const auto y = i / ( width / 2 );
		return tiles.GetTile( 2 * ( i % ( width / 2 ) ) + ( y % 2 ), y );
	};
	if ( bases ) {
		for ( const auto index : known ) {
			if ( index >= width / 2 * height ) { continue; }
			auto* tile = lookup( index );
			if ( !tile->GetBase() || !tile->GetBase()->IsOwned() ) { continue; }
			const auto center = tile->GetCoords();
			for ( int dy = -3; dy <= 3; ++dy ) {
				const int y = int( center.y ) + dy;
				if ( y < 0 || y >= int( height ) ) { continue; }
				for ( int dx = -3; dx <= 3; ++dx ) {
					if ( ( dx + dy ) % 2 || std::abs( dx ) + std::abs( dy ) > 4 ) { continue; }
					const auto x = ( int( center.x ) + dx + int( width ) ) % int( width );
					worked_area.insert( std::size_t( y ) * ( width / 2 ) + x / 2 );
				}
			}
		}
	}
	struct Edge {
		types::Vec3 a, b, center;
		bool city;
	};
	std::vector< Edge > edges;
	for ( const auto index : known ) {
		if ( index >= width / 2 * height ) { continue; }
		auto* tile = lookup( index );
		const auto coords = tile->GetCoords();
		const auto& v = tile->GetRenderData().selection_coords;
		const std::array corners{ v.left, v.top, v.right, v.bottom };
		constexpr std::array dx{ -1, 1, 1, -1 }, dy{ -1, -1, 1, 1 };
		for ( int side = 0; side < 4; ++side ) {
			const auto y = int( coords.y ) + dy[ side ];
			const auto x = ( int( coords.x ) + dx[ side ] + int( width ) ) % int( width );
			const bool border = worked_area.contains( index ) && ( y < 0 || y >= int( height ) || !worked_area.contains( std::size_t( y ) * ( width / 2 ) + x / 2 ) );
			if ( border || ( regular && ( ocean || !tile->IsWater() ) ) ) {
				edges.push_back( { corners[ side ], corners[ ( side + 1 ) % 4 ], v.center, border } );
			}
		}
	}
	if ( edges.empty() ) { return nullptr; }
	auto* mesh = new types::mesh::Render( edges.size() * 4, edges.size() * 2 );
	for ( const auto& edge : edges ) {
		const types::Color::color_t color = edge.city ? types::Color::color_t{ 1, 0, 0, 1 } : types::Color::color_t{ 0.25f, 0.28f, 0.2f, 1 };
		const float inset = 2.0f / pitch;
		const auto a = mesh->AddVertex( edge.a, {}, color );
		const auto b = mesh->AddVertex( edge.b, {}, color );
		const auto c = mesh->AddVertex( edge.b + ( edge.center - edge.b ) * inset, {}, color );
		const auto d = mesh->AddVertex( edge.a + ( edge.center - edge.a ) * inset, {}, color );
		mesh->AddSurface( { a, b, c } );
		mesh->AddSurface( { a, c, d } );
	}
	mesh->Finalize();
	auto* actor = new actor::Actor( "Map grid" );
	actor->SetMesh( mesh );
	actor->SetTexture( g_engine->GetTextureLoader()->GetColorTexture( types::Color( 1.0f, 1.0f, 1.0f ) ) );
	actor->SetRenderFlags( actor->RF_IGNORE_LIGHTING | actor->RF_IGNORE_DEPTH );
	return actor;
}
}// namespace game::frontend::viewport
