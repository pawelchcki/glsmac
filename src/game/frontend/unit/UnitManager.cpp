#include "UnitManager.h"

#include <algorithm>

#include "Unit.h"
#include "UnitDef.h"
#include "SlotBadges.h"
#include "game/backend/unit/Def.h"
#include "game/frontend/Game.h"
#include "game/frontend/tile/TileManager.h"
#include "BadgeDefs.h"
#include "types/mesh/Rectangle.h"
#include "game/backend/Game.h"
#include "game/backend/unit/UnitManager.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/map/Map.h"

namespace game {
namespace frontend {
namespace unit {

UnitManager::UnitManager( Game* game )
	: m_game( game )
	, m_ism( game->GetISM() ) {
	NEW( m_badge_defs, BadgeDefs, m_ism );
}

bool UnitManager::Overview() const { return m_game->Overview(); }
int UnitManager::GetMapTilePitch() const { return m_game->GetMapTilePitch(); }

void UnitManager::RefreshZoomBadges() {
	for ( const auto& [ id, unit ] : m_units ) { unit->RefreshZoomBadge(); }
}

bool UnitManager::WholeUnitBlinks() const { return m_game->whole_unit_blinks; }

UnitManager::~UnitManager() {
	for ( const auto& it : m_units ) {
		delete it.second;
	}
	for ( const auto& it : m_unitdefs ) {
		delete it.second;
	}
	for ( const auto& it : m_slot_badges ) {
		delete it.second;
	}
	DELETE( m_badge_defs );
}

void UnitManager::Iterate() {
	if ( m_fresh_turn_selection && m_game->IsTurnActive() ) {
		m_fresh_turn_selection = false;
		m_selection.Reset();
		SelectNextUnitOrSwitchToTileSelection();
	}
	if ( m_selected_unit ) {
		m_selected_unit->Iterate();
	}
	auto it = m_moving_units.begin();
	while ( it != m_moving_units.end() ) {
		const auto& unit = it->first;
		if ( unit != m_selected_unit ) { // already iterated
			unit->Iterate();
		}
		if ( !unit->IsMoving() ) {
			const auto& tile = it->second.tile;
			if ( unit == m_selected_unit ) {
				m_game->SetSelectedTile( tile );
			}
			unit->SetTile( tile );
			m_game->RefreshSelectedTileIf( tile, m_selected_unit );
			m_game->SendAnimationFinished( it->second.animation_id );
			it = m_moving_units.erase( it );
		}
		else {
			it++;
		}
	}
}

Unit* UnitManager::GetUnitById( const size_t id ) const {
	const auto& it = m_units.find( id );
	return it != m_units.end()
		? it->second
		: nullptr;
}

void UnitManager::DefineUnit( const backend::unit::Def* def ) {
	ASSERT( m_unitdefs.find( def->m_id ) == m_unitdefs.end(), "unit def already exists" );

	Log( "Defining unit: " + def->m_id );

	m_unitdefs.insert(
		{
			def->m_id,
			new UnitDef(
				m_ism,
				def
			)
		}
	);
}

void UnitManager::UndefineUnit( const std::string& id ) {
	ASSERT( m_unitdefs.find( id ) != m_unitdefs.end(), "unit def not found" );

	Log( "Undefining unit: " + id );

	m_unitdefs.erase( id );
}

void UnitManager::SpawnUnit(
	const size_t unit_id,
	const std::string& unitdef_id,
	const size_t slot_index,
	const types::Vec2< size_t >& tile_coords,
	const types::Vec3& render_coords,
	const backend::unit::movement_t movement,
	const backend::unit::morale_t morale,
	const std::string& morale_string,
	const backend::unit::health_t health,
	const backend::unit::order_t order
) {

	ASSERT( m_unitdefs.find( unitdef_id ) != m_unitdefs.end(), "unitdef not found" );

	if ( m_units.find( unit_id ) != m_units.end() ) {
		// maybe unit was spawned, then despawned and then despawn rolled back
		return;
	}

	auto* unitdef = m_unitdefs.at( unitdef_id );
	auto* slot = m_game->GetSlot( slot_index );
	auto* tile = m_game->GetTM()->GetTile( tile_coords );

	auto* unit = m_units.insert(
		{
			unit_id,
			new Unit(
				this,
				m_badge_defs,
				unit_id,
				unitdef,
				slot,
				tile,
				{
					render_coords.x,
					render_coords.y,
					render_coords.z
				},
				slot_index == m_game->GetMySlotIndex(),
				movement,
				morale,
				morale_string,
				health,
				order
			)
		}
	).first->second;

	types::mesh::Rectangle* mesh = nullptr;
	types::texture::Texture* texture = nullptr;

	m_game->RenderTile( tile, m_selected_unit );

	if ( unit->IsActive() ) {
		AddSelectable( unit );
	}
}

void UnitManager::DespawnUnit( const size_t unit_id ) {
	const auto& it = m_units.find( unit_id );
	ASSERT( it != m_units.end(), "unit id not found" );

	auto* unit = it->second;
	const bool was_selected = m_selected_unit == unit;
	if ( was_selected ) {
		DeselectUnit();
	}
	if ( m_previously_deselected_unit == unit ) {
		m_previously_deselected_unit = nullptr;
	}

	// Replacement selection reads tile membership. Detach the removed unit
	// while it is alive so selection cannot pick its consumed backend id.
	m_units.erase( it );
	unit->GetTile()->RemoveUnit( unit );
	if ( unit->IsOwned() ) {
		RemoveSelectable( unit );
	}

	ASSERT( m_selected_unit != unit, "unit still selected" );
	delete unit;

	m_selection.Removed(
		unit_id, was_selected, GetSelectionCandidates(),
		[ this ]( size_t id ) {
			if ( m_game->IsTurnActive() && !m_fresh_turn_selection ) {
				SelectUnit( GetUnitById( id ), true );
				m_game->ScrollToTile( m_selected_unit->GetTile(), true );
			} else { m_game->SelectUnitOrSelectedTile( nullptr ); }
		},
		[ this ]() { m_game->SelectUnitOrSelectedTile( nullptr ); }
	);
	m_game->RefreshSelectedTile( m_selected_unit );
}

void UnitManager::RefreshUnit( Unit* unit ) {
	const auto was_active = unit->IsActive();
	UpdateSelectable( unit );
	m_game->RenderTile( unit->GetTile(), m_selected_unit );
	if ( m_selected_unit == unit && was_active ) {
		if ( !unit->IsActive() ) {
			SelectNextUnitOrSwitchToTileSelection();
		}
		else {
			unit->StartBadgeBlink();
		}
	}
	m_game->UpdateRelatedWidgets( ui::WT_UNIT_PREVIEW, unit->GetId(), unit );
}

void UnitManager::MoveUnit( Unit* unit, tile::Tile* dst_tile, const size_t animation_id ) {
	auto* src_tile = unit->GetTile();
	const auto& it = m_moving_units.find( unit );
	if ( it != m_moving_units.end() ) {
		const auto& tile = it->second.tile;
		if ( unit == m_selected_unit ) {
			m_game->SetSelectedTile( tile );
		}
		unit->SetTile( tile );
		m_game->RefreshSelectedTileIf( tile, m_selected_unit );
		m_game->SendAnimationFinished( it->second.animation_id );
		m_moving_units.erase( it );
	}
	m_moving_units.insert(
		{
			unit,
			{
				dst_tile,
				animation_id
			}
		}
	);
	src_tile->RemoveUnit( unit );
	m_game->RefreshSelectedTileIf( src_tile, m_selected_unit );
	m_game->SetSelectedTile( dst_tile );
	unit->MoveToTile( dst_tile );
}

Unit* UnitManager::GetSelectedUnit() const {
	return m_selected_unit;
}

void UnitManager::SelectUnit( Unit* unit, const bool actually_select_unit ) {
	Log( "Selecting unit " + std::to_string( unit->GetId() ) );
	//m_tile_at_query_purpose = backend::TQP_UNIT_SELECT; // ???
	m_game->DeselectTileOrUnit();
	if ( m_selected_unit != unit ) {

		unit->SetActiveOnTile();

		m_selected_unit = unit;
		m_selection.Focus( unit->GetId() );
		m_selected_unit->Show();

		m_game->SetSelectedTile( m_selected_unit->GetTile() );
		m_game->RefreshSelectedTile( m_selected_unit );
	}
	// Explicit owned-unit focus is independent of the automatic readiness
	// list. Activate can focus a held/exhausted unit without giving it moves.
	if ( actually_select_unit && m_selected_unit->IsOwned() && m_game->IsTurnActive() ) {
		m_fresh_turn_selection = false;
		auto* most_important_unit = m_game->GetSelectedTileMostImportantUnit();
		if ( most_important_unit && m_selected_unit != most_important_unit ) {
			most_important_unit->Hide();
		}
		if ( m_selected_unit->IsActive() ) { m_selected_unit->StartBadgeBlink(); }
		const auto id = m_selected_unit->GetId();
		Log( "Selected unit " + std::to_string( id ) );
		auto* game = m_game->GetGame();
		auto* const u = game->GetUM()->GetUnit( id );
		m_game->Trigger(
			game->GetMap(), "unit_preview", ARGS_F( &u ) {
				{
					"unit",
					u->Wrap( GSE_CALL )
				},
			}; }
		);
		m_game->Trigger(
			game, "unit_select", ARGS_F( &u ) {
				{
					"unit",
					u->Wrap( GSE_CALL )
				},
			}; }
		);
	}
}

void UnitManager::ChangeLocalSeat( size_t slot ) {
	DeselectUnit();
	m_previously_deselected_unit = nullptr;
	m_selectable_units.clear();
	m_selection.Reset();
	for ( const auto& [ id, unit ] : m_units ) {
		unit->RefreshOwnership( slot );
		if ( unit->IsActive() ) { m_selectable_units.push_back( unit ); }
	}
	m_fresh_turn_selection = false;
	SelectNextUnitMaybe();
}

void UnitManager::DeselectUnit() {
	m_previously_deselected_unit = m_selected_unit;
	if ( m_selected_unit ) {
		auto* most_important_unit = m_game->GetSelectedTileMostImportantUnit();
		if ( !most_important_unit || m_selected_unit == most_important_unit ) {
			m_selected_unit->StopBadgeBlink( true );
		}
		else if ( most_important_unit ) {
			m_selected_unit->Hide();
			most_important_unit->Show();
		}
		m_selected_unit = nullptr;
	}
	m_selection.Focus( std::nullopt );
}

Unit* UnitManager::GetPreviouslyDeselectedUnit() const {
	return m_previously_deselected_unit;
}

SlotBadges* UnitManager::GetSlotBadges( const size_t slot_index ) const {
	ASSERT( m_slot_badges.find( slot_index ) != m_slot_badges.end(), "slot unit badges for index " + std::to_string( slot_index ) + " not defined" );
	return m_slot_badges.at( slot_index );
}

void UnitManager::DefineSlotBadges( const size_t slot_index, const faction::Faction* faction ) {
	ASSERT( m_slot_badges.find( slot_index ) == m_slot_badges.end(), "slot unit badges for index " + std::to_string( slot_index ) + " already defined" );
	m_slot_badges.insert(
		{
			slot_index,
			new SlotBadges( m_badge_defs, m_ism, slot_index, faction )
		}
	);
}

const types::Vec3 UnitManager::GetCloserCoords( const types::Vec3& coords, const types::Vec3& ref_coords ) const {
	return m_game->GetCloserCoords( coords, ref_coords );
}

void UnitManager::AddSelectable( Unit* unit ) {
	const auto& it = std::find( m_selectable_units.begin(), m_selectable_units.end(), unit );
	if ( it == m_selectable_units.end() ) {
		const bool was_empty = m_selectable_units.empty();
		m_selectable_units.push_back( unit );
		if ( was_empty ) {
			SelectNextUnitMaybe();
		}
	}
}

void UnitManager::RemoveSelectable( Unit* unit ) {
	const auto& it = std::find( m_selectable_units.begin(), m_selectable_units.end(), unit );
	if ( it != m_selectable_units.end() ) {
		m_selectable_units.erase( it );
		if ( m_previously_deselected_unit == unit ) {
			m_previously_deselected_unit = nullptr;
		}
		if ( m_selected_unit == unit ) {
			SelectNextUnitOrSwitchToTileSelection();
		}
	}
}

void UnitManager::UpdateSelectable( Unit* unit ) {
	if ( unit->IsOwned() ) {
		if ( unit->IsActive() ) {
			AddSelectable( unit );
		}
		else {
			// Removal advances selection only when the unit was previously in
			// the readiness list. Keep explicit exhausted-unit focus when an
			// update leaves that unit inactive and outside the list.
			RemoveSelectable( unit );
		}
	}
}

SelectionController::Candidates UnitManager::GetSelectionCandidates() const {
	SelectionController::Candidates candidates;
	for ( const auto& entry : m_units ) {
		auto* unit = entry.second; const auto& coords = unit->GetTile()->GetCoords();
		candidates.push_back( { unit->GetId(), unit->IsOwned() && unit->IsActive(), (int)coords.x, (int)coords.y } );
	}
	return candidates;
}

Unit* UnitManager::GetNextSelectable( bool wait ) {
	const auto next = m_selection.Next( GetSelectionCandidates(), wait );
	return next ? GetUnitById( *next ) : nullptr;
}

void UnitManager::WaitForNextUnit() {
	if ( !m_game->IsTurnActive() || m_fresh_turn_selection ) { return; }
	m_selection.Navigate(
		GetSelectionCandidates(),
		[ this ]( size_t id ) {
			SelectUnit( GetUnitById( id ), true );
			m_game->ScrollToTile( m_selected_unit->GetTile(), true );
		},
		[ this ]() { m_game->SelectSelectedTile(); }
	);
}

void UnitManager::ChangeLocalSeat() {
	ResetSelectionCycle();
	DeselectUnit();
	m_previously_deselected_unit = nullptr;
	m_selectable_units.clear();
	for ( auto& [ id, unit ] : m_units ) {
		unit->RefreshOwnership( m_game->GetMySlotIndex() );
	}
}

void UnitManager::ResetSelectionCycle() { m_selection.Reset(); m_fresh_turn_selection = true; }

const bool UnitManager::SelectNextUnitMaybe( bool wait ) {
	if ( !m_game->IsTurnActive() || m_fresh_turn_selection ) {
		return false;
	}
	auto* selected_unit = GetNextSelectable( wait );
	if ( selected_unit ) {
		SelectUnit( selected_unit, true );
		m_game->ScrollToTile( m_selected_unit->GetTile(), true );
		return true;
	}
	else {
		DeselectUnit();
		return false;
	}
}

void UnitManager::SelectNextUnitOrSwitchToTileSelection() {
	if ( !SelectNextUnitMaybe() ) {
		m_game->SelectUnitOrSelectedTile( m_selected_unit );
		m_selected_unit = nullptr;
	}
}

}
}
}
