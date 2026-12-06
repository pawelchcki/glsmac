#include "Test.h"
#include "AsyncFixture.h"
#include "InputFixture.h"
#include "MapAnchorFixture.h"
#include "MediaFixture.h"
#include "ProductionFixture.h"
#include "UnitBodyCensusFixture.h"
#include "game/frontend/media/OpeningMovie.h"
#include "game/frontend/viewport/MapZoom.h"
#include "gse/value/Array.h"

#include "loader/sound/SDL2.h"
#include "scene/actor/Sound.h"
#include "types/Sound.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <limits>
#include <memory>
#include <unordered_map>

#include "gse/context/GlobalContext.h"
#include "gse/callable/Native.h"
#include "gse/Exception.h"
#include "gse/value/Undefined.h"
#include "gse/value/Object.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Float.h"
#include "gse/value/String.h"
#include "gse/tests/Tests.h"
#include "gse/ExecutionPointer.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/settings/Settings.h"
#include "game/backend/technology/Bindings.h"
#include "game/backend/technology/Serialization.h"
#include "loader/txt/SmacTextLoader.h"
#include "types/texture/Filter.h"
#include "types/texture/Texture.h"

namespace gse {
namespace tests {
namespace mocks {

static std::unordered_map< std::string, Value* > s_global_map = {};

// Only lifecycle and write authorization are supplied by the fixture. All
// queries and definition validation execute the production bindings/rules.
struct RulesFixture {
	game::backend::Game game;
	RulesFixture() { game.Start(); }
	~RulesFixture() { game.Stop(); }
};

static Value* MakeRulesFixture( GSE_CALLABLE, const std::shared_ptr< RulesFixture >& fixture ) {
	value::object_properties_t properties = {
		{ "game", fixture->game.Wrap( GSE_CALL ) },
		{ "technologies", game::backend::technology::WrapTable( GSE_CALL, fixture->game.GetTechnologyTable() ) },
		{ "snapshot", NATIVE_CALL( fixture ) {
			N_EXPECT_ARGS( 0 );
			types::Buffer snapshot;
			game::backend::technology::SerializeTable( fixture->game.GetTechnologyTable(), snapshot );
			return VALUE( value::String,, snapshot.ToString() );
		} ) },
		{ "truncated_snapshot", NATIVE_CALL( fixture ) {
			N_EXPECT_ARGS( 0 );
			types::Buffer snapshot;
			game::backend::technology::SerializeTable( fixture->game.GetTechnologyTable(), snapshot );
			const auto bytes = snapshot.ToString();
			return VALUE( value::String,, bytes.substr( 0, bytes.size() - 1 ) );
		} ) },
		{ "out_of_range_snapshot", NATIVE_CALL() {
			N_EXPECT_ARGS( 0 );
			types::Buffer snapshot;
			snapshot.WriteInt( 1 );
			snapshot.WriteInt( game::backend::technology::Table::COUNT );
			// Valid header, invalid first prerequisite; the production
			// reader rejects this value before requesting another field.
			snapshot.WriteInt( game::backend::technology::Table::COUNT );
			return VALUE( value::String,, snapshot.ToString() );
		} ) },
		{ "restore", NATIVE_CALL( fixture ) {
			N_EXPECT_ARGS( 1 );
			N_GETVALUE( bytes, 0, String );
			try {
				types::Buffer snapshot( bytes );
				game::backend::technology::DeserializeTable( fixture->game.GetTechnologyTable(), snapshot );
			}
			catch ( const std::exception& error ) {
				GSE_ERROR( EC.INVALID_CALL, error.what() );
			}
			return VALUE( value::Undefined );
		} ) },
		{ "reset", NATIVE_CALL( fixture ) {
			N_EXPECT_ARGS( 0 );
			fixture->game.Stop();
			fixture->game.Start();
			return VALUE( value::Undefined );
		} ) },
	};
	return VALUE( value::Object,, ctx, si, ep, properties );
}

