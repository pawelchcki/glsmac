#include <cstring>

#include "Sound.h"
#include "types/Sound.h"
#include "ui/PresentationTrace.h"

namespace scene {
namespace actor {

Sound::Sound( const std::string& name, const types::Sound* sound, bool effect )
	: Actor( TYPE_SOUND, name )
	, m_effect( effect )
	, m_sound( sound )
	, m_presentation_id( ui::presentation::NextPlayback() ) {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "", "{}" );
	}
	Rewind();
}

Sound::~Sound() {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.destroy", "{\"evidence\":\"request\"}" );
	}
}

const types::Sound* Sound::GetSound() const {
	return m_sound;
}

void Sound::Rewind() {
	m_pos = 0;
	m_is_finished = false;
	if ( m_is_autoplay ) {
		Play();
	}
}

void Sound::GetNextBuffer( uint8_t* buffer, int len ) {
	ui::presentation::AudioCallbackScope presentation_callback_scope;

	if ( len <= 0 ) { return; }
	std::memset( buffer, 0, len );
	if ( !m_is_active || m_is_finished || !m_sound->m_buffer_size ) { return; }

	const bool muted = m_is_muted || ( m_effect && !EffectsEnabled() ) || ( !m_effect && m_is_repeatable && !MusicEnabled() );
	// SDL requests complete blocks even when a short cue ends in mid-block.
	size_t left = static_cast< size_t >( len );
	while ( left ) {
		const auto count = std::min( left, m_sound->m_buffer_size - m_pos );
		if ( !muted ) { std::memcpy( buffer, m_sound->m_buffer + m_pos, count ); }
		buffer += count;
		left -= count;
		m_pos += count;
		if ( m_pos == m_sound->m_buffer_size ) {
			if ( !m_is_repeatable ) {
				Stop();
				break;
			}
			m_pos = 0;
		}
	}
}

void Sound::SetRepeatable( const bool repeatable ) {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.control", "{\"evidence\":\"request\",\"repeatable\":" + std::string( repeatable ? "true" : "false" ) + "}" );
	}
	m_is_repeatable = repeatable;
	Rewind();
}

void Sound::SetStartDelay( const size_t start_delay ) {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.control", "{\"evidence\":\"request\",\"start_delay\":" + std::to_string( start_delay ) + "}" );
	}
	m_start_delay = start_delay;
	Rewind();
}

void Sound::SetAutoPlay( const bool autoplay ) {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.control", "{\"evidence\":\"request\",\"autoplay\":" + std::string( autoplay ? "true" : "false" ) + "}" );
	}
	m_is_autoplay = autoplay;
	Rewind();
}

void Sound::SetVolume( const float volume ) {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.control", "{\"evidence\":\"request\",\"volume\":" + ui::presentation::Float( volume ) + "}" );
	}
	ASSERT( volume >= 0 && volume <= 1, "invalid volume " + std::to_string( volume ) );
	m_volume = volume;
}

void Sound::Play() {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.request", "{\"evidence\":\"request\"}" );
	}
	if ( !m_is_playing ) {
		ASSERT( !m_is_active, "not playing but active" );
		if ( m_is_finished ) {
			Rewind();
		}
		if ( m_start_delay > 0 ) {
			m_is_active = false;
			m_start_delay_timer.SetTimeout( m_start_delay );
		}
		else {
			m_is_active = true;
			m_is_playing = true;
		}
	}
}

void Sound::Pause() {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.pause", "{\"evidence\":\"request\"}" );
	}
	if ( m_is_playing ) {
		m_is_playing = false;
		m_is_active = false;
	}
}

void Sound::Stop() {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.stop", "{\"evidence\":\"request\"}" );
	}
	m_start_delay_timer.Stop();
	m_is_playing = false;
	m_is_active = false;
	if ( m_is_repeatable ) {
		Rewind();
	}
	else {
		m_is_finished = true;
	}
}

void Sound::Mute() {
	if ( ui::presentation::CanRecordControl() ) {
		ui::presentation::Get().RecordPlayback( m_presentation_id, m_presentation_epoch, m_sound->m_name, "media.mute", "{\"evidence\":\"request\"}" );
	}
	m_is_muted = true;
}

const bool Sound::IsActive() {
	if ( !m_is_active ) {
		if ( m_start_delay_timer.HasTicked() ) {
			m_is_active = true;
		}
	}
	return m_is_active;
}

const bool Sound::IsFinished() const {
	return m_is_finished;
}

const bool Sound::IsReadyToBeDeleted() const {
	return ( m_is_repeatable || !m_is_playing );
}

const size_t Sound::GetPos() const {
	return m_pos;
}

const float Sound::GetVolume() const {
	const float gain = m_effect ? s_effect_gain.load() : ( m_is_repeatable ? s_music_gain.load() : s_voice_gain.load() );
	return m_volume * s_main_gain.load() * gain;
}

}
}
