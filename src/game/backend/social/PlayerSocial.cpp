#include "Policy.h"

#include <algorithm>
#include <cctype>
#include <limits>
#include <string>

#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/slot/Slot.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"

namespace game::backend {
namespace {

template< size_t N >
std::array< int, N > ReadIntegers( GSE_CALLABLE, const gse::value::array_elements_t& values ) {
	std::array< int, N > result;
	if ( values.size() != N ) { GSE_ERROR( gse::EC.INVALID_CALL, "Wrong number of social policy fields" ); }
	for ( size_t i = 0; i < N; ++i ) {
		const auto* value = values[ i ]->Deref();
		if ( value->type != gse::VT_INT ) { GSE_ERROR( gse::EC.INVALID_CALL, "Social policy fields must be integers" ); }
		const auto number = static_cast< const gse::value::Int* >( value )->value;
		if ( number < std::numeric_limits< int >::min() || number > std::numeric_limits< int >::max() ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Social policy integer out of range" );
		}
		result[ i ] = int( number );
	}
	return result;
}

template< size_t N >
gse::Value* Integers( GSE_CALLABLE, const std::array< int, N >& fields ) {
	gse::value::array_elements_t values;
	for ( const int number : fields ) { values.push_back( VALUE( gse::value::Int, , number ) ); }
	return VALUE( gse::value::Array, , values );
}

std::string Upper( std::string_view text ) {
	std::string folded( text );
	for ( char& ch : folded ) { ch = char( std::toupper( static_cast< unsigned char >( ch ) ) ); }
	return folded;
}

social::Preference FindPreference( const std::string& name ) {
	const auto folded = Upper( name );
	for ( size_t row = 0; row < social::catalog.size(); ++row ) {
		for ( size_t col = 1; col < social::catalog[ row ].size(); ++col ) {
			if ( Upper( social::catalog[ row ][ col ].name ) == folded ) { return { int( row ), int( col ) }; }
		}
	}
	return {};
}

}// namespace

social::Profile faction::Faction::ParseSocialProfile( GSE_CALLABLE, const gse::value::object_properties_t& fields ) {
	N_ARGS
	N_GETPROP( base, fields, "base", Array );
	N_GETPROP( immunity, fields, "immunity", Array );
	N_GETPROP( robust, fields, "robust", Array );
	N_GETPROP( impunity, fields, "impunity", Array );
	N_GETPROP( penalty, fields, "penalty", Array );
	N_GETPROP( agenda, fields, "agenda", String );
	N_GETPROP( opposition, fields, "opposition", String );
	social::Profile profile;
	profile.base = ReadIntegers< social::FactorCount >( GSE_CALL, base );
	if ( immunity.size() != profile.base.size() || robust.size() != profile.base.size() ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Expected eleven faction resistance flags" );
	}
	for ( size_t i = 0; i < profile.base.size(); ++i ) {
		const auto* immune = immunity[ i ]->Deref();
		const auto* resistant = robust[ i ]->Deref();
		if ( profile.base[ i ] < -8 || profile.base[ i ] > 10 || immune->type != gse::VT_BOOL || resistant->type != gse::VT_BOOL ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Invalid faction social profile" );
		}
		profile.immunity[ i ] = static_cast< const gse::value::Bool* >( immune )->value;
		profile.robust[ i ] = static_cast< const gse::value::Bool* >( resistant )->value;
	}
	const auto mask = [ & ]( const gse::value::array_elements_t& values ) {
		uint16_t bits = 0;
		for ( auto* value : values ) {
			const auto* field = value->Deref();
			if ( field->type != gse::VT_STRING ) { GSE_ERROR( gse::EC.INVALID_CALL, "Model modifier must name a social model" ); }
			const auto model = FindPreference( static_cast< const gse::value::String* >( field )->value );
			if ( model.category < 0 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Unknown social model modifier" ); }
			bits |= uint16_t( 1u << ( 4 * model.category + model.model ) );
		}
		return bits;
	};
	profile.impunity = mask( impunity );
	profile.penalty = mask( penalty );
	profile.agenda = FindPreference( agenda );
	profile.opposition = FindPreference( opposition );
	return profile;
}

social::Ratings Player::GetSocialRatings( const social::Models& models ) const {
	// Opening opponents' ratings are first calculated in their owner upkeep.
	if ( m_role == PR_COMPUTER && m_slot && m_slot->GetGame() && m_slot->GetGame()->GetTurnId() < 2 ) { return {}; }
	return social::Totals( m_faction ? m_faction->m_social_profile : social::Profile{}, models );
}

social::Choices Player::SocialChoices() const {
	social::Choices choices = {};
	for ( auto& row : choices ) { row[ 0 ] = true; }
	auto* game = GetGame();
	auto* definitions = game->CustomGet( "technology_rules" );
	if ( !definitions || definitions->type != gse::VT_ARRAY || !m_slot || m_slotnum >= 7 ) { return choices; }
	// The imported technology table is ordered by the installed rules. Resolve
	// by its definition name rather than treating a stock ordinal as a grant.
	for ( const auto* item : static_cast< gse::value::Array* >( definitions )->value ) {
		if ( item->type != gse::VT_OBJECT ) { continue; }
		const auto& properties = static_cast< const gse::value::Object* >( item )->value;
		const auto name = properties.find( "name" ), id = properties.find( "id" );
		if ( name == properties.end() || id == properties.end() || name->second->type != gse::VT_STRING || id->second->type != gse::VT_INT ) { continue; }
		const auto number = static_cast< const gse::value::Int* >( id->second )->value;
		if ( number < 0 || number >= technology::Table::COUNT || !game->GetTechnologyTable().HasTech( int( number ), int( m_slotnum + 1 ) ) ) { continue; }
		const auto& tech = static_cast< const gse::value::String* >( name->second )->value;
		for ( size_t row = 0; row < choices.size(); ++row ) {
			for ( size_t col = 1; col < choices[ row ].size(); ++col ) {
				if ( social::catalog[ row ][ col ].technology == tech && ( !m_faction || m_faction->m_social_profile.opposition != social::Preference{ int( row ), int( col ) } ) ) {
					choices[ row ][ col ] = true;
				}
			}
		}
	}
	return choices;
}

int Player::SocialCost( const social::Models& models ) const {
	return social::AdditionalCost( m_social, models,
								   GetGame()->GetTurnId() == 1 && m_role != PR_COMPUTER && m_difficulty_level == "Citizen" );
}

std::string Player::ValidateSocialPolicy( const social::Models& models, const social::Allocation& allocation, const int64_t turn ) const {
	const auto* game = GetGame();
	if ( !game->IsRunning() || game->IsOpeningPending() || !m_slot || m_slot->GetPlayer() != this || ( m_role != PR_COMPUTER && IsTurnCompleted() ) || turn < 1 || uint64_t( turn ) != game->GetTurnId() ) {
		return "Social Engineering requires the owner's active turn";
	}
	if ( !social::Valid( models ) || !social::Valid( allocation ) ) { return "Invalid models or allocation percentages"; }
	const auto choices = SocialChoices();
	for ( size_t i = 0; i < models.size(); ++i ) {
		if ( models[ i ] != m_social.pending[ i ] && !choices[ i ][ models[ i ] ] ) { return "Unavailable social model"; }
	}
	if ( SocialCost( models ) > m_energy_credits ) { return "Insufficient energy for social upheaval"; }
	if ( m_social_sequence == std::numeric_limits< int64_t >::max() ) { return "Social transaction identities exhausted"; }
	return {};
}

int64_t Player::ApplySocialPolicy( GSE_CALLABLE, const social::Models& models, const social::Allocation& allocation, const int64_t turn ) {
	GetGame()->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	const auto error = ValidateSocialPolicy( models, allocation, turn );
	if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	const int charge = SocialCost( models );
	auto it = m_social_receipts.emplace( m_social_sequence + 1, SocialReceipt{ m_social, 0, turn, m_social_revision, GetGame()->m_applying_event_id } ).first;
	if ( charge ) {
		try {
			it->second.energy_token = ChangeEnergy( GSE_CALL, -charge, m_energy_credits, turn );
		}
		catch ( ... ) {
			m_social_receipts.erase( it );
			throw;
		}
	}
	m_social.paid += charge;
	m_social.pending = models;
	m_social.allocation = allocation;
	m_social.submitted_turn = turn;
	m_social_revision = ++m_social_sequence;
	return m_social_revision;
}

void Player::RollbackSocialPolicy( GSE_CALLABLE, const int64_t token ) {
	GetGame()->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	const auto it = m_social_receipts.find( token );
	if ( it == m_social_receipts.end() || token != m_social_revision || uint64_t( it->second.turn ) != GetGame()->GetTurnId() ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Stale Social Engineering receipt" );
	}
	if ( it->second.energy_token ) { RollbackEnergy( GSE_CALL, it->second.energy_token ); }
	m_social_revision = it->second.previous_revision;
	m_social = it->second.previous;
	m_social_receipts.erase( it );
}

void Player::AdvanceSocialPolicy( const int64_t turn ) {
	m_social.Activate( turn );
	std::erase_if( m_social_receipts, [ turn ]( const auto& entry ) { return entry.second.turn < turn; } );
}

void Player::WriteSocialState( types::Buffer& buffer ) const {
	buffer.WriteString( "player-social-v1" );
	for ( const auto& models : { m_social.current, m_social.pending } ) {
		for ( const auto model : models ) { buffer.WriteInt( model ); }
	}
	for ( const auto rate : m_social.allocation ) { buffer.WriteInt( rate ); }
	buffer.WriteInt( m_social.paid );
	buffer.WriteInt( m_social.submitted_turn );
}

social::State Player::ReadSocialState( types::Buffer& buffer ) {
	social::State state;
	for ( auto* models : { &state.current, &state.pending } ) {
		for ( auto& model : *models ) {
			const auto raw = buffer.ReadInt();
			if ( raw < 0 || raw > 3 ) { THROW( "Invalid social model" ); }
			model = int( raw );
		}
	}
	for ( auto& rate : state.allocation ) {
		const auto raw = buffer.ReadInt();
		if ( raw < 0 || raw > 100 ) { THROW( "Invalid energy allocation" ); }
		rate = int( raw );
	}
	state.paid = buffer.ReadInt();
	state.submitted_turn = buffer.ReadInt();
	if ( !social::Valid( state.allocation ) || state.paid < 0 || state.paid > 96 || state.submitted_turn < 0 || ( !state.submitted_turn && ( state.paid || state.current != state.pending ) ) ) {
		THROW( "Invalid social policy snapshot" );
	}
	return state;
}

void Player::BindSocial( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	auto live = [ handle = m_energy_handle ]( GSE_CALLABLE ) {
		if ( !*handle ) { GSE_ERROR( gse::EC.INVALID_CALL, "Social Engineering player no longer exists" ); }
		return *handle;
	};
	properties[ "get_social_allocation" ] = NATIVE_CALL( live ) {
		N_EXPECT_ARGS( 0 );
		return Integers( GSE_CALL, live( GSE_CALL )->m_social.allocation );
	} );
	properties[ "get_social_state" ] = NATIVE_CALL( live ) {
		N_EXPECT_ARGS( 0 );
		auto* player = live( GSE_CALL );
		const auto& state = player->m_social;
		gse::value::array_elements_t available;
		for ( const auto& row : player->SocialChoices() ) {
			gse::value::array_elements_t values;
			for ( bool enabled : row ) { values.push_back( VALUE( gse::value::Bool, , enabled ) ); }
			available.push_back( VALUE( gse::value::Array, , values ) );
		}
		const auto& profile = player->m_faction ? player->m_faction->m_social_profile : social::Profile{};
		return VALUEEXT( gse::value::Object, GSE_CALL, {
														   { "models", Integers( GSE_CALL, state.current ) },
														   { "pending_models", Integers( GSE_CALL, state.pending ) },
														   { "ratings", Integers( GSE_CALL, player->GetCurrentSocialRatings() ) },
														   { "pending_ratings", Integers( GSE_CALL, player->GetSocialRatings( state.pending ) ) },
														   { "upheaval_cost_paid", VALUE( gse::value::Int, , state.paid ) },
														   { "allocation", Integers( GSE_CALL, state.allocation ) },
														   { "available", VALUE( gse::value::Array, , available ) },
														   { "agenda", Integers( GSE_CALL, std::array{ profile.agenda.category, profile.agenda.model } ) },
														   { "opposition", Integers( GSE_CALL, std::array{ profile.opposition.category, profile.opposition.model } ) },
													   } );
	} );
	properties[ "preview_social_models" ] = NATIVE_CALL( live ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( values, 0, Array );
		const auto models = ReadIntegers< 4 >( GSE_CALL, values );
		if ( !social::Valid( models ) ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid social model" ); }
		auto* player = live( GSE_CALL );
		return VALUEEXT( gse::value::Object, GSE_CALL, {
														   { "ratings", Integers( GSE_CALL, player->GetSocialRatings( models ) ) },
														   { "cost", VALUE( gse::value::Int, , player->SocialCost( models ) ) },
													   } );
	} );
	properties[ "validate_social_policy" ] = NATIVE_CALL( live ) {
		N_EXPECT_ARGS( 3 );
		N_GETVALUE( models, 0, Array );
		N_GETVALUE( rates, 1, Array );
		N_GETVALUE( turn, 2, Int );
		auto* player = live( GSE_CALL );
		const auto error = player->ValidateSocialPolicy( ReadIntegers< 4 >( GSE_CALL, models ), ReadIntegers< 3 >( GSE_CALL, rates ), turn );
		return error.empty() ? static_cast< gse::Value* >( VALUE( gse::value::Undefined ) ) : VALUE( gse::value::String, , error );
	} );
	properties[ "apply_social_policy" ] = NATIVE_CALL( live ) {
		N_EXPECT_ARGS( 3 );
		N_GETVALUE( models, 0, Array );
		N_GETVALUE( rates, 1, Array );
		N_GETVALUE( turn, 2, Int );
		return VALUE( gse::value::Int, , live( GSE_CALL )->ApplySocialPolicy( GSE_CALL, ReadIntegers< 4 >( GSE_CALL, models ), ReadIntegers< 3 >( GSE_CALL, rates ), turn ) );
	} );
	properties[ "rollback_social_policy" ] = NATIVE_CALL( live ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( token, 0, Int );
		live( GSE_CALL )->RollbackSocialPolicy( GSE_CALL, token );
		return VALUE( gse::value::Undefined );
	} );
}

}// namespace game::backend
