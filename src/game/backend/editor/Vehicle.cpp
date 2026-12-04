#include "game/backend/unit/Unit.h"

#include <algorithm>
#include <cmath>

#include "game/backend/Game.h"
#include "game/backend/State.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Int.h"
#include "gse/value/Object.h"

namespace game::backend::unit {

namespace {

int64_t Damage( health_t health, int64_t excess ) {
	return std::max( 0L, std::lround( ( 1 - health ) * 10 ) ) + ( health == 0 ? excess : 0 );
}

int64_t Spent( movement_t allowance, movement_t remaining, int64_t excess ) {
	return std::max( 0L, std::lround( ( allowance - remaining ) * 3 ) ) + ( remaining == 0 ? excess : 0 );
}

}// namespace

gse::Value* Unit::EditorData( GSE_CALLABLE ) const {
	CheckLive( GSE_CALL );
	const auto allowance = static_cast< const StaticDef* >( m_def )->m_movement_per_turn;
	return VALUE( gse::value::Object, , GSE_CALL_NOGC, {
														   { "damage", VALUE( gse::value::Int, , Damage( m_health, m_excess_damage ) ) },
														   { "moves", VALUE( gse::value::Int, , Spent( allowance, m_movement, m_excess_moves ) ) },
														   { "lurking", VALUE( gse::value::Int, , m_lurking_turns ) },
														   { "flags", VALUE( gse::value::Int, , m_editor_flags | ( m_monolith_upgrade ? 64 : 0 ) ) },
														   { "morale", VALUE( gse::value::Int, , m_morale ) },
														   { "owner", VALUE( gse::value::Int, , m_owner->GetIndex() ) },
													   } );
}

void Unit::AdvanceEditorCountdown() {
	m_excess_moves = 0;
	if ( ( m_editor_flags & 16 ) && m_lurking_turns > 0 && --m_lurking_turns == 0 ) {
		m_editor_flags &= ~16;
	}
}

int64_t Unit::EditVehicle( GSE_CALLABLE, const gse::value::object_properties_t& draft ) {
	CheckLive( GSE_CALL );
	m_um->m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	N_ARGS
	N_GETPROP( damage, draft, "damage", Int );
	N_GETPROP( moves, draft, "moves", Int );
	N_GETPROP( lurking, draft, "lurking", Int );
	N_GETPROP( flags, draft, "flags", Int );
	N_GETPROP( morale, draft, "morale", Int );
	N_GETPROP( owner, draft, "owner", Int );
	const auto& slots = m_um->m_game->GetState()->m_slots->GetSlots();
	if ( draft.size() != 6 || damage < 0 || damage > 32767 || moves < 0 || moves > 32767 || lurking < 0 || lurking > 32767 || flags < 0 || flags > 127 || morale < MORALE_MIN || morale > MORALE_MAX || owner < 0 || static_cast< size_t >( owner ) >= slots.size() || slots[ owner ].GetState() != slot::Slot::SS_PLAYER || m_owner->GetIndex() == PLANET_OWNER || m_tile->IsLocked() || ( static_cast< size_t >( owner ) != m_owner->GetIndex() && !CanTransfer() ) ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Invalid vehicle edit or recipient" );
	}
	auto receipt = std::make_unique< EditorReceipt >();
	receipt->flags = m_editor_flags;
	receipt->lurking = m_lurking_turns;
	receipt->damage = m_excess_damage;
	receipt->moves = m_excess_moves;
	receipt->health = m_health;
	receipt->movement = m_movement;
	receipt->morale = m_morale;
	receipt->moved = m_moved_this_turn;
	receipt->upgraded = m_monolith_upgrade;
	receipt->home = m_terraform_home;
	receipt->owner = m_owner;
	receipt->turn = m_um->m_game->GetTurnId();
	const auto allowance = static_cast< const StaticDef* >( m_def )->m_movement_per_turn;
	// Unchanged form values must preserve native combat and movement fractions.
	if ( damage != Damage( m_health, m_excess_damage ) ) {
		m_health = std::max( 0.0f, ( 10 - damage ) / 10.0f );
		m_excess_damage = std::max< int64_t >( 0, damage - 10 );
	}
	if ( moves != Spent( allowance, m_movement, m_excess_moves ) ) {
		m_movement = std::max( 0.0f, allowance - moves / 3.0f );
		m_moved_this_turn = moves != 0;
		m_excess_moves = std::max< int64_t >( 0, moves - std::lround( allowance * 3 ) );
	}
	m_lurking_turns = static_cast< uint8_t >( lurking );
	m_editor_flags = flags & 63;
	m_monolith_upgrade = ( flags & 64 ) != 0;
	m_morale = morale;
	if ( static_cast< size_t >( owner ) != m_owner->GetIndex() ) { SetAllegiance( GSE_CALL, m_um->GetSlot( owner ), 0 ); }
	else { m_um->RefreshUnit( GSE_CALL, this ); }
	receipt->expected = Serialize( this ).ToString();
	receipt->token = ++m_editor_revision;
	m_editor_receipt = std::move( receipt );
	return m_editor_revision;
}

void Unit::UndoEditVehicle( GSE_CALLABLE, int64_t token ) {
	CheckLive( GSE_CALL );
	m_um->m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	if ( !m_editor_receipt || token != m_editor_receipt->token || m_editor_receipt->turn != m_um->m_game->GetTurnId() || m_editor_receipt->expected != Serialize( this ).ToString() ) { GSE_ERROR( gse::EC.INVALID_CALL, "Vehicle edit receipt has expired" ); }
	const auto prior = std::move( m_editor_receipt );
	m_editor_flags = prior->flags;
	m_lurking_turns = prior->lurking;
	m_excess_damage = prior->damage;
	m_excess_moves = prior->moves;
	m_health = prior->health;
	m_movement = prior->movement;
	m_morale = prior->morale;
	m_moved_this_turn = prior->moved;
	m_monolith_upgrade = prior->upgraded;
	if ( m_owner != prior->owner ) { SetAllegiance( GSE_CALL, prior->owner, prior->home ); }
	else { m_um->RefreshUnit( GSE_CALL, this ); }
}

}// namespace game::backend::unit
