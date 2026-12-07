#pragma once

#include "Actor.h"
#include <algorithm>
#include <atomic>

#include "util/Timer.h"

namespace types {
class Sound;
}

namespace scene {
namespace actor {

CLASS( Sound, Actor )

Sound( const std::string& name, const types::Sound* sound, bool effect = false );
static bool EffectsEnabled() { return s_effects_enabled.load( std::memory_order_relaxed ); }
static void SetEffectsEnabled( bool enabled ) { s_effects_enabled.store( enabled, std::memory_order_relaxed ); }
static bool MusicEnabled() { return s_music_enabled.load( std::memory_order_relaxed ); }
static void SetMusicEnabled( bool enabled ) { s_music_enabled.store( enabled, std::memory_order_relaxed ); }
static void SetChannelVolumes( bool main_enabled, int main, int effects, int music, int voice ) {
	s_main_gain.store( main_enabled ? main / 127.0f : 0.0f );
	s_effect_gain.store( effects / 95.0f );
	s_music_gain.store( music / 63.0f );
	s_voice_gain.store( voice / 85.0f );
}
static float VoiceGain() { return std::min( 1.0f, s_main_gain.load() * s_voice_gain.load() ); }
~Sound();

const types::Sound* GetSound() const;

void SetRepeatable( const bool repeatable );
void SetStartDelay( const size_t start_delay );
void SetAutoPlay( const bool autoplay );
void SetVolume( const float volume );

void Play();
void Pause();
void Stop();

void Mute();

const bool IsActive();
const bool IsFinished() const;
const float GetVolume() const;
const bool IsReadyToBeDeleted() const;

const size_t GetPos() const;

void Rewind();
void GetNextBuffer( uint8_t* buffer, int len );

private:
	inline static std::atomic< float > s_main_gain{ 1 }, s_effect_gain{ 1 }, s_music_gain{ 1 }, s_voice_gain{ 1 };
	inline static std::atomic_bool s_effects_enabled{ true };
	inline static std::atomic_bool s_music_enabled{ true };
	const bool m_effect;
	const types::Sound* m_sound = nullptr;
	const uint64_t m_presentation_id;
	uint64_t m_presentation_epoch = 0;

	bool m_is_repeatable = false;
	bool m_is_muted = false;
	bool m_is_playing = false;
	bool m_is_autoplay = false;

	bool m_is_active = false;
	util::Timer m_start_delay_timer;
	size_t m_start_delay = 0;

	float m_volume = 1.0;

	bool m_is_finished = false;
	size_t m_pos = 0;
};

}
}
