#include "MediaFixture.h"
#include "audio/sdl2/SDL2.h"
#include "loader/sound/SDL2.h"
#include "scene/actor/Sound.h"
#include "types/Sound.h"
#include "util/FinallyGuard.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <stdexcept>

namespace gse::tests::mocks {

// Supply callback storage without opening a device. AddActor and Mix are
// the same implementations the SDL audio callback calls in the game.
struct OfflineMixer {
	std::array< AUDIO_SAMPLE_TYPE, AUDIO_SAMPLES * AUDIO_CHANNELS > scratch{};
	std::array< AUDIO_MIX_TYPE, AUDIO_SAMPLES * AUDIO_CHANNELS > sum{};
	audio::sdl2::SDL2 device;
	OfflineMixer() {
		device.m_buffer_length = scratch.size();
		device.m_buffer_size = sizeof( scratch );
		device.m_mix_buffer_size = sizeof( sum );
		device.m_buffer = scratch.data();
		device.m_mix_buffer = sum.data();
		device.m_is_sound_enabled = true;
	}
	void RenderBlock() {
		std::array< AUDIO_SAMPLE_TYPE, AUDIO_SAMPLES * AUDIO_CHANNELS > output{};
		device.Mix( reinterpret_cast< uint8_t* >( output.data() ), sizeof( output ) );
	}
	audio::PcmMonitor::Window Capture() {
		if ( !device.StartMonitor() ) { throw std::runtime_error( "PCM monitor failed to arm" ); }
		for ( size_t done = 0; done < AUDIO_FREQUENCY; done += AUDIO_SAMPLES ) { RenderBlock(); }
		return device.TakeMonitor().value();
	}
};

struct CueLoader : loader::sound::SDL2 {
	types::Sound* Load( const std::string& path ) {
#ifdef __EMSCRIPTEN__
		const auto root = "/GLSMAC_data/default/";
#else
		const auto root = "GLSMAC_data/default/";
#endif
		auto* cue = LoadSoundImpl( root + path );
		if ( !cue ) { throw std::runtime_error( "Missing embedded cue: " + path ); }
		return cue;
	}
};

audio::PcmMonitor::Window SampleVoiceWindow( const std::string& path, int window ) {
	// Window zero starts at Play. The next settled surface samples one mixer
	// second later. A stopped voice contributes no actor to the mix.
	if ( path != "sounds/applied-physics.wav" || window < -1 || window > 1 ) {
		throw std::runtime_error( "Invalid voice window" );
	}
	CueLoader loader;
	scene::actor::Sound voice( "research.voice", loader.Load( path ) );
	OfflineMixer mixer;
	if ( window >= 0 ) {
		voice.Play();
		mixer.device.AddActor( &voice );
	}
	if ( window == 1 ) { mixer.Capture(); }
	return mixer.Capture();
}

audio::PcmMonitor::Window SampleMapAudio( const std::string& music, const std::string& effect, bool main_on,
										  bool music_on, bool sfx_on, bool moved ) {
	// Render one second from the actual candidate cues and scene actors.
	// The output tap is before the OS device. It uses the engine's mono rate.
	CueLoader loader;
	if ( music != "sounds/map-ambience.wav" || effect != "sounds/scout-step.wav" ) {
		throw std::runtime_error( "Unexpected map audio sources" );
	}
	auto* bed = loader.Load( music );
	auto* step = loader.Load( effect );
	using Sound = scene::actor::Sound;
	const auto saved_music = Sound::MusicEnabled();
	const auto saved_sfx = Sound::EffectsEnabled();
	util::FinallyGuard restore( [ = ]() {
		Sound::SetMusicEnabled( saved_music );
		Sound::SetEffectsEnabled( saved_sfx );
		Sound::SetChannelVolumes( true, 127, 95, 63, 85 );
	} );
	Sound::SetChannelVolumes( main_on, 127, 95, 63, 85 );
	Sound::SetMusicEnabled( music_on );
	Sound::SetEffectsEnabled( sfx_on );
	Sound background( "map", bed ), movement( "scout", step, true );
	background.SetRepeatable( true );
	background.SetVolume( 0.6f );
	movement.SetVolume( 0.8f );
	background.Play();
	if ( moved ) { movement.Play(); }
	OfflineMixer mixer;
	mixer.device.AddActor( &background );
	if ( moved ) { mixer.device.AddActor( &movement ); }
	return mixer.Capture();
}

}// namespace gse::tests::mocks
