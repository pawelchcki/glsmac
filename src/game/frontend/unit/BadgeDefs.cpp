#include "BadgeDefs.h"

#include "engine/Engine.h"
#include "game/backend/map/Consts.h"
#include "game/frontend/sprite/InstancedSprite.h"
#include "game/frontend/sprite/InstancedSpriteManager.h"
#include "game/frontend/viewport/MapLabels.h"
#include "loader/texture/TextureLoader.h"
#include "scene/actor/Instanced.h"
#include "scene/actor/Sprite.h"
#include "types/texture/Texture.h"

namespace game {
namespace frontend {
namespace unit {

const BadgeDefs::consts_t BadgeDefs::s_consts = {};

BadgeDefs::BadgeDefs( sprite::InstancedSpriteManager* ism )
	: m_ism( ism ) {
	//
}

BadgeDefs::~BadgeDefs() {
	for ( const auto& [ key, highlight ] : m_scout_highlights ) {
		if ( highlight.sprite ) { m_ism->RemoveInstancedSpriteByKey( highlight.sprite->key ); }
	}
	for ( const auto& it : m_unitbadge_sprites ) {
		for ( const auto& it2 : it.second ) {
			m_ism->RemoveInstancedSpriteByKey( it2.second->key );
		}
	}
	if ( m_fake_badge ) {
		m_ism->RemoveInstancedSpriteByKey( m_fake_badge->key );
	}
	for ( const auto& it : m_healthbar_sprites ) {
		m_ism->RemoveInstancedSpriteByKey( it.second.instanced_sprite->key );
	}
	for ( const auto& it : m_healthbar_textures ) {
		delete it.second;
	}
}

sprite::InstancedSprite* BadgeDefs::GetScoutHighlight( const sprite::InstancedSprite& body, int pitch ) {
	const auto box = viewport::ScoutHighlightBox( pitch );
	const int w = box[ 2 ] - box[ 0 ], h = box[ 3 ] - box[ 1 ];
	if ( w <= 0 || h <= 0 ) { return nullptr; }
	const auto key = "ScoutHighlight_" + body.key + "_" + std::to_string( pitch );
	auto [ entry, inserted ] = m_scout_highlights.try_emplace( key );
	auto& highlight = entry->second;
	if ( !inserted ) { return highlight.sprite; }

	// Trim the transparent margin from this particular body/morale atlas cell.
	const auto* source = body.actor->GetSpriteActor()->GetTexture();
	if ( !source || body.xy.x > source->GetWidth() || body.wh.x > source->GetWidth() - body.xy.x || body.xy.y > source->GetHeight() || body.wh.y > source->GetHeight() - body.xy.y ) { return nullptr; }
	const auto opaque = [ & ]( unsigned x, unsigned y ) {
		return ( source->GetPixel( body.xy.x + x, body.xy.y + y ) >> 24 ) != 0;
	};
	unsigned left = body.wh.x, right = 0, top = body.wh.y, bottom = 0;
	for ( unsigned y = 0; y < body.wh.y; ++y ) {
		for ( unsigned x = 0; x < body.wh.x; ++x ) {
			if ( opaque( x, y ) ) {
				left = std::min( left, x );
				right = std::max( right, x + 1 );
				top = std::min( top, y );
				bottom = std::max( bottom, y + 1 );
			}
		}
	}
	if ( left >= right || top >= bottom ) { return nullptr; }

	// Map each opaque source pixel's footprint onto the lit box. This retains
	// narrow arms and legs even at pitches smaller than the source artwork.
	const unsigned sw = right - left, sh = bottom - top;
	const int stride = w + 2;
	std::vector< uint8_t > mask( stride * ( h + 2 ) );
	for ( unsigned y = 0; y < sh; ++y ) {
		for ( unsigned x = 0; x < sw; ++x ) {
			if ( !opaque( left + x, top + y ) ) { continue; }
			for ( unsigned row = y * h / sh; row < ( ( y + 1 ) * h + sh - 1 ) / sh; ++row ) {
				const auto start = mask.begin() + ( row + 1 ) * stride + 1;
				std::fill( start + x * w / sw, start + ( ( x + 1 ) * w + sw - 1 ) / sw, 1 );
			}
		}
	}
	highlight.texture = std::make_unique< types::texture::Texture >( key, w, h );
	highlight.texture->Clear();
	for ( int y = 0; y < h; ++y ) {
		for ( int x = 0; x < w; ++x ) {
			const int i = ( y + 1 ) * stride + x + 1;
			if ( mask[ i ] && !( mask[ i - 1 ] && mask[ i + 1 ] && mask[ i - stride ] && mask[ i + stride ] ) ) {
				highlight.texture->SetPixel( x, y, types::Color::RGBA( 255, 255, 255, 255 ) );
			}
		}
	}
	highlight.texture->FullUpdate();
	highlight.sprite = m_ism->GetInstancedSprite( key, highlight.texture.get(), { 0, 0 },
												  { unsigned( w ), unsigned( h ) }, { 0, 0 }, { float( w ) / pitch, 2.0f * h / pitch }, ZL_UNITS, 0.01f );
	highlight.sprite->actor->SetRenderFlags( scene::actor::Actor::RF_IGNORE_LIGHTING );
	return highlight.sprite;
}

const types::Vec3 BadgeDefs::GetBadgeCoords( const types::Vec3& unit_coords ) {
	return {
		unit_coords.x + backend::map::s_consts.tile.scale.x * s_consts.offset.x,
		unit_coords.y - backend::map::s_consts.tile.scale.y * s_consts.offset.y * backend::map::s_consts.sprite.y_scale,
		unit_coords.z
	};
}

const types::Vec3 BadgeDefs::GetBadgeHealthbarCoords( const types::Vec3& unit_coords ) {
	return {
		unit_coords.x + backend::map::s_consts.tile.scale.x * s_consts.healthbars.offset.x,
		unit_coords.y - backend::map::s_consts.tile.scale.y * s_consts.healthbars.offset.y * backend::map::s_consts.sprite.y_scale,
		unit_coords.z
	};
}

sprite::InstancedSprite* BadgeDefs::GetBadgeSprite( const badge_type_t badge_type, const backend::unit::morale_t morale ) {
	auto it1 = m_unitbadge_sprites.find( badge_type );
	if ( it1 == m_unitbadge_sprites.end() ) {
		it1 = m_unitbadge_sprites.insert(
			{
				badge_type,
				{}
			}
		).first;
	}
	auto it2 = it1->second.find( morale );
	if ( it2 == it1->second.end() ) {
		auto* texture = GetBadgesTexture();
		const auto w = s_consts.badges.width;
		const auto h = s_consts.badges.height;
		const auto m = s_consts.badges.margin;
		const uint32_t x = ( morale - backend::unit::MORALE_MIN ) * ( w + m ) + m;
		const uint32_t y = badge_type * ( h + m ) + m;

		// cut hole for healthbar
		texture->Fill(
			x + 6, y + 6, x + 7, y + 26, types::Color{
				0.0f,
				0.0f,
				0.0f,
				0.0f
			}
		);

		it2 = it1->second.insert(
			{
				morale,
				m_ism->GetInstancedSprite(
					"UnitBadge_" + std::to_string( badge_type ) + "_" + std::to_string( badge_type ),
					texture,
					{
						x,
						y,
					},
					{
						w,
						h,
					},
					{
						x + w / 2,
						y + h / 2,
					},
					{
						backend::map::s_consts.tile.scale.x * s_consts.scale.x,
						backend::map::s_consts.tile.scale.y * s_consts.scale.y * backend::map::s_consts.sprite.y_scale
					},
					ZL_UNITS,
					0.008f
				)
			}
		).first;
	}
	return it2->second;
}

sprite::InstancedSprite* BadgeDefs::GetFakeBadgeSprite() {
	if ( !m_fake_badge ) {
		m_fake_badge = m_ism->GetInstancedSprite(
			"UnitBadge_FAKE",
			GetBadgesTexture(),
			{
				21,
				5,
			},
			{
				3,
				17,
			},
			{
				22,
				12,
			},
			{
				backend::map::s_consts.tile.scale.x * s_consts.fake_badges.scale.x,
				backend::map::s_consts.tile.scale.y * s_consts.fake_badges.scale.y * backend::map::s_consts.sprite.y_scale
			},
			ZL_UNITS,
			0.002f
		);
	}
	return m_fake_badge;
}

sprite::Sprite* BadgeDefs::GetBadgeHealthbarSprite( const float health ) {
	const uint8_t step = round( health * ( s_consts.healthbars.resolution - 1 ) );
	auto it = m_healthbar_sprites.find( step );
	if ( it == m_healthbar_sprites.end() ) {

		const auto res = s_consts.healthbars.resolution;

		ASSERT( m_healthbar_textures.find( step ) == m_healthbar_textures.end(), "healthbar texture already exists" );
		auto* texture = m_healthbar_textures.insert(
			{
				step,
				new types::texture::Texture( "HealthBar_" + std::to_string( step ), 1, res, types::texture::TF_MIPMAPS )
			}
		).first->second;

		texture->Fill(
			0, 0, 0, step, {
				1.0f - health,
				health,
				0.0f,
				1.0f
			}
		);
		if ( step < res - 1 ) {
			texture->Fill(
				0, step + 1, 0, res - 1, types::Color{
					0.0f,
					0.0f,
					0.0f,
					1.0f
				}
			);
		}
		it = m_healthbar_sprites.insert(
			{
				step,
				{
					m_ism->GetInstancedSprite(
						"UnitBadge_Healthbar_" + std::to_string( step ),
						texture,
						{
							0,
							0,
						},
						{
							1,
							res,
						},
						{
							0,
							(unsigned int)res / 2,
						},
						{
							backend::map::s_consts.tile.scale.x * s_consts.healthbars.scale.x,
							backend::map::s_consts.tile.scale.y * s_consts.healthbars.scale.y * backend::map::s_consts.sprite.y_scale
						},
						ZL_UNITS,
						0.005f
					),
					1
				}
			}
		).first;
	}
	return &it->second;
}

const size_t BadgeDefs::GetBadgeBlinkInterval() const {
	return s_consts.blink.interval_ms;
}

const types::Vec3 BadgeDefs::GetFakeBadgeCoords( const types::Vec3& coords, const uint8_t offset ) const {
	return {
		coords.x + backend::map::s_consts.tile.scale.x * s_consts.fake_badges.offset.x + s_consts.fake_badges.step_x * offset,
		coords.y - backend::map::s_consts.tile.scale.y * s_consts.fake_badges.offset.y * backend::map::s_consts.sprite.y_scale,
		coords.z
	};
}

types::texture::Texture* BadgeDefs::GetBadgesTexture() {
	if ( !m_badges_texture ) {
		m_badges_texture = g_engine->GetTextureLoader()->LoadTexture( resource::PCX_FLAGS, types::texture::TF_MIPMAPS );
	}
	return m_badges_texture;
}

}
}
}
