#include "Hotseat.h"
#include "game/backend/turn/SeatPassword.h"
#include "types/Buffer.h"

#include <stdexcept>

namespace game::backend::persistence {
namespace {
bool ValidVerifier( std::string_view value ) {
	return value.size() == 48;
}
}// namespace

bool Hotseat::Unlock( const std::string& password, const std::string& confirmation ) {
	if ( !covered || password.size() > 64 || password.find( '\0' ) != std::string::npos ) { return false; }
	if ( IsNew() ) {
		if ( password != confirmation ) { return false; }
		if ( !password.empty() ) { m_verifiers.at( seat ) = turn::SetSeatPassword( password ); }
		m_enrolled.at( seat ) = true;
	}
	else {
		const auto& expected = m_verifiers.at( seat );
		if ( expected.empty() ? !password.empty() : !turn::CheckSeatPassword( password, expected ) ) { return false; }
	}
	covered = false;
	return true;
}

std::string Hotseat::Serialize() const {
	types::Buffer b;
	b.WriteInt( seat );
	for ( size_t i = 0; i < m_verifiers.size(); ++i ) {
		b.WriteBool( m_enrolled[ i ] );
		b.WriteString( m_verifiers[ i ] );
	}
	return b.ToString();
}

void Hotseat::Deserialize( const std::string& bytes ) {
	types::Buffer b( bytes );
	Hotseat restored;
	const auto incoming = b.ReadInt();
	if ( incoming != 0 && incoming != 1 ) { throw std::runtime_error( "Invalid Hotseat recipient" ); }
	restored.seat = incoming;
	for ( size_t i = 0; i < m_verifiers.size(); ++i ) {
		restored.m_enrolled[ i ] = b.ReadBool();
		auto& verifier = restored.m_verifiers[ i ];
		verifier = b.ReadString();
		if ( !verifier.empty() && ( !restored.m_enrolled[ i ] || !ValidVerifier( verifier ) ) ) { throw std::runtime_error( "Invalid Hotseat password verifier" ); }
	}
	if ( b.lenr != b.lenw ) { throw std::runtime_error( "Unexpected Hotseat data" ); }
	*this = std::move( restored );
}

}// namespace game::backend::persistence

#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/slot/Slots.h"
#include "gse/callable/Native.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/String.h"

namespace game::backend {

void Game::RestoreHotseatSeat() {
	m_slot_num = m_hotseat.seat;
	m_slot = &m_state->m_slots->GetSlot( m_slot_num );
	m_player = m_slot->GetPlayer();
}

void Game::PassHotseat() {
	m_hotseat.Pass();
	RestoreHotseatSeat();
	auto request = FrontendRequest( FrontendRequest::FR_HOTSEAT_HANDOFF );
	request.data.hotseat.slot = m_slot_num;
	AddFrontendRequest( request );
}

void Game::BindHotseat( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	properties.insert( {
		{ "hotseat_status", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );
			return VALUEEXT( gse::value::Object, GSE_CALL, {
				{ "enabled", VALUE( gse::value::Bool,, m_state && m_state->HasOfflineHotseatRoster() ) },
				{ "covered", VALUE( gse::value::Bool,, m_hotseat.covered ) },
				{ "first", VALUE( gse::value::Bool,, m_hotseat.IsNew() ) },
				{ "seat", VALUE( gse::value::Int,, m_hotseat.seat ) },
			} );
} )
}// namespace game::backend
,
	{ "open_hotseat", NATIVE_CALL( this ){ N_EXPECT_ARGS( 4 );
N_GETVALUE( seat, 0, Int );
N_GETVALUE( turn, 1, Int );
N_GETVALUE( password, 2, String );
N_GETVALUE( confirm, 3, String );
if ( !m_state || !m_state->HasOfflineHotseatRoster() || seat != int64_t( m_slot_num ) || turn != int64_t( GetTurnId() ) ) {
	GSE_ERROR( gse::EC.INVALID_CALL, "Hotseat handoff has expired" );
}
try {
	return VALUE( gse::value::Bool, , m_hotseat.Unlock( password, confirm ) );
}
catch ( const std::exception& e ) {
	GSE_ERROR( gse::EC.GAME_ERROR, e.what() );
}
} )
}
,
} );
}
}