static Value* MakeMapZoomControl( GSE_CALLABLE, int x, int y ) {
	const auto zoom = std::make_shared< game::frontend::viewport::MapZoom >();
	zoom->Focus( x, y );
	value::object_properties_t properties;
	properties[ "apply" ] = NATIVE_CALL( zoom ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( command, 0, String );
		return VALUE( value::Bool, , zoom->Apply( command ) );
	});
	properties[ "state" ] = NATIVE_CALL( zoom ) {
		N_EXPECT_ARGS( 4 );
		N_GETVALUE( width, 0, Int );
		N_GETVALUE( height, 1, Int );
		N_GETVALUE( world_width, 2, Int );
		N_GETVALUE( world_height, 3, Int );
		if ( width <= 0 || width > 65535 || height <= 0 || height > 65535 || world_width <= 0 || world_width > 65535 || world_height <= 0 || world_height > 65535 || !zoom->Target() || zoom->Target()->x >= world_width || zoom->Target()->y >= world_height ) {
			GSE_ERROR( EC.INVALID_CALL, "Invalid viewport dimensions" );
		}
		const auto layout = zoom->Layout( width, height, world_width, world_height );
		return VALUEEXT( value::Object, GSE_CALL, ( value::object_properties_t{ { "level", VALUE( value::Int, , zoom->Level() ) }, { "pitch", VALUE( value::Int, , zoom->Pitch() ) }, { "center_x", VALUE( value::Int, , static_cast< int >( layout.anchor_x ) ) }, { "center_y", VALUE( value::Int, , static_cast< int >( layout.anchor_y ) ) }, { "target_x", VALUE( value::Int, , zoom->Target()->x ) }, { "target_y", VALUE( value::Int, , zoom->Target()->y ) }, { "left_tile", VALUE( value::Int, , layout.left_tile ) }, { "top_tile", VALUE( value::Int, , layout.top_tile ) }, { "origin_x", VALUE( value::Int, , layout.origin_x ) }, { "origin_y", VALUE( value::Int, , layout.origin_y ) } } ) );
	});
	return VALUEEXT( value::Object, GSE_CALL, properties );
}

