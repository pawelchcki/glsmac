#include "Queue.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "gse/value/Array.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"
#include "gse/value/Undefined.h"

namespace game::backend {

void base::WriteQueueTemplates( types::Buffer& buffer, const QueueTemplates& slots ) {
	buffer.WriteString( "queue-templates-v1" );
	for ( const auto& slot : slots ) {
		buffer.WriteString( slot.name );
		buffer.WriteString( slot.active );
		buffer.WriteInt( slot.waiting.size() );
		for ( const auto& item : slot.waiting ) { buffer.WriteString( item ); }
	}
}

base::QueueTemplates base::ReadQueueTemplates( types::Buffer& buffer ) {
	QueueTemplates slots;
	for ( auto& slot : slots ) {
		slot.name = buffer.ReadString();
		slot.active = buffer.ReadString();
		const auto size = buffer.ReadInt();
		if ( size < 0 || size > 8 || slot.name.size() > 64 ) { THROW( "Invalid production queue template" ); }
		for ( int i = 0; i < size; ++i ) { slot.waiting.push_back( buffer.ReadString() ); }
	}
	return slots;
}

void Player::BindQueueTemplates( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	properties[ "get_queue_template" ] = NATIVE_CALL( handle = m_energy_handle ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( index, 0, Int );
		if ( !*handle || index < 0 || index >= 8 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid queue template slot" ); }
		const auto& slot = ( *handle )->m_queue_templates[ index ];
		gse::value::array_elements_t waiting;
		for ( const auto& id : slot.waiting ) { waiting.push_back( VALUE( gse::value::String, , id ) ); }
		return VALUEEXT( gse::value::Object, GSE_CALL, {
														   { "name", VALUE( gse::value::String, , slot.name ) },
														   { "active", VALUE( gse::value::String, , slot.active ) },
														   { "waiting", VALUE( gse::value::Array, , waiting ) },
													   } );
	} );
	properties[ "set_queue_template" ] = NATIVE_CALL( handle = m_energy_handle ) {
		N_EXPECT_ARGS( 2 );
		N_GETVALUE( index, 0, Int );
		N_GETVALUE( data, 1, Object );
		auto* player = *handle;
		if ( !player || index < 0 || index >= 8 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid queue template slot" ); }
		player->GetGame()->CheckRW( GSE_CALL );
		N_GETPROP( name, data, "name", String );
		N_GETPROP( active, data, "active", String );
		N_GETPROP( items, data, "waiting", Array );
		if ( name.size() > 64 || items.size() > 8 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid queue template dimensions" ); }
		base::QueueTemplate slot{ name, active, {} };
		for ( auto* entry : items ) {
			const auto* value = entry->Deref();
			if ( value->type != gse::VT_STRING ) { GSE_ERROR( gse::EC.INVALID_CALL, "Queue template requires project IDs" ); }
			slot.waiting.push_back( static_cast< const gse::value::String* >( value )->value );
		}
		player->m_queue_templates[ index ] = std::move( slot );
		return VALUE( gse::value::Undefined );
	} );
}

}// namespace game::backend
