#pragma once

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdlib>
#include <optional>

namespace audio {

// One control-thread reader, one SDL callback writer. The callback never
// allocates or locks, and only examines samples while a window is armed.
class PcmMonitor {
public:
	struct Window {
		size_t samples = 0;
		size_t above_floor = 0;
		int peak = 0;
	};

	bool Arm( size_t samples ) {
		if ( !samples || m_state.load() != State::idle ) { return false; }
		m_goal = samples;
		m_window = {};
		m_state.store( State::armed, std::memory_order_release );
		return true;
	}
	void Observe( const int16_t* pcm, size_t count ) {
		if ( m_state.load( std::memory_order_acquire ) != State::armed ) { return; }
		count = std::min( count, m_goal - m_window.samples );
		for ( size_t i = 0; pcm && i < count; ++i ) {
			const auto amplitude = std::abs( static_cast< int >( pcm[ i ] ) );
			m_window.peak = std::max( m_window.peak, amplitude );
			m_window.above_floor += amplitude > 16;
		}
		m_window.samples += count;
		if ( m_window.samples == m_goal ) { m_state.store( State::ready, std::memory_order_release ); }
	}
	std::optional< Window > Take() {
		if ( m_state.load( std::memory_order_acquire ) != State::ready ) { return std::nullopt; }
		const auto result = m_window;
		m_state.store( State::idle, std::memory_order_release );
		return result;
	}
	// The sound backend calls this only after stopping its callback.
	void Reset() { m_state.store( State::idle ); }

private:
	enum class State { idle,
					   armed,
					   ready };
	std::atomic< State > m_state{ State::idle };
	size_t m_goal = 0;
	Window m_window;
};

}// namespace audio
