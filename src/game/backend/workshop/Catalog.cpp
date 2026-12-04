#include "Catalog.h"

#include "gse/Exception.h"
#include "gse/callable/Native.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Null.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"
#include <algorithm>
#include <charconv>
#include <stdexcept>

namespace game::backend::workshop {
namespace {

void Check( bool valid ) {
	if ( !valid ) { throw std::invalid_argument( "Invalid Workshop catalog" ); }
}

void Add( Catalog& catalog, Design row ) {
	const auto valid_component = []( int64_t id ) { return id >= 0 && id < 256; };
	Check( row.slot >= 0 && ( row.slot < 64 || row.slot / 64 == catalog.faction ) && valid_component( row.chassis ) && valid_component( row.weapon ) && valid_component( row.armor ) && row.reactor >= 1 && row.reactor <= 4 && row.ability1 >= -1 && row.ability1 < 32 && row.ability2 >= -1 && row.ability2 < 32 && row.rows >= 1 && row.rows <= 65535 && !row.name.empty() && row.name.size() <= 256 );
	Check( catalog.designs.emplace( row.slot, std::move( row ) ).second );
}

void AddKnown( std::vector< int64_t >& known, int64_t id ) {
	Check( id >= 0 && id < 256 && std::find( known.begin(), known.end(), id ) == known.end() );
	known.push_back( id );
}

}// namespace

int64_t Catalog::Slot( const std::string& choice ) {
	if ( choice == "COLONY_POD" ) { return 0; }
	if ( choice == "FORMERS" ) { return 1; }
	if ( choice == "SCOUT_PATROL" ) { return 2; }
	constexpr std::string_view prefix = "WORKSHOP_";
	if ( !choice.starts_with( prefix ) ) { return -1; }
	const auto end = choice.find( '/', prefix.size() );
	const auto* last = choice.data() + ( end == std::string::npos ? choice.size() : end );
	int64_t id = -1;
	const auto parsed = std::from_chars( choice.data() + prefix.size(), last, id );
	return parsed.ec == std::errc{} && parsed.ptr == last && ( id == 3 || ( id >= 64 && id < 512 ) ) ? id : -1;
}

const Design* Catalog::FindChoice( const std::string& choice ) const {
	const auto row = designs.find( Slot( choice ) );
	return row == designs.end() ? nullptr : &row->second;
}

bool Catalog::Complete( const std::string& project ) {
	auto* built = FindChoice( project );
	if ( !built || built->slot < 64 || built->prototyped ) { return false; }
	const auto learn = []( auto& list, auto id ) {
		if ( std::find( list.begin(), list.end(), id ) == list.end() ) { list.push_back( id ); }
	};
	learn( chassis, built->chassis );
	learn( armor, built->armor );
	learn( weapons, built->weapon );
	const auto has = []( const auto& list, auto id ) { return std::find( list.begin(), list.end(), id ) != list.end(); };
	for ( auto& [ slot, design ] : designs ) {
		if ( slot >= 64 && has( chassis, design.chassis ) && has( weapons, design.weapon ) && has( armor, design.armor ) ) {
			design.prototyped = true;
		}
	}
	return true;
}

Catalog Catalog::Read( GSE_CALLABLE, gse::Value* value, int64_t owner ) {
	N_ARGS
	Catalog catalog;
	if ( value->type == gse::VT_NULL ) { return catalog; }
	if ( value->type != gse::VT_OBJECT ) { GSE_ERROR( gse::EC.INVALID_CALL, "Expected Workshop catalog" ); }
	const auto& data = static_cast< gse::value::Object* >( value )->value;
	N_GETPROP( faction_id, data, "faction", Int );
	N_GETPROP( rows, data, "designs", Array );
	N_GETPROP( automatic, data, "autoDesign", Bool );
	N_GETPROP( prune, data, "autoPrune", Bool );
	Check( faction_id == owner && owner >= 1 && owner <= 7 && rows.size() <= 128 );
	catalog.faction = owner;
	catalog.auto_design = automatic;
	catalog.auto_prune = prune;
	for ( auto* item : rows ) {
		if ( item->Deref()->type != gse::VT_OBJECT ) { GSE_ERROR( gse::EC.INVALID_CALL, "Expected Workshop design" ); }
		const auto& row = static_cast< gse::value::Object* >( item->Deref() )->value;
		N_GETPROP( slot, row, "slot", Int );
		N_GETPROP( c, row, "chassis", Int );
		N_GETPROP( w, row, "weapon", Int );
		N_GETPROP( a, row, "armor", Int );
		N_GETPROP( r, row, "reactor", Int );
		N_GETPROP( s1, row, "ability1", Int );
		N_GETPROP( s2, row, "ability2", Int );
		N_GETPROP( cost, row, "rows", Int );
		N_GETPROP( name, row, "name", String );
		N_GETPROP( proto, row, "prototyped", Bool );
		N_GETPROP( obsolete, row, "obsolete", Bool );
		Add( catalog, { slot, c, w, a, r, s1, s2, cost, name, proto, obsolete } );
	}
	auto known = [ & ]( const char* field, std::vector< int64_t >& result ) {
		N_GETPROP( ids, data, field, Array );
		Check( ids.size() <= 256 );
		for ( auto* id : ids ) {
			Check( id->Deref()->type == gse::VT_INT );
			AddKnown( result, static_cast< gse::value::Int* >( id->Deref() )->value );
		}
	};
	known( "knownChassis", catalog.chassis );
	known( "knownWeapons", catalog.weapons );
	known( "knownArmor", catalog.armor );
	return catalog;
}

gse::Value* Catalog::Wrap( GSE_CALLABLE ) const {
	if ( !faction ) { return VALUE( gse::value::Null ); }
	auto integer = [ & ]( int64_t n ) { return VALUE( gse::value::Int, , n ); };
	auto known = [ & ]( const std::vector< int64_t >& values ) {
		gse::value::array_elements_t result;
		for ( const auto id : values ) { result.push_back( integer( id ) ); }
		return VALUE( gse::value::Array, , result );
	};
	gse::value::array_elements_t rows;
	for ( const auto& [ slot, d ] : designs ) {
		rows.push_back( VALUEEXT( gse::value::Object, GSE_CALL, {
																	{ "slot", integer( slot ) },
																	{ "chassis", integer( d.chassis ) },
																	{ "weapon", integer( d.weapon ) },
																	{ "armor", integer( d.armor ) },
																	{ "reactor", integer( d.reactor ) },
																	{ "ability1", integer( d.ability1 ) },
																	{ "ability2", integer( d.ability2 ) },
																	{ "rows", integer( d.rows ) },
																	{ "name", VALUE( gse::value::String, , d.name ) },
																	{ "prototyped", VALUE( gse::value::Bool, , d.prototyped ) },
																	{ "obsolete", VALUE( gse::value::Bool, , d.obsolete ) },
																} ) );
	}
	return VALUEEXT( gse::value::Object, GSE_CALL, {
													   { "faction", integer( faction ) },
													   { "designs", VALUE( gse::value::Array, , rows ) },
													   { "knownChassis", known( chassis ) },
													   { "knownWeapons", known( weapons ) },
													   { "knownArmor", known( armor ) },
													   { "autoDesign", VALUE( gse::value::Bool, , auto_design ) },
													   { "autoPrune", VALUE( gse::value::Bool, , auto_prune ) },
												   } );
}

void Catalog::Serialize( types::Buffer& buf ) const {
	buf.WriteInt( faction );
	buf.WriteBool( auto_design );
	buf.WriteBool( auto_prune );
	for ( const auto* group : { &chassis, &weapons, &armor } ) {
		buf.WriteInt( group->size() );
		for ( auto id : *group ) { buf.WriteInt( id ); }
	}
	buf.WriteInt( designs.size() );
	for ( const auto& [ slot, d ] : designs ) {
		for ( const auto id : { slot, d.chassis, d.weapon, d.armor, d.reactor, d.ability1, d.ability2, d.rows } ) { buf.WriteInt( id ); }
		buf.WriteString( d.name );
		buf.WriteBool( d.prototyped );
		buf.WriteBool( d.obsolete );
	}
}

Catalog Catalog::Deserialize( types::Buffer& buf ) {
	Catalog result;
	result.faction = buf.ReadInt();
	Check( result.faction >= 1 && result.faction <= 7 );
	result.auto_design = buf.ReadBool();
	result.auto_prune = buf.ReadBool();
	for ( auto* group : { &result.chassis, &result.weapons, &result.armor } ) {
		const auto count = buf.ReadInt();
		Check( count >= 0 && count <= 256 );
		for ( int64_t i = 0; i < count; ++i ) { AddKnown( *group, buf.ReadInt() ); }
	}
	const auto count = buf.ReadInt();
	Check( count >= 0 && count <= 128 );
	for ( int64_t i = 0; i < count; ++i ) {
		Add( result, { buf.ReadInt(), buf.ReadInt(), buf.ReadInt(), buf.ReadInt(), buf.ReadInt(), buf.ReadInt(), buf.ReadInt(), buf.ReadInt(), buf.ReadString(), buf.ReadBool(), buf.ReadBool() } );
	}
	return result;
}

}// namespace game::backend::workshop