void Test::AddMocks( gc::Space* const gc_space, context::GlobalContext* ctx, const test_info_t& test_info ) {
	const auto rules_fixtures = std::make_shared< std::vector< std::shared_ptr< RulesFixture > > >();
	auto* production_roots = VALUE( value::Array,, value::array_elements_t{} );
	const auto anchors = std::make_shared< MapAnchorFixture >();
	const auto legacy_players = std::make_shared< std::vector< std::shared_ptr< game::backend::Player > > >();
	value::object_properties_t mocks = {
		{ "map_audio_window", NATIVE_CALL(){ N_EXPECT_ARGS( 6 );
	N_GETVALUE( bed, 0, String );
	N_GETVALUE( cue, 1, String );
	N_GETVALUE( main, 2, Bool );
	N_GETVALUE( music, 3, Bool );
	N_GETVALUE( sfx, 4, Bool );
	N_GETVALUE( step, 5, Bool );
	const auto result = SampleMapAudio( bed, cue, main, music, sfx, step );
	return VALUEEXT( value::Object, GSE_CALL, ( value::object_properties_t{ { "samples", VALUE( value::Int, , result.samples ) }, { "above_floor", VALUE( value::Int, , result.above_floor ) }, { "peak", VALUE( value::Int, , result.peak ) } } ) );
})
}
,
	{ "voice_window_peak", NATIVE_CALL(){ N_EXPECT_ARGS( 2 );
N_GETVALUE( path, 0, String );
N_GETVALUE( window, 1, Int );
return VALUE( value::Int, , SampleVoiceWindow( path, window ).peak );
})
}
,
#if defined( DEBUG ) || defined( FASTDEBUG )
	{ "unit_blink_frames", NATIVE_CALL(){ N_EXPECT_ARGS( 1 );
N_GETVALUE( whole, 0, Bool );
return VALUE( value::String, , ObserveUnitBlink( whole ) );
})
}
,
#endif
	{ "opening_movie_events", NATIVE_CALL(){ N_EXPECT_ARGS( 2 );
N_GETVALUE( skip, 0, Bool );
N_GETVALUE( present, 1, Bool );
auto& observer = ::ui::presentation::Get();
observer.Start();
game::frontend::media::RequestOpeningMovie( skip, false, [ present ]( const auto& ) { return present; } );
return VALUE( value::String, , observer.Drain( true ) );
})
}
,
	{ "combat_effect_signal", NATIVE_CALL(){ N_EXPECT_ARGS( 3 );
N_GETVALUE( cue, 0, String );
N_GETVALUE( enabled, 1, Bool );
N_GETVALUE( playing, 2, Bool );
if ( cue != "amphibious" && cue != "conventional" && cue != "artillery" ) {
	GSE_ERROR( EC.INVALID_CALL, "Unknown candidate combat cue" );
}
struct CueLoader : loader::sound::SDL2 {
	using SDL2::LoadSoundImpl;
};
CueLoader loader;
#ifdef __EMSCRIPTEN__
const std::string root = "/GLSMAC_data/default/sounds/";
#else
const std::string root = "GLSMAC_data/default/sounds/";
#endif
const auto* sample = loader.LoadSoundImpl( root + cue + ".wav" );
std::array< uint8_t, 4096 > output{};
if ( !sample || sample->m_buffer_size <= output.size() ) { GSE_ERROR( EC.INVALID_CALL, "Missing combat cue" ); }
scene::actor::Sound actor( "Effect test", sample, true );
if ( playing ) { actor.Play(); }
const auto before = actor.EffectsEnabled();
actor.SetEffectsEnabled( enabled );
actor.GetNextBuffer( output.data(), output.size() );
actor.SetEffectsEnabled( before );
const bool signal = std::any_of( output.begin(), output.end(), []( auto byte ) { return byte != 0; } );
return VALUE( value::Bool, , signal );
})
}
,
	{ "map_zoom_control", NATIVE_CALL(){ N_EXPECT_ARGS( 2 );
N_GETVALUE( x, 0, Int );
N_GETVALUE( y, 1, Int );
if ( x < 0 || x > 65535 || y < 0 || y > 65535 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid camera target" ); }
return MakeMapZoomControl( GSE_CALL, x, y );
})
}
,
	{ "map_pitches", NATIVE_CALL(){ N_EXPECT_ARGS( 1 );
N_GETVALUE( commands, 0, Array );
game::frontend::viewport::MapZoom zoom;
value::array_elements_t pitches{ VALUE( value::Int, , zoom.Pitch() ) };
for ( const auto* command : commands ) {
	if ( command->type != VT_STRING || !zoom.Apply( ( (const value::String*)command )->value ) ) {
		GSE_ERROR( EC.INVALID_CALL, "Unknown map zoom command" );
	}
	pitches.push_back( VALUE( value::Int, , zoom.Pitch() ) );
}
return VALUE( value::Array, , pitches );
} )
}
,
	{ "map_anchor_bounds", NATIVE_CALL( anchors ){ N_EXPECT_ARGS( 5 );
N_GETVALUE( pitch, 0, Int );
N_GETVALUE( x, 1, Int );
N_GETVALUE( y, 2, Int );
N_GETVALUE( name, 3, String );
N_GETVALUE( project, 4, String );
if ( pitch < 8 || pitch > 200 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid tile pitch" ); }
value::array_elements_t result;
for ( const auto& box : anchors->Sample( pitch, name, project ) ) {
	value::array_elements_t edges;
	if ( box[ 0 ] < box[ 2 ] && box[ 1 ] < box[ 3 ] ) {
		for ( size_t i = 0; i < box.size(); ++i ) { edges.push_back( VALUE( value::Int, , box[ i ] + ( i % 2 ? y : x ) ) ); }
	}
	result.push_back( VALUE( value::Array, , edges ) );
}
return VALUE( value::Array, , result );
})
}
,
	{ "map_edge_target", NATIVE_CALL(){ N_EXPECT_ARGS( 4 );
N_GETVALUE( tx, 0, Int );
N_GETVALUE( ty, 1, Int );
N_GETVALUE( dx, 2, Int );
N_GETVALUE( dy, 3, Int );
const auto [ x, y ] = game::frontend::viewport::EdgeTarget( tx, ty, dx, dy, 40, 80 );
return VALUE( value::Array, , value::array_elements_t{ VALUE( value::Int, , x ), VALUE( value::Int, , y ) } );
})
}
,
	{ "map_view_steps", NATIVE_CALL(){ N_EXPECT_ARGS( 3 );
N_GETVALUE( w, 0, Int );
N_GETVALUE( h, 1, Int );
N_GETVALUE( p, 2, Int );
if ( p <= 0 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid tile pitch" ); }
const auto [ x, y ] = game::frontend::viewport::ViewSteps( w, h, p );
return VALUE( value::Array, , value::array_elements_t{ VALUE( value::Int, , x ), VALUE( value::Int, , y ) } );
})
}
,
	{ "map_frame_bounds", NATIVE_CALL(){ N_EXPECT_ARGS( 5 );
N_GETVALUE( w, 0, Int );
N_GETVALUE( h, 1, Int );
N_GETVALUE( p, 2, Int );
N_GETVALUE( x, 3, Int );
N_GETVALUE( y, 4, Int );
if ( p <= 0 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid tile pitch" ); }
const auto frame = game::frontend::viewport::OverviewFrame( w, h, p, 40, 80, x / 40.0f, y / 80.0f );
const auto bounds = game::frontend::viewport::FramePixels( 239, 119, frame[ 0 ], frame[ 1 ], frame[ 2 ], frame[ 3 ] );
value::array_elements_t result;
for ( const auto edge : bounds ) { result.push_back( VALUE( value::Int, , edge ) ); }
return VALUE( value::Array, , result );
})
}
,
	{ "map_sfx_level", NATIVE_CALL(){ N_EXPECT_ARGS( 1 );
N_GETVALUE( level, 0, Int );
if ( level < 0 || level > 127 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid slider position" ); }
types::Sound sample;
scene::actor::Sound actor( "SFX level test", &sample, true );
actor.SetChannelVolumes( true, 127, level, 63, 85 );
const float gain = actor.GetVolume();
actor.SetChannelVolumes( true, 127, 95, 63, 85 );
return VALUE( value::Float, , gain );
})
}
,
	{ "world_map_tile", NATIVE_CALL(){ N_EXPECT_ARGS( 4 );
N_GETVALUE( u, 0, Float );
N_GETVALUE( v, 1, Float );
N_GETVALUE( width, 2, Int );
N_GETVALUE( height, 3, Int );
if ( width < 2 || height < 2 ) { GSE_ERROR( EC.INVALID_CALL, "World map requires two rows and columns" ); }
const auto [ x, y ] = game::frontend::viewport::WorldMapTile( u, v, width, height );
return VALUE( value::Array, , value::array_elements_t{ VALUE( value::Int, , x ), VALUE( value::Int, , y ) } );
} )
}
,
	{ "legacy_energy_player", NATIVE_CALL( legacy_players ){ N_EXPECT_ARGS( 0 );
types::Buffer wire;
wire.WriteString( "Legacy viewer" );
wire.WriteInt( game::backend::Player::PR_SINGLE );
wire.WriteBool( false );
wire.WriteString( "Citizen" );
wire.WriteInt( 0 );
auto player = std::make_shared< game::backend::Player >( wire );
legacy_players->push_back( player );
return player->Wrap( GSE_CALL );
} )
}
,
	{ "json_codec_inputs", NATIVE_CALL(){ N_EXPECT_ARGS( 0 );
std::string controls;
for ( int index = 0; index < 32; ++index ) { controls.push_back( char( index ) ); }
value::array_elements_t invalid_utf8;
for ( const std::string& text : { std::string( "\xc0\x80" ), std::string( "\xed\xa0\x80" ), std::string( "\xf4\x90\x80\x80" ),
								  std::string( "\xe2\x82" ), std::string( "\x80" ), std::string( "\xc2\x20" ) } ) {
	invalid_utf8.push_back( VALUE( value::String, , text ) );
}
			auto* cyclic = VALUEEXT( value::Object, GSE_CALL, value::object_properties_t{} ); cyclic->Assign( "self", cyclic );
			return VALUEEXT( value::Object, GSE_CALL, {
				{ "controls", VALUE( value::String,, controls ) },
				{ "unicode", VALUE( value::String,, std::string( "Ga\xc3\xaf" ) + "a \xce\xb1 \xf0\x9f\x8c\xb1" ) },
				{ "invalid_utf8", VALUE( value::Array,, invalid_utf8 ) }, { "cyclic", cyclic },
				{ "nonfinite", VALUE( value::Array,, value::array_elements_t{
					VALUE( value::Float,, std::numeric_limits< float >::infinity() ),
					VALUE( value::Float,, -std::numeric_limits< float >::infinity() ),
					VALUE( value::Float,, std::numeric_limits< float >::quiet_NaN() ) } ) },
			} );
		} ) },
		{ "parse_smac_text", NATIVE_CALL() {
			N_EXPECT_ARGS( 2 ); N_GETVALUE( source, 0, String ); N_GETVALUE( format, 1, String );
			return ::loader::txt::ParseSmacText( GSE_CALL, source, format );
		} ) },
		{ "async_probe", NATIVE_CALL() { N_EXPECT_ARGS( 1 ); N_GETVALUE( kind, 0, String ); return ProbeAsyncTimers( GSE_CALL, kind ); } ) },
		{ "input_state", NATIVE_CALL() {
			N_EXPECT_ARGS_MIN_MAX( 1, 2 ); N_GETVALUE( initial_value, 0, String );
			int64_t max_length = 0;
			if ( arguments.size() > 1 ) { N_GETVALUE( length, 1, Int ); if ( length < 0 ) { GSE_ERROR( EC.INVALID_CALL, "Negative input maximum length" ); } max_length = length; }
			return MakeInputState( GSE_CALL, initial_value, max_length );
		} ) },
		{ "founding_fixture", NATIVE_CALL( production_roots ) {
			N_EXPECT_ARGS( 0 );
			auto* fixture = MakeProductionFixture( GSE_CALL, true );
			production_roots->value.push_back( fixture );
			return fixture;
		} ) },
		{ "selection_fixture", NATIVE_CALL( production_roots ) {
			N_EXPECT_ARGS_MIN_MAX( 0, 3 );
			std::string initial_base_name = "Fixture Base";
			if ( !arguments.empty() ) { N_GETVALUE( declared_name, 0, String ); initial_base_name = declared_name; }
			size_t fixture_map_size = 4;
			if ( arguments.size() > 1 ) {
				N_GETVALUE( declared_size, 1, Int );
				if ( declared_size < 4 || declared_size > 64 || declared_size % 2 != 0 ) { GSE_ERROR( EC.INVALID_CALL, "fixture map size must be even and between 4 and 64" ); }
				fixture_map_size = declared_size;
			}
			std::vector< std::string > land_names;
			if ( arguments.size() > 2 ) {
				N_GETVALUE( declared_names, 2, Array );
				if ( declared_names.empty() || declared_names.size() > 64 ) { GSE_ERROR( EC.INVALID_CALL, "fixture land-name pool requires one through 64 entries" ); }
				for ( auto* entry : declared_names ) {
					if ( entry->type != VT_STRING ) { GSE_ERROR( EC.INVALID_CALL, "fixture land names must be strings" ); }
					const auto& name = static_cast< value::String* >( entry )->value;
					if ( name.empty() || name.size() > 24 ) { GSE_ERROR( EC.INVALID_CALL, "fixture land name length must be one through 24" ); }
					for ( const unsigned char character : name ) { if ( character < 32 || character >= 127 ) { GSE_ERROR( EC.INVALID_CALL, "fixture land names require printable ASCII" ); } }
					land_names.push_back( name );
				}
			}
			auto* fixture = MakeProductionFixture( GSE_CALL, false, true, initial_base_name, fixture_map_size, land_names );
			production_roots->value.push_back( fixture );
			return fixture;
		} ) },
		{ "production_fixture", NATIVE_CALL( production_roots ) {
			N_EXPECT_ARGS( 0 );
			auto* fixture = MakeProductionFixture( GSE_CALL );
			production_roots->value.push_back( fixture );
			return fixture;
		} ) },
		{ "world_startup_fixture", NATIVE_CALL( production_roots ) {
			N_EXPECT_ARGS( 2 ); N_GETVALUE( width, 0, Int ); N_GETVALUE( height, 1, Int );
			if ( width < 4 || width > 256 || height < 2 || height > 256 || width % 2 != 0 ) {
				GSE_ERROR( EC.INVALID_CALL, "Startup grid requires an even width from 4 through 256 and height from 2 through 256" );
			}
			auto* fixture = MakeWorldStartupFixture( GSE_CALL, width, height );
			production_roots->value.push_back( fixture );
			return fixture;
		} ) },
		{ "natural_startup_fixture", NATIVE_CALL( production_roots ) {
			N_EXPECT_ARGS( 3 ); N_GETVALUE( width, 0, Int ); N_GETVALUE( height, 1, Int ); N_GETVALUE( terrain, 2, String );
			if ( width < 4 || width > 256 || height < 4 || height > 256 || width % 2 != 0 ||
				( terrain != "flat-arid" && terrain != "flat-moist" && terrain != "flat-rainy" && terrain != "aquifer-corridor" ) ||
				( terrain == "aquifer-corridor" && ( width != 256 || height != 136 ) ) ) {
				GSE_ERROR( EC.INVALID_CALL, "Invalid declared natural-startup grid or terrain" );
			}
			auto* fixture = MakeNaturalStartupFixture( GSE_CALL, width, height, terrain );
			production_roots->value.push_back( fixture );
			return fixture;
		} ) },
		{
			"default_map_settings",
			NATIVE_CALL() {
				N_EXPECT_ARGS( 0 );
				// Read the production constructor, rather than supplying synthetic
				// menu preferences. Copy scalars so no wrapper outlives this object.
				const game::backend::settings::MapSettings map;
				const value::object_properties_t properties = {
					{ "size_x", VALUE( value::Int,, map.size_x ) },
					{ "size_y", VALUE( value::Int,, map.size_y ) },
					{ "ocean_coverage", VALUE( value::Float,, map.ocean_coverage ) },
					{ "erosive_forces", VALUE( value::Float,, map.erosive_forces ) },
					{ "native_lifeforms", VALUE( value::Float,, map.native_lifeforms ) },
					{ "cloud_cover", VALUE( value::Float,, map.cloud_cover ) },
				};
				return VALUE( value::Object,, ctx, si, ep, properties );
			} )
		},
		{
			"default_world_sizes", NATIVE_CALL() {
				N_EXPECT_ARGS( 0 );
				const game::backend::rules::Default rules;
				return rules.WrapWorldSizes( GSE_CALL );
			} )
		},
		{
			"rules_fixture",
			NATIVE_CALL( rules_fixtures ) {
				N_EXPECT_ARGS( 0 );
				const auto fixture = std::make_shared< RulesFixture >();
				rules_fixtures->push_back( fixture );
				return MakeRulesFixture( GSE_CALL, fixture );
			} )
		},
		{
			"assert",
			NATIVE_CALL() {
				if ( arguments.size() < 1 ) {
					GSE_ERROR( EC.INVALID_CALL, "Condition to test.assert is missing" );
				}
				if ( arguments.size() > 2 ) {
					GSE_ERROR( EC.INVALID_CALL, "Expected 1 or 2 arguments to test.assert, found: " + std::to_string( arguments.size() ) );
				}
				const auto& condition = arguments.at( 0 );
				if ( condition->type != VT_BOOL ) {
					GSE_ERROR( EC.INVALID_CALL, "Condition to test.assert is not boolean: " + condition->ToString() );
				}
				if ( !( (value::Bool*)condition )->value ) {
					std::string reason = "";
					if ( arguments.size() == 2 ) {
						const auto& reasonv = arguments.at( 1 );
						ASSERT( reasonv->type == VT_STRING, "test.assert reason is not string: " + reasonv->ToString() );
						reason = ( (value::String*)reasonv )->value;
					}
					GSE_ERROR( "TestError", "Assertion failed: " + reason );
				}
				return VALUE( value::Undefined );
			} )
		},
		{
			"get_script_path",
			NATIVE_CALL( test_info ) {
				return VALUE( value::String,, test_info.script_path );
			} )
		},
		{
			"texture_filter",
			NATIVE_CALL() {
				// Own synthetic input through the real native Texture/Color/Filter.
				N_EXPECT_ARGS( 4 ); N_GETVALUE( width, 0, Int ); N_GETVALUE( height, 1, Int );
				N_GETVALUE( pixels, 2, Array ); N_GETVALUE( operations, 3, Array );
				if ( width < 1 || height < 1 || width > 64 || height > 64 || pixels.size() != width * height || operations.size() > 16 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid synthetic texture dimensions/operations" ); }
				const auto integer = [ & ]( Value* v ) -> int64_t {
					if ( v->type != VT_INT ) { GSE_ERROR( EC.INVALID_CALL, "Texture fixture expects integers" ); }
					return static_cast< value::Int* >( v )->value;
				};
				types::texture::Texture source( width, height );
				for ( size_t i = 0; i < pixels.size(); i++ ) {
					const auto color = integer(pixels[i]);
					if ( color < 0 || color > UINT32_MAX ) { GSE_ERROR( EC.INVALID_CALL, "Texture fixture pixel out of range" ); }
					source.SetPixel( i % width, i / width, static_cast< types::Color::rgba_t >( color ) );
				}
				types::texture::Filter filter( &source );
				for ( auto* operation : operations ) {
					if ( operation->type != VT_ARRAY ) { GSE_ERROR( EC.INVALID_CALL, "Texture fixture operation must be array" ); }
					const auto& args = static_cast< value::Array* >( operation )->value;
					if ( args.empty() || args[0]->type != VT_STRING ) { GSE_ERROR( EC.INVALID_CALL, "Texture fixture operation needs a name" ); }
					const auto& name = static_cast< value::String* >( args[0] )->value;
					if ( name == "crop" && args.size() == 5 ) {
						const auto x1=integer(args[1]), y1=integer(args[2]), x2=integer(args[3]), y2=integer(args[4]);
						if ( x1<0 || y1<0 || x2<x1 || y2<y1 || x2>=filter.GetWidth() || y2>=filter.GetHeight() ) { GSE_ERROR( EC.INVALID_CALL, "Texture fixture crop out of range" ); }
						filter.Crop(x1,y1,x2,y2);
					}
					else if ( name == "tint" && args.size() == 2 ) {
						const auto percent=integer(args[1]); if ( percent<0 || percent>100 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid tint fixture" ); }
						filter.Tint(types::Color::FromRGB(255,0,0),percent/100.0f);
					}
					else if ( name == "contrast" && args.size() == 2 ) {
						const auto percent=integer(args[1]); if ( percent<0 || percent>1000 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid contrast fixture" ); }
						filter.Contrast(percent/100.0f);
					}
					else if ( name == "rotate" && args.size() == 1 ) { filter.Rotate(); }
					else if ( name == "flipv" && args.size() == 1 ) { filter.FlipV(); }
					else if ( name == "fliph" && args.size() == 1 ) { filter.FlipH(); }
					else { GSE_ERROR( EC.INVALID_CALL, "Unknown texture fixture operation" ); }
				}
				const auto result = filter.GetTexture();
				std::unique_ptr< types::texture::Texture > owned( result.is_owned ? result.texture : nullptr );
				value::array_elements_t output, unchanged;
				for ( size_t y=0; y<result.texture->GetHeight(); y++ ) { for ( size_t x=0; x<result.texture->GetWidth(); x++ ) { output.push_back(VALUE(value::Int,,result.texture->GetPixel(x,y))); } }
				for ( size_t y=0; y<height; y++ ) { for ( size_t x=0; x<width; x++ ) { unchanged.push_back(VALUE(value::Int,,source.GetPixel(x,y))); } }
				return VALUEEXT( value::Object, GSE_CALL, (value::object_properties_t{
					{"width",VALUE(value::Int,,filter.GetWidth())}, {"height",VALUE(value::Int,,filter.GetHeight())},
					{"pixels",VALUE(value::Array,,output)}, {"source",VALUE(value::Array,,unchanged)},
				}) );
			} )
		},
		{
			"get_current_time_nano",
			NATIVE_CALL() {

				return VALUE( value::Int,, std::chrono::time_point_cast< std::chrono::nanoseconds >( std::chrono::system_clock::now() ).time_since_epoch().count() );
			} )
		},
		{
			"global_get",
			NATIVE_CALL() {
				N_EXPECT_ARGS( 1 );
				N_GETVALUE( key, 0, String );
				const auto& it = s_global_map.find( key );
				if ( it != s_global_map.end() ) {
					return it->second;
				}
				else {
					return VALUE( value::Undefined );
				}
			} )
		},
		{
			"global_set",
			NATIVE_CALL() {
				N_EXPECT_ARGS( 2 );
				N_GETVALUE( key, 0, String );
				N_GET_ANY( value, 1 );
				s_global_map.insert_or_assign( key, value );
				return VALUE( value::Undefined );
			} )
		},
	};
	{
		ExecutionPointer ep;
		ctx->CreateConst( "__production_fixture_lifetimes", production_roots, {}, ep );
		// Native callbacks retain their context. Pin fixture ownership there too,
		// so detached production table callbacks cannot outlive their Game.
		ctx->CreateConst( "__rules_fixture_lifetimes", NATIVE_CALL( rules_fixtures ) {
			( void )rules_fixtures;
			return VALUE( value::Undefined );
		} ), {}, ep );
		ctx->CreateVariable( "test", VALUE( value::Object,, ctx, {}, ep, mocks ), {}, ep );
	}
}

}
}
}
