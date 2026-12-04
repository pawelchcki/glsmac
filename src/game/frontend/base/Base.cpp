#include "Base.h"

#include "game/frontend/Game.h"
#include "game/frontend/faction/Faction.h"
#include "game/frontend/tile/Tile.h"
#include "game/frontend/Slot.h"
#include "game/frontend/sprite/Sprite.h"
#include "game/frontend/sprite/InstancedSprite.h"
#include "game/frontend/text/InstancedText.h"
#include "game/frontend/text/InstancedTextManager.h"
#include <memory>
#include "scene/actor/Instanced.h"
#include "types/mesh/Rectangle.h"
#include "scene/actor/Sprite.h"
#include "types/texture/Texture.h"
#include "BaseManager.h"
#include "SlotBadges.h"

namespace game {
namespace frontend {
namespace base {

static const std::vector< uint8_t > s_base_render_population_thresholds = {
	1,
	4,
	8,
	15,
};

Base::Base(
	BaseManager* bm,
	const size_t id,
	const std::string& name,
	Slot* slot,
	tile::Tile* tile,
	const bool is_owned,
	const types::Vec3& render_coords,
	text::InstancedText* render_name_sprite
)
	: TileObject( TOT_BASE, tile )
	, m_bm( bm )
	, m_id( id )
	, m_name( name )
	, m_faction( slot->GetFaction() )
	, m_render(
		{
			render_coords,
			nullptr,
			render_name_sprite,
			false,
			0,
		}
	)
	, m_is_owned( is_owned )
	, m_is_guarded( !m_tile->GetUnits().empty() )
	, m_slot_badges( m_bm->GetSlotBadges( slot->GetIndex() ) ) {
	UpdateMeshTex( m_render_data.base, GetSprite()->instanced_sprite );
	m_render.badge.def = m_slot_badges->GetBaseBadgeSprite( m_render.badge.pops_count, m_is_guarded );
	UpdateMeshTex( m_render_data.badge, m_render.badge.def->instanced_sprite );
	m_tile->SetBase( this );
}

Base::~Base() {
	Hide();
	m_tile->UnsetBase( this );
	delete m_render.name_sprite;
	if ( m_render_data.base.mesh ) {
		DELETE( m_render_data.base.mesh );
	}
	if ( m_render_data.badge.mesh ) {
		DELETE( m_render_data.badge.mesh );
	}
}

const size_t Base::GetId() const {
	return m_id;
}

const std::string& Base::GetName() const {
	return m_name;
}

void Base::SetName( const std::string& name ) {
	if ( m_name != name ) {
		std::string next_name = name;
		auto replacement = std::unique_ptr< text::InstancedText >( m_bm->m_game->GetITM()->CreateInstancedText( name, m_bm->m_name_font, m_faction->m_colors.text, m_faction->m_colors.text_shadow ) );
		if ( m_render.is_rendered ) {
		const bool overview = m_bm->m_game->Overview();
		auto* sprite = overview ? m_faction->GetOverviewMarker() : GetSprite();
		if ( m_render.sprite != sprite ) {
			if ( m_render.sprite ) { m_render.sprite->instanced_sprite->actor->RemoveInstance( m_render.instance_id ); }
			m_render.sprite = sprite;
			m_render.instance_id = sprite->next_instance_id++;
		}
		sprite->instanced_sprite->actor->SetInstance( m_render.instance_id, m_render.coords );
		if ( overview ) { HideBadge(); }
		else { ShowBadge(); }
	}
	if ( m_render.is_rendered && m_bm->m_game->ShowBaseNames() ) { replacement->ShowAt( { m_render.coords.x, m_render.coords.y - 0.25f, m_render.coords.z - 0.25f } ); }
		m_name.swap( next_name );
		auto* previous = m_render.name_sprite; m_render.name_sprite = replacement.release(); delete previous;
	}
}

faction::Faction* const Base::GetFaction() const {
	return m_faction;
}

const bool Base::IsOwned() const {
	return m_is_owned;
}

tile::Tile* Base::GetTile() const {
	return m_tile;
}

sprite::Sprite* Base::GetSprite() const {
	uint8_t size = 0;
	const auto population = m_pops.size();
	for ( uint8_t i = 0 ; i < s_base_render_population_thresholds.size() ; i++ ) {
		if ( s_base_render_population_thresholds.at( i ) > population ) {
			break;
		}
		size = i;
	}
	return m_faction->GetBaseSprite( m_tile->IsWater(), size, 0 ); // TODO: perimeter
}

void Base::Show() {
	if ( !m_render.is_rendered ) {

		if ( m_render.badge.pops_count != m_pops.size() ) {
			m_render.badge.pops_count = m_pops.size();
			UpdateMeshTex( m_render_data.base, GetSprite()->instanced_sprite );
			m_render.badge.def = m_slot_badges->GetBaseBadgeSprite( m_render.badge.pops_count, m_is_guarded );
			UpdateMeshTex( m_render_data.badge, m_render.badge.def->instanced_sprite );
		}

		m_render.is_rendered = true;
		RefreshMapAppearance();
	}
}

void Base::SetProductionCaption( const std::string& caption ) {
	if ( !m_is_owned || caption.empty() ) { m_production_sprite.reset(); return; }
	if ( m_production_sprite && m_production_sprite->GetText() == caption ) { return; }
	m_production_sprite.reset( m_bm->m_game->GetITM()->CreateInstancedText( caption, m_bm->m_name_font, m_faction->m_colors.text, m_faction->m_colors.text_shadow ) );
	RefreshMapAppearance();
}

void Base::RefreshMapAppearance() {
	if ( m_render.is_rendered && m_bm->m_game->ShowBaseNames() ) {
		const auto& c = m_render.coords;
		m_render.name_sprite->ShowAt( { c.x, c.y - 0.25f, c.z - 0.25f } );
		if ( m_production_sprite && m_bm->m_game->production_captions ) {
			m_production_sprite->ShowAt( { c.x, c.y - 0.40f, c.z - 0.40f } );
		} else if ( m_production_sprite ) { m_production_sprite->Hide(); }
	} else {
		m_render.name_sprite->Hide();
		if ( m_production_sprite ) { m_production_sprite->Hide(); }
	}
}

void Base::Hide() {
	if ( m_render.is_rendered ) {
		m_render.sprite->instanced_sprite->actor->RemoveInstance( m_render.instance_id );
		m_render.name_sprite->Hide();
		if ( m_production_sprite ) { m_production_sprite->Hide(); }
		HideBadge();
		m_render.is_rendered = false;
	}
}

void Base::Update() {
	const auto is_guarded = !m_tile->GetUnits().empty();
	if ( is_guarded != m_is_guarded ) {
		if ( m_render.is_rendered ) {
			HideBadge();
			m_render.badge.instance_id = 0;
		}
		m_is_guarded = is_guarded;
		m_render.badge.def = m_slot_badges->GetBaseBadgeSprite( m_pops.size(), m_is_guarded );
		UpdateMeshTex( m_render_data.badge, m_render.badge.def->instanced_sprite );
		if ( m_render.is_rendered ) {
			ShowBadge();
		}
	}
}

const Base::render_data_t& Base::GetRenderData() const {
	return m_render_data;
}

const Base::pops_t& Base::GetPops() const {
	return m_pops;
}

void Base::SetPops( const pops_t& pops ) {
	m_pops = pops; // can be optimized if needed
}

void Base::SetRenderCoords( const types::Vec3& coords ) {
	Hide();
	m_render.coords = coords;
	Show();
}

void Base::ShowBadge() {
	if ( m_bm->m_game->Overview() ) { return; }
	if ( !m_render.badge.instance_id ) {
		m_render.badge.instance_id = m_render.badge.def->next_instance_id++;
	}
	m_render.badge.def->instanced_sprite->actor->SetInstance( m_render.badge.instance_id, SlotBadges::GetBadgeCoords( m_render.coords ) );
}

void Base::HideBadge() {
	m_render.badge.def->instanced_sprite->actor->RemoveInstance( m_render.badge.instance_id );
}

void Base::UpdateMeshTex( meshtex_t& meshtex, const sprite::InstancedSprite* sprite ) {
	auto* texture = sprite->actor->GetSpriteActor()->GetTexture();
	NEWV( mesh, types::mesh::Rectangle );
	mesh->SetCoords(
		{
			0.0f,
			0.0f
		},
		{
			1.0f,
			1.0f
		},
		{
			sprite->xy.x,
			sprite->xy.y
		},
		{
			sprite->xy.x + sprite->wh.x,
			sprite->xy.y + sprite->wh.y
		},
		{
			texture->GetWidth(),
			texture->GetHeight()
		},
		0.8f
	);
	if ( meshtex.mesh ) {
		DELETE( meshtex.mesh );
	}
	meshtex.mesh = mesh->ToRenderMesh();
	meshtex.texture = texture;
}

}
}
}
